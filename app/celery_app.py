import os
from celery import Celery

celery_app = Celery(
    "soundapi",
    broker=os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0"),
    include=["app.analysis_worker"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_ignore_result=True,  # wyniki trzymamy w DB, nie w Celery backend
)
