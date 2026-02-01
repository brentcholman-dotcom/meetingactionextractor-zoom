import os
from celery import Celery

# Get Redis URL from environment or default to local
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")

# Initialize Celery app
# Name matches the module name for easier discovery
celery_app = Celery(
    "zoom_integration",
    broker=REDIS_URL,
    backend=REDIS_URL,
    include=["zoom_integration.tasks"]
)

# Optional configuration
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=300,  # 5 minutes max per extraction
)

if __name__ == "__main__":
    celery_app.start()
