"""SQLAlchemy models — single source of truth for backend + bot (11 tables)."""
from __future__ import annotations

import datetime as _dt

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _now() -> _dt.datetime:
    return _dt.datetime.now(_dt.timezone.utc)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True, nullable=False)
    username: Mapped[str | None] = mapped_column(String(64), nullable=True)
    first_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    last_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    photo_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    language_code: Mapped[str | None] = mapped_column(String(16), nullable=True)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    referral_code: Mapped[str | None] = mapped_column(String(32), unique=True, nullable=True)
    referred_by_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    created_at: Mapped[_dt.datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    last_active_at: Mapped[_dt.datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)

    balance: Mapped["Balance | None"] = relationship("Balance", back_populates="user", uselist=False)
    referrer: Mapped["User | None"] = relationship("User", remote_side=[id])


class Balance(Base):
    __tablename__ = "balances"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    total_xp: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    available_xp: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    lifetime_earned: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    xp_spent: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_at: Mapped[_dt.datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)

    user: Mapped[User] = relationship("User", back_populates="balance")


class AdSession(Base):
    __tablename__ = "ad_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # ymid: server-generated per-show id, chars [A-Za-z0-9._-] only.
    ymid: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    placement: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # pending | valued | non_valued | credited
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    xp_credited: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    zone_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sub_zone_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    request_var: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[_dt.datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at: Mapped[_dt.datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)


class MonetagPostback(Base):
    __tablename__ = "monetag_postbacks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Idempotency key: ymid + event_type (impression and click of one show
    # share the ymid, and Monetag retries repeat it).
    event_key: Mapped[str] = mapped_column(String(256), unique=True, nullable=False)
    ymid: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    telegram_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)  # impression | click
    reward_event_type: Mapped[str] = mapped_column(String(32), nullable=False)  # valued | non_valued
    zone_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sub_zone_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    request_var: Mapped[str | None] = mapped_column(String(128), nullable=True)
    estimated_price: Mapped[float | None] = mapped_column(Numeric(12, 7), nullable=True)
    raw_query: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    received_at: Mapped[_dt.datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    processed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class RewardTransaction(Base):
    __tablename__ = "reward_transactions"
    __table_args__ = (Index("ix_reward_transactions_user_created", "user_id", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    # ad_reward | referral | premium_purchase | withdrawal_reserve |
    # withdrawal_refund | admin_adjust
    type: Mapped[str] = mapped_column(String(32), nullable=False)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)  # signed
    reason: Mapped[str | None] = mapped_column(String(256), nullable=True)
    ref_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[_dt.datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


class PremiumSubscription(Base):
    __tablename__ = "premium_subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    tier: Mapped[str] = mapped_column(String(16), nullable=False)  # FREE | PREMIUM | VIP
    xp_cost: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    starts_at: Mapped[_dt.datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    expires_at: Mapped[_dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[_dt.datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


class Referral(Base):
    __tablename__ = "referrals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    referrer_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    referred_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    reward_xp: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rewarded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[_dt.datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


class WithdrawalRequest(Base):
    __tablename__ = "withdrawal_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    method: Mapped[str] = mapped_column(String(32), nullable=False)  # bKash | Nagad | Bank transfer
    amount: Mapped[int] = mapped_column(Integer, nullable=False)  # XP reserved
    # JSON: account_number, account_name, bank_name, branch.
    # NEVER pin / otp / password — rejected at the API layer.
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="PENDING", nullable=False)
    payment_reference: Mapped[str | None] = mapped_column(String(128), nullable=True)
    admin_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[_dt.datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at: Mapped[_dt.datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)


class AdminAuditLog(Base):
    __tablename__ = "admin_audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    admin_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    target: Mapped[str | None] = mapped_column(String(128), nullable=True)
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[_dt.datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


class SystemSetting(Base):
    __tablename__ = "system_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(String(256), nullable=True)


class BannedUser(Base):
    __tablename__ = "banned_users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    reason: Mapped[str | None] = mapped_column(String(256), nullable=True)
    banned_by: Mapped[int] = mapped_column(BigInteger, nullable=False)
    created_at: Mapped[_dt.datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
