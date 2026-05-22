import asyncio
import base64
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import Resource, build
from googleapiclient.errors import HttpError

from src.core.logging import get_logger
from src.core.retry import with_api_retry
from src.domain.exceptions import GmailError
from src.domain.models import EmailMessage

logger = get_logger(__name__)

SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]


class GmailClient:
    def __init__(self, credentials_path: Path, token_path: Path) -> None:
        self._credentials_path = credentials_path
        self._token_path = token_path
        self._service: Resource | None = None

    def _authenticate(self) -> Credentials:
        creds: Credentials | None = None
        if self._token_path.exists():
            creds = Credentials.from_authorized_user_file(str(self._token_path), SCOPES)

        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        elif not creds or not creds.valid:
            if not self._credentials_path.exists():
                raise GmailError(
                    f"Missing Gmail credentials at {self._credentials_path}. "
                    "See README for OAuth setup."
                )
            flow = InstalledAppFlow.from_client_secrets_file(
                str(self._credentials_path),
                SCOPES,
            )
            creds = flow.run_local_server(port=0)

        if creds is None:
            raise GmailError("Unable to obtain Gmail credentials.")

        self._token_path.parent.mkdir(parents=True, exist_ok=True)
        self._token_path.write_text(creds.to_json(), encoding="utf-8")
        return creds

    def _get_service(self) -> Resource:
        if self._service is None:
            creds = self._authenticate()
            self._service = build("gmail", "v1", credentials=creds, cache_discovery=False)
        return self._service

    async def list_unread_messages(self, query: str, max_results: int = 50) -> list[str]:
        return await asyncio.to_thread(self._list_unread_messages_sync, query, max_results)

    @with_api_retry
    def _list_unread_messages_sync(self, query: str, max_results: int) -> list[str]:
        try:
            service = self._get_service()
            response = (
                service.users()
                .messages()
                .list(userId="me", q=query, maxResults=max_results)
                .execute()
            )
            messages = response.get("messages", [])
            return [message["id"] for message in messages]
        except HttpError as exc:
            raise GmailError(f"Failed to list Gmail messages: {exc}") from exc

    async def get_message(self, message_id: str) -> EmailMessage:
        return await asyncio.to_thread(self._get_message_sync, message_id)

    @with_api_retry
    def _get_message_sync(self, message_id: str) -> EmailMessage:
        try:
            service = self._get_service()
            message = (
                service.users()
                .messages()
                .get(userId="me", id=message_id, format="full")
                .execute()
            )
            headers = message.get("payload", {}).get("headers", [])
            sender = _header_value(headers, "From")
            subject = _header_value(headers, "Subject")
            received_raw = _header_value(headers, "Date")
            received_at = _parse_received_at(received_raw)
            body = _extract_body(message.get("payload", {}))
            sender_email = _extract_email_address(sender)
            return EmailMessage(
                message_id=message_id,
                sender_email=sender_email,
                received_at=received_at,
                subject=subject,
                body=body,
            )
        except HttpError as exc:
            raise GmailError(f"Failed to fetch Gmail message {message_id}: {exc}") from exc

    async def mark_as_read(self, message_id: str) -> None:
        await asyncio.to_thread(self._mark_as_read_sync, message_id)

    @with_api_retry
    def _mark_as_read_sync(self, message_id: str) -> None:
        try:
            service = self._get_service()
            service.users().messages().modify(
                userId="me",
                id=message_id,
                body={"removeLabelIds": ["UNREAD"]},
            ).execute()
            logger.info("Marked Gmail message %s as read", message_id)
        except HttpError as exc:
            raise GmailError(f"Failed to mark message {message_id} as read: {exc}") from exc


def _header_value(headers: list[dict[str, str]], name: str) -> str:
    for header in headers:
        if header.get("name", "").lower() == name.lower():
            return header.get("value", "")
    return ""


def _parse_received_at(value: str) -> datetime:
    if not value:
        return datetime.now(timezone.utc)
    try:
        parsed = parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=timezone.utc)
        return parsed
    except (TypeError, ValueError):
        return datetime.now(timezone.utc)


def _extract_email_address(raw_sender: str) -> str:
    match = re.search(r"<([^>]+)>", raw_sender)
    if match:
        return match.group(1).strip().lower()
    return raw_sender.strip().lower()


def _extract_body(payload: dict) -> str:
    mime_type = payload.get("mimeType", "")
    body_data = payload.get("body", {}).get("data")

    if mime_type == "text/plain" and body_data:
        return _decode_body(body_data)

    parts = payload.get("parts", [])
    plain_text = _find_part_body(parts, "text/plain")
    if plain_text:
        return plain_text

    html_text = _find_part_body(parts, "text/html")
    if html_text:
        return _html_to_text(html_text)

    if body_data:
        decoded = _decode_body(body_data)
        if mime_type == "text/html":
            return _html_to_text(decoded)
        return decoded

    return ""


def _find_part_body(parts: list[dict], target_mime: str) -> str:
    for part in parts:
        mime_type = part.get("mimeType", "")
        if mime_type == target_mime:
            data = part.get("body", {}).get("data")
            if data:
                text = _decode_body(data)
                if target_mime == "text/html":
                    return _html_to_text(text)
                return text
        nested_parts = part.get("parts", [])
        if nested_parts:
            nested = _find_part_body(nested_parts, target_mime)
            if nested:
                return nested
    return ""


def _decode_body(data: str) -> str:
    padding = "=" * (-len(data) % 4)
    decoded_bytes = base64.urlsafe_b64decode(data + padding)
    return decoded_bytes.decode("utf-8", errors="replace")


def _html_to_text(html: str) -> str:
    without_scripts = re.sub(r"(?is)<(script|style).*?>.*?</\1>", " ", html)
    without_tags = re.sub(r"(?s)<[^>]+>", " ", without_scripts)
    normalized = unescape(without_tags)
    return re.sub(r"\s+", " ", normalized).strip()
