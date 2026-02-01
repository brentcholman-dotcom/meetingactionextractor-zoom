"""
Pipeline Runner

Connects Zoom transcripts to the Meeting Action Extractor orchestrator.
Handles path resolution and provides a clean interface for the webhook server.

Author: Generated for Gallup AI Governance
"""

import logging
import sys
from pathlib import Path

# Add parent paths for imports
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from orchestrator import ActionExtractorOrchestrator, WorkflowResult

logger = logging.getLogger("pipeline_runner")


def run_extraction_pipeline(
    task_id: str,
    transcript: str,
    meeting_topic: str,
    api_key: str
) -> WorkflowResult:
    """
    Run the action item extraction pipeline on a transcript.
    
    Args:
        task_id: Unique identifier for this extraction (e.g., "zoom-{meeting_id}")
        transcript: Meeting transcript text
        meeting_topic: Meeting title for context
        api_key: Anthropic API key
        
    Returns:
        WorkflowResult with extracted action items
    """
    logger.info(f"[{task_id}] Starting pipeline for: {meeting_topic}")
    logger.info(f"[{task_id}] Transcript length: {len(transcript)} characters")
    
    # Prepend meeting context to transcript
    enriched_transcript = f"""Meeting: {meeting_topic}

---

{transcript}
"""
    
    # Initialize orchestrator
    orchestrator = ActionExtractorOrchestrator(
        api_key=api_key,
        prompts_dir=str(PROJECT_ROOT / "prompts"),
        config_dir=str(PROJECT_ROOT / "config")
    )
    
    # Run extraction
    result = orchestrator.extract_action_items(
        task_id=task_id,
        transcript=enriched_transcript
    )
    
    logger.info(
        f"[{task_id}] Pipeline complete - "
        f"Items: {len(result.final_output.get('action_items', []))}, "
        f"Escalated: {result.escalated}, "
        f"Cost: ${result.total_cost:.4f}"
    )
    
    return result


def run_extraction_mock(
    task_id: str,
    transcript: str,
    meeting_topic: str
) -> WorkflowResult:
    """
    Run extraction with mock responses (no API calls).
    
    Useful for testing the webhook integration without spending money.
    
    Args:
        task_id: Unique identifier
        transcript: Meeting transcript text
        meeting_topic: Meeting title
        
    Returns:
        WorkflowResult with mock data
    """
    from orchestrator import ActionExtractorOrchestrator, ModelTier, TaskResult, WorkflowResult, Verdict
    from datetime import datetime
    import json
    
    logger.info(f"[{task_id}] Running MOCK pipeline for: {meeting_topic}")
    
    # Create mock result
    mock_items = [
        {
            "id": "AI-001",
            "assignee": "Mock Assignee",
            "task": "This is a mock action item for testing",
            "due_date": "2025-01-25",
            "priority": "medium",
            "context": "Mock context from transcript",
            "confidence": "high"
        }
    ]
    
    mock_haiku = TaskResult(
        model=ModelTier.HAIKU,
        output=json.dumps({"action_items": mock_items, "metadata": {"total_items": 1}}),
        tokens_in=500,
        tokens_out=200
    )
    
    mock_sonnet = TaskResult(
        model=ModelTier.SONNET,
        output=json.dumps({"verdict": "pass", "corrected_output": {"action_items": mock_items}}),
        tokens_in=800,
        tokens_out=300,
        verdict=Verdict.PASS
    )
    
    result = WorkflowResult(
        task_id=task_id,
        transcript_preview=transcript[:200] + "...",
        final_output={"action_items": mock_items, "metadata": {"total_items": 1}},
        stages=[mock_haiku, mock_sonnet],
        total_cost=0.001,  # Mock cost
        escalated=False
    )
    
    logger.info(f"[{task_id}] Mock pipeline complete")
    
    return result


# =============================================================================
# CLI for manual testing
# =============================================================================

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Run extraction pipeline on a transcript")
    parser.add_argument("--transcript", "-t", required=True, help="Path to transcript file")
    parser.add_argument("--topic", default="Test Meeting", help="Meeting topic")
    parser.add_argument("--api-key", help="Anthropic API key (omit for mock)")
    parser.add_argument("--task-id", default="cli-test", help="Task identifier")
    
    args = parser.parse_args()
    
    # Load transcript
    with open(args.transcript, 'r') as f:
        transcript_text = f.read()
    
    # Run pipeline
    if args.api_key:
        result = run_extraction_pipeline(
            task_id=args.task_id,
            transcript=transcript_text,
            meeting_topic=args.topic,
            api_key=args.api_key
        )
    else:
        result = run_extraction_mock(
            task_id=args.task_id,
            transcript=transcript_text,
            meeting_topic=args.topic
        )
    
    # Print results
    print("\n" + "=" * 60)
    print("EXTRACTION RESULTS")
    print("=" * 60)
    print(f"Task ID: {result.task_id}")
    print(f"Escalated: {result.escalated}")
    print(f"Cost: ${result.total_cost:.4f}")
    print(f"Stages: {[s.model.name for s in result.stages]}")
    print(f"\nAction Items ({len(result.final_output.get('action_items', []))}):")
    print("-" * 40)
    
    for item in result.final_output.get("action_items", []):
        print(f"\n[{item['id']}] {item['assignee']}")
        print(f"  Task: {item['task']}")
        print(f"  Due: {item.get('due_date', 'N/A')}")
        print(f"  Priority: {item['priority']}")
