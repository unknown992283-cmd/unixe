"""Admin bot handlers: dashboard, stats, users, withdrawals, config,
announcements. Every action checks ADMIN_IDS first and is audited in the DB.
Sensitive actions (approve/reject/ban) require inline confirmation.
"""
from __future__ import annotations

import asyncio
import datetime as _dt

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from ..db import (
    AdminAuditLog,
    BannedUser,
    MonetagPostback,
    PremiumSubscription,
    RewardTransaction,
    SystemSetting,
    User,
    WithdrawalRequest,
    get_setting_int,
    is_admin,
    lock_balance,
    new_session,
)
from ..keyboards import admin_dashboard_keyboard, back_keyboard, confirm_keyboard

router = Router()


class AnnouncementStates(StatesGroup):
    waiting_message = State()
    waiting_confirm = State()


async def notify_user(bot, telegram_id: int, text: str) -> bool:
    """Send a notification to a user. Used for withdrawal status updates
    after admin approve/reject (backend + bot are separate processes, so the
    bot sends these — see DEPLOY.md)."""
    try:
        await bot.send_message(telegram_id, text)
        return True
    except Exception:
        return False


def _admin_only(message: Message) -> bool:
    return is_admin(message.from_user.id)


def _audit(db, admin_id: int, action: str, target: str | None = None, details: dict | None = None):
    db.add(AdminAuditLog(admin_id=admin_id, action=action, target=target, details=details))


@router.message(Command("admin"))
async def cmd_admin(message: Message):
    if not _admin_only(message):
        await message.answer("⛔ Not authorized.")
        return
    await message.answer("🛠 *Admin Dashboard*", parse_mode="Markdown", reply_markup=admin_dashboard_keyboard())


@router.message(Command("stats"))
async def cmd_stats(message: Message):
    if not _admin_only(message):
        return
    db = new_session()
    try:
        now = _dt.datetime.now(_dt.timezone.utc)
        day_ago = now - _dt.timedelta(hours=24)
        from sqlalchemy import func

        total_users = db.query(func.count(User.id)).scalar() or 0
        active_24h = db.query(func.count(User.id)).filter(User.last_active_at >= day_ago).scalar() or 0
        from ..db import Balance

        total_xp = db.query(func.coalesce(func.sum(Balance.lifetime_earned), 0)).scalar() or 0
        valued = db.query(func.count(MonetagPostback.id)).filter_by(reward_event_type="valued").scalar() or 0
        non_valued = db.query(func.count(MonetagPostback.id)).filter_by(reward_event_type="non_valued").scalar() or 0
        pending = db.query(func.count(WithdrawalRequest.id)).filter_by(status="PENDING").scalar() or 0
        text = (
            "📊 *Stats*\n\n"
            f"Total users: *{total_users}*\n"
            f"Active (24h): *{active_24h}*\n"
            f"Total XP issued: *{int(total_xp)}*\n"
            f"Monetag valued: *{valued}* | non-valued: *{non_valued}*\n"
            f"Pending withdrawals: *{pending}*"
        )
        await message.answer(text, parse_mode="Markdown")
    finally:
        db.close()


@router.message(Command("users"))
async def cmd_users(message: Message):
    if not _admin_only(message):
        return
    db = new_session()
    try:
        users = db.query(User).order_by(User.created_at.desc()).limit(10).all()
        lines = ["👥 *Recent users*\n"]
        for u in users:
            lines.append(f"`{u.telegram_id}` — {u.first_name or ''} (@{u.username or '-'})")
        lines.append("\nUse /user <telegram_id> for details.")
        await message.answer("\n".join(lines), parse_mode="Markdown")
    finally:
        db.close()


@router.message(Command("user"))
async def cmd_user(message: Message):
    if not _admin_only(message):
        return
    parts = (message.text or "").split()
    if len(parts) < 2 or not parts[1].isdigit():
        await message.answer("Usage: /user <telegram_id>")
        return
    db = new_session()
    try:
        user = db.query(User).filter_by(telegram_id=int(parts[1])).first()
        if user is None:
            await message.answer("User not found.")
            return
        from ..db import Balance

        bal = db.query(Balance).filter_by(user_id=user.id).first()
        banned = db.query(BannedUser).filter_by(telegram_id=user.telegram_id).first()
        text = (
            f"👤 *{user.first_name or ''}* (`{user.telegram_id}`)\n"
            f"Username: @{user.username or '-'}\n"
            f"Available XP: *{bal.available_xp if bal else 0}*\n"
            f"Lifetime XP: *{bal.lifetime_earned if bal else 0}*\n"
            f"Banned: *{'yes — ' + (banned.reason or '') if banned else 'no'}*\n"
            f"Joined: {user.created_at}"
        )
        await message.answer(text, parse_mode="Markdown")
    finally:
        db.close()


