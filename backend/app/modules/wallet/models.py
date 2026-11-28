from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base, utcnow


class BlockedReturn(Base):
    __tablename__ = "blocked_returns"
    original_id: Mapped[int] = mapped_column(ForeignKey("transactions.id"), primary_key=True)


class Contact(Base):
    __tablename__ = "contacts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    contact_phone: Mapped[str] = mapped_column(String(20))


class Friend(Base):
    __tablename__ = "friends"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_a: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    user_b: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)


class Transaction(Base):
    __tablename__ = "transactions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sender_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    receiver_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    amount: Mapped[int] = mapped_column(Integer)
    note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    is_first_time: Mapped[bool] = mapped_column(Boolean, default=False)
    stranger_score: Mapped[int] = mapped_column(Integer, default=0)
    stranger_conditions: Mapped[str] = mapped_column(Text, default="{}")  # JSON
    anomaly_score: Mapped[float | None] = mapped_column(Float, nullable=True)


class LinkedReturn(Base):
    __tablename__ = "linked_returns"
    transfer_id: Mapped[int] = mapped_column(ForeignKey("transactions.id"), primary_key=True)
    original_id: Mapped[int] = mapped_column(ForeignKey("transactions.id"), index=True)
