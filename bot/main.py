"""UNIXE Telegram bot entrypoint (aiogram 3.x).

Polling is the working default. If WEBHOOK_URL is set, the bot runs a
simple aiohttp webhook via aiogram's SimpleRequestHandler (documented in
DEPLOY.md — polling needs an always-on process; free tiers sleep, so
webhook + a free host that wakes on request can be more reliable).
"""
from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.types import BotCommand

# Make `backend.app` importable (bot/db.py also does this).
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from bot.db import new_session, seed_settings, settings  # noqa: E402
from bot.handlers import admin as admin_handlers  # noqa: E402
from bot.handlers import user as user_handlers  # noqa: E402

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("unixe.bot")

COMMANDS = [
    BotCommand(command="start", description="Register & open the Mini App"),
    BotCommand(command="balance", description="Your XP balance"),
    BotCommand(command="earn", description="How to earn XP"),
    BotCommand(command="premium", description="Premium & VIP plans"),
    BotCommand(command="referral", description="Your referral code & link"),
    BotCommand(command="withdraw", description="Withdraw XP"),
    BotCommand(command="history", description="Last 10 transactions"),
    BotCommand(command="help", description="Help"),
    BotCommand(command="admin", description="Admin dashboard"),
    BotCommand(command="stats", description="Admin: stats"),
    BotCommand(command="pending", description="Admin: pending withdrawals"),
]


async def main() -> None:
    if not settings.BOT_TOKEN:
        log.error("BOT_TOKEN is not set — copy .env.example to .env and fill it in.")
        sys.exit(1)
    # Create tables + seed settings if the backend has never run.
    db = new_session()
    try:
        from backend.app.models import Base
        from backend.app.database import get_engine

        Base.metadata.create_all(bind=get_engine())
        seed_settings(db)
    finally:
        db.close()

    bot = Bot(token=settings.BOT_TOKEN)
    dp = Dispatcher()
    dp.include_router(user_handlers.router)
    dp.include_router(admin_handlers.router)
    await bot.set_my_commands(COMMANDS)
    log.info("UNIXE bot started (polling).")

    if settings.WEBHOOK_URL:
        # Webhook mode: aiohttp server with aiogram's SimpleRequestHandler.
        from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
        from aiohttp import web

        webhook_path = "/webhook"
        await bot.set_webhook(f"{settings.WEBHOOK_URL.rstrip('/')}{webhook_path}")
        app = web.Application()
        SimpleRequestHandler(dispatcher=dp, bot=bot).register(app, path=webhook_path)
        setup_application(app, dp, bot=bot)
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, "0.0.0.0", 8080)
        await site.start()
        log.info("Webhook listening on :8080%s", webhook_path)
        await asyncio.Event().wait()
    else:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