@router.message(Command("pending"))
async def cmd_pending(message: Message):
    if not _admin_only(message):
        return
    db = new_session()
    try:
        rows = db.query(WithdrawalRequest).filter_by(status="PENDING").order_by(WithdrawalRequest.created_at).limit(10).all()
        if not rows:
            await message.answer("No pending withdrawals. ✅")
            return
        lines = ["💸 *Pending withdrawals*\n"]
        for r in rows:
            user = db.query(User).filter_by(id=r.user_id).first()
            lines.append(f"#{r.id} — `{user.telegram_id if user else '?'}` — {r.amount} XP via {r.method}")
        lines.append("\n/approve <id> [reference]  •  /reject <id> <reason>")
        await message.answer("\n".join(lines), parse_mode="Markdown")
    finally:
        db.close()


def _get_withdrawal(db, wid: int):
    return db.query(WithdrawalRequest).filter_by(id=wid).first()


@router.message(Command("approve"))
async def cmd_approve(message: Message):
    if not _admin_only(message):
        return
    parts = (message.text or "").split(maxsplit=2)
    if len(parts) < 2 or not parts[1].isdigit():
        await message.answer("Usage: /approve <id> [payment_reference]")
        return
    wid = int(parts[1])
    ref = parts[2] if len(parts) > 2 else None
    await message.answer(
        f"Approve withdrawal #{wid}?\nReference: {ref or '-'}",
        reply_markup=confirm_keyboard("approve", f"{wid}:{ref or ''}"),
    )


@router.message(Command("reject"))
async def cmd_reject(message: Message):
    if not _admin_only(message):
        return
    parts = (message.text or "").split(maxsplit=2)
    if len(parts) < 3 or not parts[1].isdigit():
        await message.answer("Usage: /reject <id> <reason>")
        return
    wid = int(parts[1])
    await message.answer(
        f"Reject withdrawal #{wid} and refund the XP?\nReason: {parts[2]}",
        reply_markup=confirm_keyboard("reject", f"{wid}:{parts[2]}"),
    )


@router.message(Command("ban"))
async def cmd_ban(message: Message):
    if not _admin_only(message):
        return
    parts = (message.text or "").split(maxsplit=2)
    if len(parts) < 2 or not parts[1].isdigit():
        await message.answer("Usage: /ban <telegram_id> [reason]")
        return
    reason = parts[2] if len(parts) > 2 else None
    await message.answer(
        f"Ban user `{parts[1]}`?\nReason: {reason or '-'}",
        parse_mode="Markdown",
        reply_markup=confirm_keyboard("ban", f"{parts[1]}:{reason or ''}"),
    )


@router.message(Command("unban"))
async def cmd_unban(message: Message):
    if not _admin_only(message):
        return
    parts = (message.text or "").split()
    if len(parts) < 2 or not parts[1].isdigit():
        await message.answer("Usage: /unban <telegram_id>")
        return
    tid = int(parts[1])
    db = new_session()
    try:
        row = db.query(BannedUser).filter_by(telegram_id=tid).first()
        if row is not None:
            db.delete(row)
        _audit(db, message.from_user.id, "user_unban", str(tid))
        db.commit()
        await message.answer(f"✅ User `{tid}` unbanned.", parse_mode="Markdown")
    finally:
        db.close()


@router.message(Command("setreward"))
async def cmd_setreward(message: Message):
    if not _admin_only(message):
        return
    parts = (message.text or "").split()
    if len(parts) < 2 or not parts[1].isdigit():
        await message.answer("Usage: /setreward <xp_per_ad>")
        return
    db = new_session()
    try:
        row = db.query(SystemSetting).filter_by(key="reward_xp_per_ad").first()
        row.value = parts[1]
        _audit(db, message.from_user.id, "setting_update", "reward_xp_per_ad", {"value": parts[1]})
        db.commit()
        await message.answer(f"✅ Reward per ad set to *{parts[1]} XP*.", parse_mode="Markdown")
    finally:
        db.close()


@router.message(Command("setpremium"))
async def cmd_setpremium(message: Message):
    if not _admin_only(message):
        return
    parts = (message.text or "").split()
    if len(parts) < 3 or parts[1].upper() not in ("PREMIUM", "VIP") or not parts[2].isdigit():
        await message.answer("Usage: /setpremium <PREMIUM|VIP> <xp>")
        return
    key = "premium_cost" if parts[1].upper() == "PREMIUM" else "vip_cost"
    db = new_session()
    try:
        row = db.query(SystemSetting).filter_by(key=key).first()
        row.value = parts[2]
        _audit(db, message.from_user.id, "setting_update", key, {"value": parts[2]})
        db.commit()
        await message.answer(f"✅ {parts[1].upper()} cost set to *{parts[2]} XP*.", parse_mode="Markdown")
    finally:
        db.close()


