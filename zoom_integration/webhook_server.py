"""
Zoom Webhook Server - Security Hardened

Receives Zoom recording events and triggers the action item extraction pipeline.
Includes signature verification, timestamp validation, and comprehensive logging.

Security Features:
- HMAC signature verification (Zoom's v0 scheme)
- Timestamp replay attack prevention (5-minute window)
- Request logging for audit trail
- IP allowlist support (optional)
- Secrets loaded from environment variables

Author: Generated for Gallup AI Governance
"""

import hashlib
import hmac
import json
import logging
import os
import time
from datetime import datetime
from functools import wraps
from typing import Optional

from flask import Flask, request, jsonify, abort, render_template

# Configure structured logging for audit trail
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(name)s - %(message)s'
)
logger = logging.getLogger("zoom_webhook")
audit_logger = logging.getLogger("zoom_webhook.audit")


# =============================================================================
# Configuration - Load from environment variables
# =============================================================================

class Config:
    """Configuration loaded from environment variables."""
    
    # Zoom credentials (from Zoom Marketplace app)
    ZOOM_WEBHOOK_SECRET_TOKEN = os.environ.get("ZOOM_WEBHOOK_SECRET_TOKEN")
    ZOOM_CLIENT_ID = os.environ.get("ZOOM_CLIENT_ID")
    ZOOM_CLIENT_SECRET = os.environ.get("ZOOM_CLIENT_SECRET")
    ZOOM_ACCOUNT_ID = os.environ.get("ZOOM_ACCOUNT_ID")  # For Server-to-Server OAuth
    
    # Anthropic API key
    ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")
    
    # Dashboard security
    DASHBOARD_PASSWORD = os.environ.get("DASHBOARD_PASSWORD")
    
    # Security settings
    TIMESTAMP_TOLERANCE_SECONDS = int(os.environ.get("TIMESTAMP_TOLERANCE", "300"))  # 5 minutes
    ENABLE_IP_ALLOWLIST = os.environ.get("ENABLE_IP_ALLOWLIST", "false").lower() == "true"
    
    # Zoom's published IP ranges (update periodically from Zoom's docs)
    # https://support.zoom.us/hc/en-us/articles/201362683-Zoom-network-firewall-or-proxy-server-settings
    ZOOM_IP_RANGES = [
        "3.21.137.128/25",
        "3.235.69.0/25",
        "3.235.82.0/23",
        "3.235.96.0/23",
        "8.5.128.0/23",
        "13.52.6.128/25",
        "18.157.88.0/24",
        "20.203.158.80/28",
        "20.203.190.192/26",
        "52.61.151.128/25",
        "64.125.62.0/24",
        "64.211.144.0/24",
        "65.39.152.0/24",
        "69.174.57.0/24",
        "69.174.108.0/22",
        "99.79.20.0/25",
        "101.36.167.0/24",
        "103.122.166.0/23",
        "111.33.115.0/25",
        "111.33.181.0/25",
        "115.110.154.192/26",
        "115.114.56.192/26",
        "115.114.115.0/26",
        "115.114.131.0/26",
        "120.29.148.0/24",
        "129.151.0.0/16",
        "129.159.0.0/16",
        "130.61.164.0/22",
        "132.226.176.0/20",
        "134.224.0.0/16",
        "140.238.128.0/24",
        "144.195.0.0/16",
        "147.124.96.0/19",
        "149.137.0.0/17",
        "150.230.224.0/20",
        "152.67.20.0/24",
        "152.67.118.0/24",
        "152.67.168.0/22",
        "152.67.180.0/24",
        "152.67.184.0/22",
        "152.67.240.0/21",
        "152.70.0.0/17",
        "156.45.0.0/17",
        "158.101.64.0/24",
        "158.101.184.0/22",
        "160.1.56.128/25",
        "161.199.136.0/22",
        "162.12.232.0/22",
        "162.255.36.0/22",
        "165.254.88.0/23",
        "168.138.16.0/22",
        "168.138.48.0/24",
        "168.138.72.0/24",
        "168.138.244.0/22",
        "170.114.0.0/16",
        "173.231.80.0/20",
        "192.204.12.0/22",
        "193.122.16.0/20",
        "193.122.32.0/20",
        "193.122.208.0/20",
        "193.122.224.0/20",
        "193.122.240.0/20",
        "193.123.0.0/19",
        "193.123.40.0/21",
        "193.123.128.0/19",
        "193.123.168.0/21",
        "193.123.192.0/19",
        "198.251.128.0/17",
        "202.177.207.128/27",
        "204.80.104.0/21",
        "204.141.28.0/22",
        "207.226.132.0/24",
        "209.9.211.0/24",
        "209.9.215.0/24",
        "213.19.144.0/24",
        "213.19.153.0/24",
        "213.244.140.0/24",
        "221.122.63.0/24",
        "221.122.88.0/23",
        "221.122.90.0/24",
        "221.123.139.192/27",
    ]
    
    @classmethod
    def validate(cls) -> list[str]:
        """Validate required configuration. Returns list of missing items."""
        missing = []
        if not cls.ZOOM_WEBHOOK_SECRET_TOKEN:
            missing.append("ZOOM_WEBHOOK_SECRET_TOKEN")
        if not cls.ZOOM_CLIENT_ID:
            missing.append("ZOOM_CLIENT_ID")
        if not cls.ZOOM_CLIENT_SECRET:
            missing.append("ZOOM_CLIENT_SECRET")
        if not cls.ANTHROPIC_API_KEY:
            missing.append("ANTHROPIC_API_KEY")
        if not cls.DASHBOARD_PASSWORD:
            missing.append("DASHBOARD_PASSWORD")
        return missing


