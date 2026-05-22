from datetime import datetime

from sqlalchemy import DateTime, Enum, Index, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from src.domain.models import IssueCategory


class Base(DeclarativeBase):
    pass


class DeliveryIssueORM(Base):
    __tablename__ = "delivery_issues"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    gmail_message_id: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    sender_email: Mapped[str] = mapped_column(String(320), nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    processed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    tracking_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    customer_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    issue_category: Mapped[IssueCategory] = mapped_column(
        Enum(IssueCategory, name="issue_category_enum", native_enum=False),
        nullable=False,
    )
    summary: Mapped[str] = mapped_column(String(100), nullable=False)

    __table_args__ = (
        Index("ix_delivery_issues_issue_category", "issue_category"),
        Index("ix_delivery_issues_received_at", "received_at"),
    )
