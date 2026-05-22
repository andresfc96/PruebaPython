import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pydantic import ValidationError

from src.domain.exceptions import AIValidationError
from src.domain.models import ExtractedIssue, IssueCategory
from src.services.ai_analyzer import AIAnalyzerService, _parse_json_payload


def test_parse_json_payload_valid() -> None:
    payload = _parse_json_payload(
        '{"tracking_id":"ABC123","customer_name":"Ana","issue_category":"DELAY","summary":"Late package"}'
    )
    issue = ExtractedIssue.model_validate(payload)
    assert issue.tracking_id == "ABC123"
    assert issue.issue_category == IssueCategory.DELAY


def test_parse_json_payload_embedded_json() -> None:
    payload = _parse_json_payload(
        'Here is the result:\n{"tracking_id":"X1","customer_name":"Bob","issue_category":"OTHER","summary":"General issue"}'
    )
    issue = ExtractedIssue.model_validate(payload)
    assert issue.customer_name == "Bob"


def test_parse_json_payload_malformed_raises() -> None:
    with pytest.raises(AIValidationError):
        _parse_json_payload("not-json-at-all")


def test_extracted_issue_invalid_category() -> None:
    with pytest.raises(ValidationError):
        ExtractedIssue.model_validate(
            {
                "tracking_id": "123",
                "customer_name": "Ana",
                "issue_category": "LOST",
                "summary": "Lost package",
            }
        )


def test_extracted_issue_summary_max_length() -> None:
    with pytest.raises(ValidationError):
        ExtractedIssue.model_validate(
            {
                "tracking_id": "123",
                "customer_name": "Ana",
                "issue_category": "DELAY",
                "summary": "x" * 101,
            }
        )


@pytest.mark.asyncio
async def test_analyze_success() -> None:
    service = AIAnalyzerService(api_key="test-key")
    mock_response = MagicMock()
    mock_response.text = json.dumps(
        {
            "tracking_id": "LF999",
            "customer_name": "Maria",
            "issue_category": "DAMAGED",
            "summary": "Package arrived damaged",
        }
    )

    with patch.object(
        service._client.aio.models,
        "generate_content",
        new=AsyncMock(return_value=mock_response),
    ):
        result = await service.analyze("My package is damaged")

    assert result.issue_category == IssueCategory.DAMAGED
    assert result.tracking_id == "LF999"


@pytest.mark.asyncio
async def test_analyze_invalid_json_raises() -> None:
    service = AIAnalyzerService(api_key="test-key")
    mock_response = MagicMock()
    mock_response.text = "invalid"

    with patch.object(
        service._client.aio.models,
        "generate_content",
        new=AsyncMock(return_value=mock_response),
    ):
        with pytest.raises(AIValidationError):
            await service.analyze("Some email body")
