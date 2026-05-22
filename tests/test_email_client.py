import base64
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest

from src.services.email_client import (
    GmailClient,
    _decode_body,
    _extract_body,
    _extract_email_address,
    _html_to_text,
)


def test_extract_email_address_with_display_name() -> None:
    assert _extract_email_address("Ana Lopez <ana@example.com>") == "ana@example.com"


def test_extract_email_address_plain() -> None:
    assert _extract_email_address("bob@example.com") == "bob@example.com"


def test_decode_body() -> None:
    encoded = base64.urlsafe_b64encode(b"hello world").decode("ascii").rstrip("=")
    assert _decode_body(encoded) == "hello world"


def test_html_to_text() -> None:
    html = "<html><body><p>Hello <b>world</b></p></body></html>"
    assert _html_to_text(html) == "Hello world"


def test_extract_body_from_plain_payload() -> None:
    encoded = base64.urlsafe_b64encode(b"Package delayed").decode("ascii").rstrip("=")
    payload = {"mimeType": "text/plain", "body": {"data": encoded}}
    assert _extract_body(payload) == "Package delayed"


def test_extract_body_from_html_payload() -> None:
    encoded = base64.urlsafe_b64encode(b"<p>Damaged box</p>").decode("ascii").rstrip("=")
    payload = {"mimeType": "text/html", "body": {"data": encoded}}
    assert _extract_body(payload) == "Damaged box"


@pytest.mark.asyncio
async def test_mark_as_read_calls_modify(tmp_path) -> None:
    credentials_path = tmp_path / "credentials.json"
    token_path = tmp_path / "token.json"
    token_path.write_text(
        '{"token":"x","refresh_token":"y","token_uri":"https://oauth2.googleapis.com/token",'
        '"client_id":"cid","client_secret":"secret","scopes":["https://www.googleapis.com/auth/gmail.modify"],'
        '"expiry":"2099-01-01T00:00:00"}',
        encoding="utf-8",
    )

    client = GmailClient(credentials_path=credentials_path, token_path=token_path)
    mock_service = MagicMock()
    mock_modify = MagicMock()
    mock_service.users.return_value.messages.return_value.modify.return_value = mock_modify
    mock_modify.execute.return_value = {}

    with patch.object(client, "_get_service", return_value=mock_service):
        await client.mark_as_read("msg-123")

    mock_service.users.return_value.messages.return_value.modify.assert_called_once_with(
        userId="me",
        id="msg-123",
        body={"removeLabelIds": ["UNREAD"]},
    )
