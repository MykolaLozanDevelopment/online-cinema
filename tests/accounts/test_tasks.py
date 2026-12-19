from unittest.mock import AsyncMock, patch

from src.accounts import tasks
from src.celery_app import celery_app


def test_task_is_registered() -> None:
    assert "accounts.delete_expired_activation_tokens" in celery_app.tasks


def test_beat_runs_cleanup_every_hour() -> None:
    entry = celery_app.conf.beat_schedule["delete-expired-activation-tokens"]

    assert entry["task"] == "accounts.delete_expired_activation_tokens"
    assert entry["schedule"] == 3600.0


def test_task_returns_number_of_deleted_tokens() -> None:
    with patch.object(tasks, "_cleanup", new=AsyncMock(return_value=3)):
        result = tasks.delete_expired_activation_tokens_task()

    assert result == 3
