from celery import Celery

from src.config import get_settings

settings = get_settings()

celery_app = Celery(
    "online_cinema",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["src.accounts.tasks"],
)

celery_app.conf.update(
    timezone="UTC",
    enable_utc=True,
    beat_schedule={
        "delete-expired-activation-tokens": {
            "task": "accounts.delete_expired_activation_tokens",
            "schedule": 3600.0,  # every hour
        },
    },
)
