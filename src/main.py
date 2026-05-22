import asyncio
import sys
from datetime import datetime, timezone

from src.core.config import get_settings
from src.core.logging import get_logger, setup_logging
from src.domain.exceptions import AIValidationError, DatabaseError, GmailError
from src.domain.models import DeliveryIssueRecord
from src.infrastructure.database import Database
from src.services.ai_analyzer import AIAnalyzerService
from src.services.db_repository import IssueRepository
from src.services.email_client import GmailClient

logger = get_logger(__name__)


async def process_emails() -> int:
    settings = get_settings()
    setup_logging(settings.log_level)

    database = Database(settings.database_url)
    gmail_client = GmailClient(
        credentials_path=settings.gmail_credentials_path,
        token_path=settings.gmail_token_path,
    )
    ai_analyzer = AIAnalyzerService(
        api_key=settings.gemini_api_key,
        model=settings.gemini_model,
    )
    repository = IssueRepository(database)

    query = settings.build_gmail_query()
    logger.info("Searching Gmail with query: %s", query)

    try:
        message_ids = await gmail_client.list_unread_messages(query=query)
    except GmailError:
        logger.exception("Unable to fetch unread Gmail messages")
        await database.dispose()
        return 1

    if not message_ids:
        logger.info("No unread messages found")
        await database.dispose()
        return 0

    processed_count = 0
    for message_id in message_ids:
        try:
            email = await gmail_client.get_message(message_id)
            extracted = await ai_analyzer.analyze(email.body)
            record = DeliveryIssueRecord(
                gmail_message_id=email.message_id,
                sender_email=email.sender_email,
                received_at=email.received_at,
                processed_at=datetime.now(timezone.utc),
                tracking_id=extracted.tracking_id,
                customer_name=extracted.customer_name,
                issue_category=extracted.issue_category,
                summary=extracted.summary,
            )
            await repository.save_issue(record)
            await gmail_client.mark_as_read(message_id)
            processed_count += 1
            logger.info(
                "Processed message %s from %s as %s",
                message_id,
                email.sender_email,
                extracted.issue_category.value,
            )
        except AIValidationError:
            logger.exception(
                "AI validation failed for message_id=%s; leaving email unread for retry",
                message_id,
            )
        except DatabaseError:
            logger.exception(
                "Database error for message_id=%s; leaving email unread for retry",
                message_id,
            )
        except GmailError:
            logger.exception("Gmail error while processing message_id=%s", message_id)

    logger.info("Finished processing batch. Successfully processed: %s", processed_count)
    await database.dispose()
    return 0


def main() -> None:
    exit_code = asyncio.run(process_emails())
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
