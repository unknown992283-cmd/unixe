"""User-facing bot handlers: /start, /balance, /earn, /premium, /referral,
/withdraw, /history, /help + nav callbacks."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, Message

from ..db import (
    get_or_create_balance,
    get_setting_int,
    new_session,
    settings,
    tg_user_dict,
    upsert_user,
)
from ..keyboards import mini_app_button, start_keyboard
from ..models_helpers import active_premium_for, referral_stats

router = Router()


def _welcome_text(first_name: str) -> str:
    return (
        f"👋 Welcome to UNIXE, {first_name}!\n\n"
        "🎬 Watch ads to earn XP\n"
        "👑 Unlock Premium & VIP with XP\n"
        "💸 Withdraw your XP via bKash, Nagad or Bank transfer\n\n"
        "Tap below to open the Mini App and start earning!"
    )


@router.message(CommandStart())
async def cmd_start(message: Message):
    db = new_session()
    try:
        payload = (message.text or "").split(maxsplit=1)[1] if len((message.text or "").split()) > 1 else None
        user = upsert_user(db, tg_user_dict(message.from_user), start_param=payload)
        await message.answer(_welcome_text(user.first_name or "friend"), reply_markup=start_keyboard())
    finally:
        db.close()


@router.message(Command("balance"))
async def cmd_balance(message: Message):
    await _send_balance(message)


async def _send_balance(message: Message):
    db = new_session()
    try:
        user = upsert_user(db, tg_user_dict(message.from_user))
        balance = get_or_create_balance(db, user.id)
        premium = active_premium_for(db, user.id)
        text = (
            "💰 *Your Balance*\n\n"
            f"Available XP: *{balance.available_xp}*\n"
            f"Total XP: *{balance.total_xp}*\n"
            f"Lifetime earned: *{balance.lifetime_earned}*\n"
            f"XP spent: *{balance.xp_spent}*\n"
            f"Premium: *{premium.tier if premium else 'FREE'}*"
        )
        await message.answer(text, parse_mode="Markdown")
    finally:
        db.close()


@router.message(Command("earn"))
async def cmd_earn(message: Message):
    db = new_session()
    try:
        reward = get_setting_int(db, "reward_xp_per_ad", 10)
        limit = get_setting_int(db, "daily_earn_limit", 20)
    finally:
        db.close()
    text = (
        "🎬 *Earn XP*\n\n"
        f"Watch a Monetag ad and earn *{reward} XP* per valued view.\n"
        f"Daily limit: *{limit}* ads.\n\n"
        "Open the Mini App and tap Earn — the reward is credited by the "
        "server once Monetag confirms a valued view."
    )
    btn = mini_app_button("🎬 Open Mini App to Earn", (settings.MINI_APP_URL + "?tab=earn") if settings.MINI_APP_URL else None)
    from aiogram.types import InlineKeyboardMarkup

    markup = InlineKeyboardMarkup(inline_keyboard=[[btn]]) if btn else None
    await message.answer(text, parse_mode="Markdown", reply_markup=markup)


@router.message(Command("premium"))
async def cmd_premium(message: Message):
    db = new_session()
    try:
        premium_cost = get_setting_int(db, "premium_cost", 5000)
        vip_cost = get_setting_int(db, "vip_cost", 15000)
        premium = active_premium_for(db, message.from_user.id)
    finally:
        db.close()
    current = premium.tier if premium else "FREE"
    text = (
        "👑 *Premium Plans*\n\n"
        f"Your plan: *{current}*\n\n"
        f"PREMIUM — *{premium_cost} XP* / 30 days\n"
        "• 2x XP per ad • Premium badge • Priority withdrawals\n\n"
        f"VIP — *{vip_cost} XP* / 30 days\n"
        "• 3x XP per ad • VIP badge • Priority withdrawals • Exclusive rewards\n\n"
        "Unlock from the Mini App → Premium tab."
    )
    await message.answer(text, parse_mode="Markdown")


@router.message(Command("referral"))
async def cmd_referral(message: Message):
    db = new_session()
    try:
        user = upsert_user(db, tg_user_dict(message.from_user))
        count, earned = referral_stats(db, user.id)
        reward = get_setting_int(db, "referral_reward_xp", 50)
    finally:
        db.close()
    bot = settings.BOT_USERNAME or ""
    link = f"https://t.me/{bot}?start=ref_{user.referral_code}" if bot else f"Your code: {user.referral_code}"
    text = (
        "👥 *Referral*\n\n"
        f"Your code: `{user.referral_code}`\n"
        f"Your link: {link}\n\n"
        f"Invited: *{count}* users\n"
        f"Earned: *{earned} XP*\n"
        f"Reward per invite: *{reward} XP*"
    )
    await message.answer(text, parse_mode="Markdown")


@router.message(Command("withdraw"))
async def cmd_withdraw(message: Message):
    db = new_session()
    try:
        min_xp = get_setting_int(db, "min_withdrawal_xp", 1000)
        user = upsert_user(db, tg_user_dict(message.from_user))
        balance = get_or_create_balance(db, user.id)
    finally:
        db.close()
    text = (
        "💸 *Withdraw*\n\n"
        f"Minimum withdrawal: *{min_xp} XP*\n"
        f"Your available XP: *{balance.available_xp}*\n\n"
        "Methods: bKash, Nagad, Bank transfer.\n"
        "Request a withdrawal from the Mini App → Withdraw tab. "
        "Admins review each request manually."
    )
    btn = mini_app_button("💸 Open Withdraw", (settings.MINI_APP_URL + "?tab=withdraw") if settings.MINI_APP_URL else None)
    from aiogram.types import InlineKeyboardMarkup

    markup = InlineKeyboardMarkup(inline_keyboard=[[btn]]) if btn else None
    await message.answer(text, parse_mode="Markdown", reply_markup=markup)


@router.message(Command("history"))
async def cmd_history(message: Message):
    from ..models_helpers import last_transactions

    db = new_session()
    try:
        user = upsert_user(db, tg_user_dict(message.from_user))
        rows = last_transactions(db, user.id, 10)
    finally:
        db.close()
    if not rows:
        await message.answer("No transactions yet. Watch an ad to earn your first XP! 🎬")
        return
    lines = ["📜 *Last 10 transactions*\n"]
    for r in rows:
        sign = "+" if r.amount >= 0 else ""
        lines.append(f"`{sign}{r.amount}` XP — {r.type} ({r.reason or ''})")
    await message.answer("\n".join(lines), parse_mode="Markdown")


@router.message(Command("help"))
async def cmd_help(message: Message):
    await message.answer(
        "❓ *UNIXE Help*\n\n"
        "/start — Register & open the Mini App\n"
        "/balance — Your XP balance\n"
        "/earn — How to earn XP\n"
        "/premium — Premium & VIP plans\n"
        "/referral — Your referral code & link\n"
        "/withdraw — Withdraw XP (bKash/Nagad/Bank)\n"
        "/history — Last 10 transactions\n"
        "/help — This message",
        parse_mode="Markdown",
    )


@router.callback_query(F.data.startswith("nav:"))
async def nav_callback(callback: CallbackQuery):
    action = callback.data.split(":", 1)[1]
    await callback.answer()
    fake = callback.message
    # Reuse the command handlers by dispatching on the action.
    if action == "balance":
        await _send_balance(fake)
    elif action == "earn":
        await cmd_earn(fake)
    elif action == "premium":
        await cmd_premium(fake)
    elif action == "referral":
        await cmd_referral(fake)
