from datetime import datetime, timezone

import pytest

from src.domain.models import DeliveryIssueRecord, IssueCategory
from src.infrastructure.database import Database
from src.services.db_repository import IssueRepository


@pytest.mark.asyncio
async def test_save_issue_inserts_record(database: Database) -> None:
    repository = IssueRepository(database)
    record = DeliveryIssueRecord(
        gmail_message_id="msg-001",
        sender_email="client@example.com",
        received_at=datetime(2026, 5, 21, tzinfo=timezone.utc),
        processed_at=datetime(2026, 5, 21, 12, 0, tzinfo=timezone.utc),
        tracking_id="LF123",
        customer_name="Ana",
        issue_category=IssueCategory.DELAY,
        summary="Package is late",
    )

    saved = await repository.save_issue(record)
    assert saved is True


@pytest.mark.asyncio
async def test_save_issue_is_idempotent(database: Database) -> None:
    repository = IssueRepository(database)
    record = DeliveryIssueRecord(
        gmail_message_id="msg-dup",
        sender_email="client@example.com",
        received_at=datetime(2026, 5, 21, tzinfo=timezone.utc),
        processed_at=datetime(2026, 5, 21, 12, 0, tzinfo=timezone.utc),
        tracking_id="LF123",
        customer_name="Ana",
        issue_category=IssueCategory.DELAY,
        summary="Package is late",
    )

    assert await repository.save_issue(record) is True
    assert await repository.save_issue(record) is True


@pytest.mark.asyncio
async def test_save_issue_uses_bound_parameters_not_concatenation(database: Database) -> None:
    repository = IssueRepository(database)
    malicious_id = "msg-002'; DROP TABLE delivery_issues; --"
    record = DeliveryIssueRecord(
        gmail_message_id=malicious_id,
        sender_email="attacker@example.com",
        received_at=datetime(2026, 5, 21, tzinfo=timezone.utc),
        processed_at=datetime(2026, 5, 21, 12, 0, tzinfo=timezone.utc),
        tracking_id="ABC",
        customer_name="Attacker",
        issue_category=IssueCategory.OTHER,
        summary="Injection attempt",
    )

    assert await repository.save_issue(record) is True

    saved_again = DeliveryIssueRecord(
        gmail_message_id=malicious_id,
        sender_email="attacker@example.com",
        received_at=datetime(2026, 5, 21, tzinfo=timezone.utc),
        processed_at=datetime(2026, 5, 21, 12, 0, tzinfo=timezone.utc),
        tracking_id="ABC",
        customer_name="Attacker",
        issue_category=IssueCategory.OTHER,
        summary="Injection attempt",
    )
    assert await repository.save_issue(saved_again) is True
