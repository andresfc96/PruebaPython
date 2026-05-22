from enum import Enum
from datetime import datetime
import re

from pydantic import BaseModel, ConfigDict, Field, field_validator


class IssueCategory(str, Enum):
    DELAY = "DELAY"
    ADDRESS_CHANGE = "ADDRESS_CHANGE"
    DAMAGED = "DAMAGED"
    OTHER = "OTHER"


class ExtractedIssue(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    tracking_id: str | None = None
    customer_name: str | None = None
    issue_category: IssueCategory
    summary: str = Field(max_length=100)

    @field_validator("tracking_id")
    @classmethod
    def validate_tracking_id(cls, value: str | None) -> str | None:
        if value is None or value == "":
            return None
        if not re.fullmatch(r"[A-Za-z0-9]+", value):
            raise ValueError("tracking_id must be alphanumeric")
        return value


class EmailMessage(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    message_id: str
    sender_email: str
    received_at: datetime
    subject: str = ""
    body: str


class DeliveryIssueRecord(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    gmail_message_id: str
    sender_email: str
    received_at: datetime
    processed_at: datetime
    tracking_id: str | None = None
    customer_name: str | None = None
    issue_category: IssueCategory
    summary: str = Field(max_length=100)
