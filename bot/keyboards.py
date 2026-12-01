"""Inline keyboards for the bot."""
from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from .db import settings


def mini_app_button(text: str = "🚀 Open Mini App", url: str | None = None) -> InlineKeyboardButton | None:
    target = url or settings.MINI_APP_URL
    if not target:
        return None
    return InlineKeyboardButton(text=text, web_app=WebAppInfo(url=target))


def start_keyboard() -> InlineKeyboardMarkup:
    buttons = []
    btn = mini_app_button()
    if btn:
        buttons.append([btn])
    buttons.append([
        InlineKeyboardButton(text="💰 Balance", callback_data="nav:balance"),
        InlineKeyboardButton(text="🎬 Earn XP", callback_data="nav:earn"),
    ])
    buttons.append([
        InlineKeyboardButton(text="👑 Premium", callback_data="nav:premium"),
        InlineKeyboardButton(text="👥 Referral", callback_data="nav:referral"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def admin_dashboard_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 Overview", callback_data="adm:overview"),
         InlineKeyboardButton(text="👥 Users", callback_data="adm:users")],
        [InlineKeyboardButton(text="💸 Pending withdrawals", callback_data="adm:pending"),
         InlineKeyboardButton(text="✅ Completed", callback_data="adm:completed")],
        [InlineKeyboardButton(text="🎁 Reward config", callback_data="adm:reward"),
         InlineKeyboardButton(text="👑 Premium config", callback_data="adm:premium")],
        [InlineKeyboardButton(text="📣 Announcements", callback_data="adm:announce"),
         InlineKeyboardButton(text="📜 Audit logs", callback_data="adm:audit")],
    ])


def back_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Back to dashboard", callback_data="adm:dashboard")]
    ])


def confirm_keyboard(action: str, target: str) -> InlineKeyboardMarkup:
    """Yes/Cancel confirmation for sensitive admin actions."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Yes, confirm", callback_data=f"confirm:{action}:{target}"),
            InlineKeyboardButton(text="❌ Cancel", callback_data="adm:dashboard"),
        ]
    ])
