import os
import sys
from datetime import datetime, timedelta

# Add parent path to import models
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Use SQLite for the demo
os.environ["DATABASE_URL"] = "sqlite:///demo.db"

from zoom_integration.models import init_db, SessionLocal, Meeting, ProcessingStatus

def seed():
    print("Initializing Demo Database...")
    init_db()
    db = SessionLocal()
    
    # Clear existing
    db.query(Meeting).delete()
    
    meetings = [
        {
            "topic": "Q4 Product Strategy Sync",
            "meeting_id": "845 2291 0012",
            "host_email": "sarah.chen@example.com",
            "status": ProcessingStatus.COMPLETED,
            "items": [
                {"task": "Prepare roadmap presentation", "assignee": "Sarah"},
                {"task": "Finalize budget for Q1", "assignee": "Mike"},
                {"task": "Update documentation", "assignee": "Amy"}
            ],
            "cost": 0.0452,
            "offset": 10
        },
        {
            "topic": "Engineering Architecture Review",
            "meeting_id": "912 0034 5582",
            "host_email": "dave.smith@example.com",
            "status": ProcessingStatus.PROCESSING,
            "items": [],
            "cost": 0.0,
            "offset": 5
        },
        {
            "topic": "Weekly Marketing Standup",
            "meeting_id": "772 1182 9901",
            "host_email": "lisa.marketing@example.com",
            "status": ProcessingStatus.COMPLETED,
            "items": [
                {"task": "Social media schedule approval", "assignee": "Lisa"},
                {"task": "Campaign assets review", "assignee": "Tom"}
            ],
            "cost": 0.0128,
            "offset": 60
        },
        {
            "topic": "Urgent Production Incident Post-Mortem",
            "meeting_id": "112 9988 7766",
            "host_email": "ops-lead@example.com",
            "status": ProcessingStatus.FAILED,
            "items": [],
            "cost": 0.0,
            "offset": 120
        }
    ]

    for m in meetings:
        new_m = Meeting(
            meeting_id=m["meeting_id"],
            meeting_uuid=f"uuid-{m['meeting_id']}",
            topic=m["topic"],
            host_email=m["host_email"],
            status=m["status"],
            action_items=m["items"],
            total_cost=m["cost"],
            created_at=datetime.utcnow() - timedelta(minutes=m["offset"]),
            processed_at=datetime.utcnow() - timedelta(minutes=m["offset"] - 2) if m["status"] == ProcessingStatus.COMPLETED else None
        )
        db.add(new_m)
    
    db.commit()
    db.close()
    print("Demo data seeded successfully!")

if __name__ == "__main__":
    seed()
