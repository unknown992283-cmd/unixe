"""SQLAlchemy engine/session + settings seeding."""
from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from .config import settings
from .models import Base, SystemSetting

DEFAULT_SETTINGS: dict[str, tuple[str, str]] = {
    "reward_xp_per_ad": ("10", "XP credited per valued Monetag ad view"),
    "daily_earn_limit": ("20", "Max credited ads per user per day (UTC)"),
    "min_withdrawal_xp": ("1000", "Minimum XP for a withdrawal request"),
    "premium_cost": ("5000", "XP cost of PREMIUM tier"),
    "vip_cost": ("15000", "XP cost of VIP tier"),
    "premium_duration_days": ("30", "PREMIUM subscription length in days"),
    "vip_duration_days": ("30", "VIP subscription length in days"),
    "referral_reward_xp": ("50", "XP the referrer earns per referred user"),
}

_engine = None
_SessionLocal = None


def get_engine():
    global _engine
    if _engine is None:
        url = settings.DATABASE_URL
        connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
        _engine = create_engine(url, connect_args=connect_args, pool_pre_ping=True)
    return _engine


def get_session_factory():
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(bind=get_engine(), autoflush=False, autocommit=False, expire_on_commit=False)
    return _SessionLocal


def get_db():
    """FastAPI dependency: yields a session, closes it afterwards."""
    db = get_session_factory()()
    try:
        yield db
    finally:
        db.close()


def new_session() -> Session:
    """Standalone session (bot / scripts). Caller must close it."""
    return get_session_factory()()


def seed_settings(db: Session) -> None:
    for key, (value, description) in DEFAULT_SETTINGS.items():
        if db.query(SystemSetting).filter_by(key=key).first() is None:
            db.add(SystemSetting(key=key, value=value, description=description))
    db.commit()


def init_db() -> None:
    """Create tables (dev/test convenience) and seed default settings."""
    Base.metadata.create_all(bind=get_engine())
    db = new_session()
    try:
        seed_settings(db)
    finally:
        db.close()


def get_setting(db: Session, key: str, default: str | None = None) -> str | None:
    row = db.query(SystemSetting).filter_by(key=key).first()
    return row.value if row else default


def get_setting_int(db: Session, key: str, default: int) -> int:
    raw = get_setting(db, key)
    try:
        return int(raw) if raw is not None else default
    except ValueError:
        return default
