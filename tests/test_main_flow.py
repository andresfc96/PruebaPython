from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest

from src.domain.exceptions import AIValidationError
from src.domain.models import EmailMessage, ExtractedIssue, IssueCategory
from src.main import process_emails


@pytest.mark.asyncio
async def test_process_emails_success_flow() -> None:
    email = EmailMessage(
        message_id="msg-100",
        sender_email="client@example.com",
        received_at=datetime(2026, 5, 21, tzinfo=timezone.utc),
        subject="Delay",
        body="My package LF100 is late. Ana",
    )
    extracted = ExtractedIssue(
        tracking_id="LF100",
        customer_name="Ana",
        issue_category=IssueCategory.DELAY,
        summary="Package LF100 is late",
    )

    mock_gmail = AsyncMock()
    mock_gmail.list_unread_messages.return_value = ["msg-100"]
    mock_gmail.get_message.return_value = email
    mock_gmail.mark_as_read.return_value = None

    mock_ai = AsyncMock()
    mock_ai.analyze.return_value = extracted

    mock_repo = AsyncMock()
    mock_repo.save_issue.return_value = True

    mock_db = AsyncMock()
    mock_db.dispose = AsyncMock()

    with (
        patch("src.main.get_settings"),
        patch("src.main.setup_logging"),
        patch("src.main.Database", return_value=mock_db),
        patch("src.main.GmailClient", return_value=mock_gmail),
        patch("src.main.AIAnalyzerService", return_value=mock_ai),
        patch("src.main.IssueRepository", return_value=mock_repo),
    ):
        exit_code = await process_emails()

    assert exit_code == 0
    mock_repo.save_issue.assert_awaited_once()
    mock_gmail.mark_as_read.assert_awaited_once_with("msg-100")


@pytest.mark.asyncio
async def test_process_emails_ai_failure_does_not_crash() -> None:
    email = EmailMessage(
        message_id="msg-200",
        sender_email="client@example.com",
        received_at=datetime(2026, 5, 21, tzinfo=timezone.utc),
        subject="Broken",
        body="Bad response",
    )

    mock_gmail = AsyncMock()
    mock_gmail.list_unread_messages.return_value = ["msg-200"]
    mock_gmail.get_message.return_value = email

    mock_ai = AsyncMock()
    mock_ai.analyze.side_effect = AIValidationError("invalid json")

    mock_repo = AsyncMock()
    mock_db = AsyncMock()
    mock_db.dispose = AsyncMock()

    with (
        patch("src.main.get_settings"),
        patch("src.main.setup_logging"),
        patch("src.main.Database", return_value=mock_db),
        patch("src.main.GmailClient", return_value=mock_gmail),
        patch("src.main.AIAnalyzerService", return_value=mock_ai),
        patch("src.main.IssueRepository", return_value=mock_repo),
    ):
        exit_code = await process_emails()

    assert exit_code == 0
    mock_repo.save_issue.assert_not_awaited()
    mock_gmail.mark_as_read.assert_not_awaited()