@router.message(Command("announcement"))
async def cmd_announcement(message: Message, state: FSMContext):
    if not _admin_only(message):
        return
    await state.set_state(AnnouncementStates.waiting_message)
    await message.answer("📣 Send the announcement message (or /cancel):")


@router.message(AnnouncementStates.waiting_message)
async def announcement_received(message: Message, state: FSMContext):
    if (message.text or "").strip() == "/cancel":
        await state.clear()
        await message.answer("Announcement cancelled.")
        return
    await state.update_data(message=message.text)
    await state.set_state(AnnouncementStates.waiting_confirm)
    await message.answer(
        f"Send this announcement to ALL users?\n\n{message.text}",
        reply_markup=confirm_keyboard("announce", "broadcast"),
    )


@router.callback_query(F.data.startswith("confirm:"))
async def confirm_callback(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Not authorized.", show_alert=True)
        return
    _, action, target = callback.data.split(":", 2)
    db = new_session()
    try:
        if action == "approve":
            wid_str, ref = target.split(":", 1)
            row = _get_withdrawal(db, int(wid_str))
            if row is None or row.status != "PENDING":
                await callback.answer("Withdrawal not found or not pending.", show_alert=True)
                return
            row.status = "APPROVED"
            row.payment_reference = ref or None
            row.reviewed_by = callback.from_user.id
            _audit(db, callback.from_user.id, "withdrawal_approve", wid_str, {"payment_reference": ref or None})
            db.commit()
            await callback.message.edit_text(f"✅ Withdrawal #{wid_str} APPROVED.\nReference: {ref or '-'}")
            await notify_user(callback.bot, _telegram_id_of(db, row.user_id), f"✅ Your withdrawal #{wid_str} ({row.amount} XP via {row.method}) was approved. Reference: {ref or '-'}")
        elif action == "reject":
            wid_str, reason = target.split(":", 1)
            row = _get_withdrawal(db, int(wid_str))
            if row is None or row.status != "PENDING":
                await callback.answer("Withdrawal not found or not pending.", show_alert=True)
                return
            row.status = "REJECTED"
            row.admin_note = reason
            row.reviewed_by = callback.from_user.id
            balance = lock_balance(db, row.user_id)
            balance.available_xp += row.amount
            db.add(RewardTransaction(user_id=row.user_id, type="withdrawal_refund", amount=row.amount, reason=f"Withdrawal #{row.id} rejected", ref_id=str(row.id)))
            _audit(db, callback.from_user.id, "withdrawal_reject", wid_str, {"reason": reason, "refunded_xp": row.amount})
            db.commit()
            await callback.message.edit_text(f"❌ Withdrawal #{wid_str} REJECTED and {row.amount} XP refunded.")
            await notify_user(callback.bot, _telegram_id_of(db, row.user_id), f"❌ Your withdrawal #{wid_str} was rejected ({reason}). {row.amount} XP was refunded to your balance.")
        elif action == "ban":
            tid_str, reason = target.split(":", 1)
            tid = int(tid_str)
            if db.query(BannedUser).filter_by(telegram_id=tid).first() is None:
                db.add(BannedUser(telegram_id=tid, reason=reason or None, banned_by=callback.from_user.id))
            _audit(db, callback.from_user.id, "user_ban", tid_str, {"reason": reason or None})
            db.commit()
            await callback.message.edit_text(f"🚫 User `{tid}` banned.", parse_mode="Markdown")
        elif action == "announce":
            data = await state.get_data()
            text = data.get("message", "")
            await state.clear()
            if not text:
                await callback.answer("No announcement text.", show_alert=True)
                return
            _audit(db, callback.from_user.id, "announcement", None, {"message": text})
            db.commit()
            await callback.message.edit_text("📣 Broadcasting announcement…")
            sent = await _broadcast(callback.bot, text)
            await callback.message.edit_text(f"📣 Announcement sent to {sent} users.")
        await callback.answer()
    finally:
        db.close()


def _telegram_id_of(db, user_id: int) -> int | None:
    user = db.query(User).filter_by(id=user_id).first()
    return user.telegram_id if user else None


async def _broadcast(bot, text: str) -> int:
    """Rate-limited broadcast to all users (Telegram ~30 msg/s; stay well
    under it). Returns number of successful sends."""
    db = new_session()
    try:
        ids = [row[0] for row in db.query(User.telegram_id).all()]
    finally:
        db.close()
    sent = 0
    for tid in ids:
        if await notify_user(bot, tid, f"📣 *UNIXE Announcement*\n\n{text}"):
            sent += 1
        await asyncio.sleep(0.05)
    return sent


@router.callback_query(F.data.startswith("adm:"))
async def admin_dashboard_callback(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Not authorized.", show_alert=True)
        return
    section = callback.data.split(":", 1)[1]
    db = new_session()
    try:
        from sqlalchemy import func

        if section == "dashboard":
            await callback.message.edit_text("🛠 *Admin Dashboard*", parse_mode="Markdown", reply_markup=admin_dashboard_keyboard())
        elif section == "overview":
            total_users = db.query(func.count(User.id)).scalar() or 0
            pending = db.query(func.count(WithdrawalRequest.id)).filter_by(status="PENDING").scalar() or 0
            valued = db.query(func.count(MonetagPostback.id)).filter_by(reward_event_type="valued").scalar() or 0
            text = f"📊 *Overview*\n\nUsers: *{total_users}*\nValued Monetag events: *{valued}*\nPending withdrawals: *{pending}*"
            await callback.message.edit_text(text, parse_mode="Markdown", reply_markup=back_keyboard())
        elif section == "users":
            users = db.query(User).order_by(User.created_at.desc()).limit(10).all()
            lines = ["👥 *Latest users*\n"] + [f"`{u.telegram_id}` — {u.first_name or ''} (@{u.username or '-'})" for u in users]
            await callback.message.edit_text("\n".join(lines), parse_mode="Markdown", reply_markup=back_keyboard())
        elif section == "pending":
            rows = db.query(WithdrawalRequest).filter_by(status="PENDING").order_by(WithdrawalRequest.created_at).limit(10).all()
            lines = ["💸 *Pending withdrawals*\n"] + [
                f"#{r.id} — {r.amount} XP via {r.method}" for r in rows
            ] or ["No pending withdrawals. ✅"]
            await callback.message.edit_text("\n".join(lines), parse_mode="Markdown", reply_markup=back_keyboard())
        elif section == "completed":
            rows = db.query(WithdrawalRequest).filter(WithdrawalRequest.status.in_(["APPROVED", "PAID"])).order_by(WithdrawalRequest.created_at.desc()).limit(10).all()
            lines = ["✅ *Completed withdrawals*\n"] + [
                f"#{r.id} — {r.amount} XP via {r.method} ({r.status})" for r in rows
            ] or ["None yet."]
            await callback.message.edit_text("\n".join(lines), parse_mode="Markdown", reply_markup=back_keyboard())
        elif section == "reward":
            reward = get_setting_int(db, "reward_xp_per_ad", 10)
            limit = get_setting_int(db, "daily_earn_limit", 20)
            ref = get_setting_int(db, "referral_reward_xp", 50)
            min_wd = get_setting_int(db, "min_withdrawal_xp", 1000)
            text = (f"🎁 *Reward config*\n\nReward per ad: *{reward} XP*\nDaily limit: *{limit}*\nReferral reward: *{ref} XP*\nMin withdrawal: *{min_wd} XP*\n\nChange with /setreward <xp>")
            await callback.message.edit_text(text, parse_mode="Markdown", reply_markup=back_keyboard())
        elif section == "premium":
            pc = get_setting_int(db, "premium_cost", 5000)
            vc = get_setting_int(db, "vip_cost", 15000)
            active = db.query(func.count(PremiumSubscription.id)).filter_by(active=True).scalar() or 0
            text = f"👑 *Premium config*\n\nPREMIUM: *{pc} XP*\nVIP: *{vc} XP*\nActive subs: *{active}*\n\nChange with /setpremium <tier> <xp>"
            await callback.message.edit_text(text, parse_mode="Markdown", reply_markup=back_keyboard())
        elif section == "announce":
            await callback.message.edit_text("📣 Use /announcement to write and broadcast a message to all users.", reply_markup=back_keyboard())
        elif section == "audit":
            rows = db.query(AdminAuditLog).order_by(AdminAuditLog.created_at.desc()).limit(10).all()
            lines = ["📜 *Recent audit log*\n"] + [
                f"`{r.admin_id}` {r.action} {r.target or ''}" for r in rows
            ] or ["No entries yet."]
            await callback.message.edit_text("\n".join(lines), parse_mode="Markdown", reply_markup=back_keyboard())
        await callback.answer()
    finally:
        db.close()
