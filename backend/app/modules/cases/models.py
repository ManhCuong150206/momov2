from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base, utcnow


class Case(Base):
    __tablename__ = "cases"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    txn_id: Mapped[int] = mapped_column(ForeignKey("transactions.id"))
    risk_score: Mapped[float] = mapped_column(Float, default=0)
    risk_level: Mapped[str] = mapped_column(String(10), default="low")  # low | medium | high
    status: Mapped[str] = mapped_column(String(10), default="new")  # new | in_progress | done
    decision: Mapped[str | None] = mapped_column(String(10), nullable=True)  # dangerous | low
    assigned_staff: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    shift: Mapped[str] = mapped_column(String(10), default="")
    explanation_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CaseEvidence(Base):
    __tablename__ = "case_evidence"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"), index=True)
    type: Mapped[str] = mapped_column(String(16))  # text | image | return_mismatch
    content_or_path: Mapped[str] = mapped_column(Text)
    ocr_text: Mapped[str] = mapped_column(Text, default="")
    cnn_label: Mapped[str] = mapped_column(String(30), default="")


class CaseAction(Base):
    __tablename__ = "case_actions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"), index=True)
    staff_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(30))
    note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class StaffShift(Base):
    __tablename__ = "staff_shifts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    staff_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    shift: Mapped[str] = mapped_column(String(10))
    date: Mapped[str] = mapped_column(String(10))