# =============================================================================
# Security Utilities
# =============================================================================

def verify_zoom_signature(request_body: bytes, timestamp: str, signature: str) -> bool:
    """
    Verify Zoom webhook signature using HMAC-SHA256.
    
    Zoom's v0 signature scheme:
    1. Construct message: "v0:{timestamp}:{request_body}"
    2. HMAC-SHA256 with secret token
    3. Compare with "v0=" prefix
    
    Args:
        request_body: Raw request body bytes
        timestamp: x-zm-request-timestamp header value
        signature: x-zm-signature header value
        
    Returns:
        True if signature is valid
    """
    if not Config.ZOOM_WEBHOOK_SECRET_TOKEN:
        logger.error("ZOOM_WEBHOOK_SECRET_TOKEN not configured")
        return False
    
    message = f"v0:{timestamp}:{request_body.decode('utf-8')}"
    
    expected_signature = "v0=" + hmac.new(
        Config.ZOOM_WEBHOOK_SECRET_TOKEN.encode('utf-8'),
        message.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()
    
    return hmac.compare_digest(signature, expected_signature)


def verify_timestamp(timestamp: str) -> bool:
    """
    Verify request timestamp is within acceptable window.
    Prevents replay attacks.
    
    Args:
        timestamp: x-zm-request-timestamp header (Unix timestamp)
        
    Returns:
        True if timestamp is within tolerance window
    """
    try:
        request_time = int(timestamp)
        current_time = int(time.time())
        drift = abs(current_time - request_time)
        
        if drift > Config.TIMESTAMP_TOLERANCE_SECONDS:
            logger.warning(
                f"Timestamp drift too large: {drift}s (max {Config.TIMESTAMP_TOLERANCE_SECONDS}s)"
            )
            return False
        return True
    except (ValueError, TypeError):
        logger.error(f"Invalid timestamp format: {timestamp}")
        return False


def check_ip_allowlist(client_ip: str) -> bool:
    """
    Check if client IP is in Zoom's published IP ranges.
    
    Args:
        client_ip: Client IP address from request
        
    Returns:
        True if IP is allowed (or if allowlist is disabled)
    """
    if not Config.ENABLE_IP_ALLOWLIST:
        return True
    
    try:
        import ipaddress
        client = ipaddress.ip_address(client_ip)
        
        for cidr in Config.ZOOM_IP_RANGES:
            if client in ipaddress.ip_network(cidr):
                return True
        
        logger.warning(f"IP {client_ip} not in Zoom allowlist")
        return False
    except Exception as e:
        logger.error(f"IP allowlist check failed: {e}")
        return False


def require_zoom_auth(f):
    """
    Decorator that enforces Zoom webhook authentication.
    
    Checks:
    1. IP allowlist (if enabled)
    2. Timestamp freshness
    3. HMAC signature validity
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Get client IP (handle proxies)
        client_ip = request.headers.get('X-Forwarded-For', request.remote_addr)
        if client_ip and ',' in client_ip:
            client_ip = client_ip.split(',')[0].strip()
        
        # Check IP allowlist
        if not check_ip_allowlist(client_ip):
            audit_logger.warning(f"BLOCKED - IP not in allowlist: {client_ip}")
            abort(403, "Forbidden")
        
        # Get security headers
        signature = request.headers.get("x-zm-signature")
        timestamp = request.headers.get("x-zm-request-timestamp")
        
        # Zoom validation challenge doesn't have signature
        if request.json and "plainToken" in request.json:
            return f(*args, **kwargs)
        
        # Verify timestamp
        if not timestamp or not verify_timestamp(timestamp):
            audit_logger.warning(f"BLOCKED - Invalid timestamp from {client_ip}")
            abort(401, "Invalid timestamp")
        
        # Verify signature
        if not signature or not verify_zoom_signature(request.data, timestamp, signature):
            audit_logger.warning(f"BLOCKED - Invalid signature from {client_ip}")
            abort(401, "Invalid signature")
        
        # Log successful auth
        audit_logger.info(f"AUTHENTICATED - Request from {client_ip}")
        
        return f(*args, **kwargs)
    
    return decorated_function


def require_dashboard_auth(f):
    """
    Decorator that enforces Basic Auth for the dashboard.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        auth = request.authorization
        if not Config.DASHBOARD_PASSWORD:
            logger.error("DASHBOARD_PASSWORD not configured")
            abort(500, "Server configuration error")
            
        if not auth or auth.username != "admin" or auth.password != Config.DASHBOARD_PASSWORD:
            return ('Unauthorized', 401, {
                'WWW-Authenticate': 'Basic realm="Dashboard Login"'
            })
        return f(*args, **kwargs)
    return decorated_function


# =============================================================================
# Flask Application
# =============================================================================

app = Flask(__name__, template_folder="templates")

# Track processed events to prevent duplicates
processed_events = set()


@app.before_request
def log_request():
    """Log all incoming requests for audit trail."""
    audit_logger.info(
        f"REQUEST - {request.method} {request.path} "
        f"from {request.headers.get('X-Forwarded-For', request.remote_addr)}"
    )


@app.route("/health", methods=["GET"])
def health_check():
    """Health check endpoint for load balancers."""
    return {"status": "healthy", "timestamp": datetime.utcnow().isoformat()}


@app.route("/", methods=["GET"])
@require_dashboard_auth
def dashboard():
    """Render the monitoring dashboard."""
    return render_template("dashboard.html")


@app.route("/api/meetings", methods=["GET"])
@require_dashboard_auth
def get_meetings():
    """API endpoint to get meeting statistics for the dashboard."""
    from zoom_integration.models import SessionLocal, Meeting, ProcessingStatus
    from sqlalchemy import func
    
    db = SessionLocal()
    try:
        meetings = db.query(Meeting).order_by(Meeting.created_at.desc()).limit(50).all()
        
        # Calculate stats
        total_meetings = db.query(func.count(Meeting.id)).scalar()
        total_cost = db.query(func.sum(Meeting.total_cost)).scalar() or 0.0
        
        # Count total action items across all meetings
        # This requires summing the length of the action_items JSON array
        # For simplicity in this demo, we'll calculate it in Python
        total_items = sum(len(m.action_items or []) for m in meetings)
        
        meeting_list = []
        for m in meetings:
            meeting_list.append({
                "id": m.id,
                "meeting_id": m.meeting_id,
                "topic": m.topic,
                "host_email": m.host_email,
                "status": m.status.value,
                "item_count": len(m.action_items or []),
                "cost": m.total_cost,
                "escalated": m.escalated,
                "created_at": m.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                "processed_at": m.processed_at.strftime("%Y-%m-%d %H:%M:%S") if m.processed_at else None
            })
            
        return jsonify({
            "meetings": meeting_list,
            "stats": {
                "total_meetings": total_meetings,
                "total_cost": total_cost,
                "total_items": total_items
            }
        })
    finally:
        db.close()


@app.route("/zoom/webhook", methods=["POST"])
@require_zoom_auth
def handle_zoom_webhook():
    """
    Main webhook endpoint for Zoom events.
    """
    # Initialize DB on first webhook hit if needed
    from zoom_integration.models import init_db
    init_db()
    
    payload = request.json
    
    # Handle Zoom URL validation challenge
    if "plainToken" in payload:
        logger.info("Handling Zoom webhook validation challenge")
        encrypted = hmac.new(
            Config.ZOOM_WEBHOOK_SECRET_TOKEN.encode('utf-8'),
            payload["plainToken"].encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        
        return jsonify({
            "plainToken": payload["plainToken"],
            "encryptedToken": encrypted
        })
    
    # Extract event details
    event_type = payload.get("event")
    event_ts = payload.get("event_ts")
    
    # Deduplication check
    event_id = f"{event_type}:{event_ts}"
    if event_id in processed_events:
        logger.info(f"Skipping duplicate event: {event_id}")
        return {"status": "duplicate"}
    
    processed_events.add(event_id)
    
    # Keep processed_events bounded
    if len(processed_events) > 10000:
        processed_events.clear()
    
    audit_logger.info(f"EVENT - Type: {event_type}, Timestamp: {event_ts}")
    
    # Route events to handlers
    if event_type == "recording.transcript_completed":
        return handle_transcript_completed(payload)
    
    return {"status": "ignored"}


def handle_transcript_completed(payload: dict) -> dict:
    """
    Save meeting metadata to DB and queue processing.
    """
    from zoom_integration.models import SessionLocal, Meeting, ProcessingStatus
    
    try:
        meeting_obj = payload["payload"]["object"]
        meeting_id = str(meeting_obj["id"])
        meeting_uuid = meeting_obj["uuid"]
        host_email = meeting_obj.get("host_email", "unknown")
        topic = meeting_obj.get("topic", "Untitled Meeting")
        
        # Check for transcript file
        recording_files = meeting_obj.get("recording_files", [])
        transcript_file = next((rf for rf in recording_files if rf.get("file_type") == "TRANSCRIPT" or rf.get("recording_type") == "audio_transcript"), None)
        
        if not transcript_file:
            logger.warning(f"No transcript found for meeting {meeting_id}")
            return {"status": "no_transcript"}

        # Create database record
        db = SessionLocal()
        try:
            # Check if already exists to prevent duplicate processing
            existing = db.query(Meeting).filter(Meeting.meeting_uuid == meeting_uuid).first()
            if existing:
                return {"status": "already_exists"}

            new_meeting = Meeting(
                meeting_id=meeting_id,
                meeting_uuid=meeting_uuid,
                topic=topic,
                host_email=host_email,
                status=ProcessingStatus.QUEUED
            )
            db.add(new_meeting)
            db.commit()
            
            # Queue for async processing
            process_transcript_async(
                meeting_id=meeting_id,
                meeting_uuid=meeting_uuid,
                host_email=host_email,
                topic=topic,
                transcript_download_url=transcript_file.get("download_url"),
                transcript_file_id=transcript_file.get("id")
            )
        finally:
            db.close()
        
        return {"status": "processing"}
    
    except Exception as e:
        logger.exception(f"Error initiating transcript processing: {e}")
        return {"status": "error", "message": str(e)}, 500


def process_transcript_async(
    meeting_id: str,
    meeting_uuid: str,
    host_email: str,
    topic: str,
    transcript_download_url: Optional[str],
    transcript_file_id: Optional[str]
):
    """
    Dispatch transcript processing to Celery task queue.
    Ensures webhook responds immediately to Zoom.
    """
    from zoom_integration.tasks import process_transcript_task
    
    # Bundle Zoom config for the task
    zoom_config = {
        "client_id": Config.ZOOM_CLIENT_ID,
        "client_secret": Config.ZOOM_CLIENT_SECRET,
        "account_id": Config.ZOOM_ACCOUNT_ID
    }
    
    logger.info(f"Queuing processing task for meeting {meeting_id}")
    
    # Dispatch to Celery
    process_transcript_task.delay(
        meeting_id=meeting_id,
        meeting_uuid=meeting_uuid,
        host_email=host_email,
        topic=topic,
        transcript_download_url=transcript_download_url,
        transcript_file_id=transcript_file_id,
        anthropic_api_key=Config.ANTHROPIC_API_KEY,
        zoom_config=zoom_config
    )
    
    audit_logger.info(f"QUEUED - Meeting: {meeting_id}, Topic: {topic}")


# =============================================================================
# Entry Point
# =============================================================================

def main():
    """Run the webhook server."""
    # Validate configuration
    missing = Config.validate()
    if missing:
        logger.error(f"Missing required configuration: {', '.join(missing)}")
        logger.error("Set these environment variables before running")
        return
    
    # Log startup
    logger.info("=" * 60)
    logger.info("Zoom Webhook Server Starting")
    logger.info("=" * 60)
    logger.info(f"IP Allowlist: {'Enabled' if Config.ENABLE_IP_ALLOWLIST else 'Disabled'}")
    logger.info(f"Timestamp Tolerance: {Config.TIMESTAMP_TOLERANCE_SECONDS}s")
    logger.info("=" * 60)
    
    # Run Flask
    # In production, use gunicorn: gunicorn webhook_server:app
    app.run(host="0.0.0.0", port=5000, debug=False)


if __name__ == "__main__":
    main()
