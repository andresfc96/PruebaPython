from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from src.core.logging import get_logger
from src.domain.exceptions import DatabaseError
from src.domain.models import DeliveryIssueRecord
from src.infrastructure.database import Database
from src.infrastructure.orm import DeliveryIssueORM

logger = get_logger(__name__)


class IssueRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def save_issue(self, record: DeliveryIssueRecord) -> bool:
        async with self._database.session() as session:
            stmt = select(DeliveryIssueORM).where(
                DeliveryIssueORM.gmail_message_id == record.gmail_message_id
            )
            result = await session.execute(stmt)
            existing = result.scalar_one_or_none()
            if existing is not None:
                logger.info(
                    "Issue already stored for gmail_message_id=%s; skipping insert",
                    record.gmail_message_id,
                )
                return True

            entity = DeliveryIssueORM(
                gmail_message_id=record.gmail_message_id,
                sender_email=record.sender_email,
                received_at=record.received_at,
                processed_at=record.processed_at,
                tracking_id=record.tracking_id,
                customer_name=record.customer_name,
                issue_category=record.issue_category,
                summary=record.summary,
            )
            session.add(entity)
            try:
                await session.flush()
            except IntegrityError as exc:
                raise DatabaseError("Duplicate delivery issue record") from exc
            except SQLAlchemyError as exc:
                raise DatabaseError(f"Failed to save delivery issue: {exc}") from exc

        logger.info("Saved delivery issue for gmail_message_id=%s", record.gmail_message_id)
        return True
