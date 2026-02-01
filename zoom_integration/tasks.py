import logging
from typing import Optional
from zoom_integration.celery_app import celery_app
from zoom_integration.zoom_client import ZoomClient
from zoom_integration.pipeline_runner import run_extraction_pipeline
from zoom_integration.notifier import send_action_items_email
import os

logger = logging.getLogger("zoom_tasks")

@celery_app.task(bind=True, max_retries=3, default_retry_delay=60)
def process_transcript_task(
    self,
    meeting_id: str,
    meeting_uuid: str,
    host_email: str,
    topic: str,
    transcript_download_url: Optional[str],
    transcript_file_id: Optional[str],
    anthropic_api_key: str,
    zoom_config: dict
):
    """
    Celery task to process a Zoom transcript.
    Includes retries and database updates.
    """
    from zoom_integration.models import SessionLocal, Meeting, ProcessingStatus
    from datetime import datetime
    
    db = SessionLocal()
    meeting_record = db.query(Meeting).filter(Meeting.meeting_uuid == meeting_uuid).first()
    
    try:
        if meeting_record:
            meeting_record.status = ProcessingStatus.PROCESSING
            db.commit()

        logger.info(f"Starting Celery task for meeting {meeting_id}: {topic}")
        
        # Initialize Zoom client
        zoom = ZoomClient(
            client_id=zoom_config["client_id"],
            client_secret=zoom_config["client_secret"],
            account_id=zoom_config["account_id"]
        )
        
        # Fetch transcript content
        transcript_text = zoom.fetch_transcript(
            meeting_uuid=meeting_uuid,
            download_url=transcript_download_url
        )
        
        if not transcript_text:
            raise ValueError("Empty transcript")
        
        # Run action item extraction pipeline
        result = run_extraction_pipeline(
            task_id=f"zoom-{meeting_id}",
            transcript=transcript_text,
            meeting_topic=topic,
            api_key=anthropic_api_key
        )
        
        # Send notification
        send_action_items_email(
            to_email=host_email,
            meeting_topic=topic,
            action_items=result.final_output.get("action_items", []),
            escalated=result.escalated,
            cost=result.total_cost
        )
        
        # Update database with success
        if meeting_record:
            meeting_record.status = ProcessingStatus.COMPLETED
            meeting_record.action_items = result.final_output.get("action_items", [])
            meeting_record.total_cost = result.total_cost
            meeting_record.escalated = result.escalated
            meeting_record.processed_at = datetime.utcnow()
            db.commit()
        
        return {"status": "success", "meeting_id": meeting_id}

    except Exception as e:
        logger.exception(f"Error processing transcript for meeting {meeting_id}: {e}")
        
        # Retry for transient errors
        try:
            self.retry(exc=e)
        except self.MaxRetriesExceededError:
            if meeting_record:
                meeting_record.status = ProcessingStatus.FAILED
                meeting_record.error_message = str(e)
                db.commit()
            return {"status": "failed", "error": str(e)}
    finally:
        db.close()
