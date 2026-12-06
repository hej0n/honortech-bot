from __future__ import annotations

import asyncio
import logging
import os
import sys
from logging.handlers import RotatingFileHandler

import aiohttp
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, BotCommandScopeDefault, ErrorEvent

from catalog import CATALOG
from config import CONFIG
from database import DB
from handlers import setup_routers


def setup_logging() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    CONFIG.log_path.parent.mkdir(parents=True, exist_ok=True)
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%d.%m.%Y %H:%M:%S",
    )

    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(formatter)

    file_handler = RotatingFileHandler(
        CONFIG.log_path,
        maxBytes=1_500_000,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)

    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.handlers.clear()
    root.addHandler(console)
    root.addHandler(file_handler)

    logging.getLogger("aiogram.event").setLevel(logging.WARNING)


async def set_commands(bot: Bot) -> None:
    commands = [
        BotCommand(command="start", description="Открыть меню"),
        BotCommand(command="menu", description="Главное меню"),
        BotCommand(command="support", description="Поддержка"),
    ]
    if CONFIG.webapp_url:
        commands.append(BotCommand(command="app", description="Открыть приложение"))
    try:
        await bot.set_my_commands(commands, scope=BotCommandScopeDefault())
    except Exception as exc:
        logging.getLogger(__name__).warning("Could not set bot commands: %s", exc)


async def on_error(event: ErrorEvent) -> bool:
    exc = event.exception
    logger = logging.getLogger("honortech.errors")
    if isinstance(exc, TelegramBadRequest):
        text = str(exc).lower()
        if "message is not modified" in text or "query is too old" in text:
            return True
        logger.warning("TelegramBadRequest: %s", exc)
        return True
    logger.exception("Unhandled error while processing update", exc_info=exc)
    return True


async def _backup_loop() -> None:
    while True:
        await asyncio.sleep(600)
        await CATALOG.backup_database()


async def _keep_awake() -> None:
    """Не даёт бесплатному хостингу уснуть от бездействия."""
    base = os.getenv("RENDER_EXTERNAL_URL", "").strip()
    if not base:
        host = os.getenv("SPACE_HOST", "").strip()
        if not host:
            space_id = os.getenv("SPACE_ID", "").strip()
            if "/" in space_id:
                user, name = space_id.split("/", 1)
                host = f"{user}-{name}.hf.space".lower().replace("_", "-")
        if host:
            base = f"https://{host}"
    if not base:
        return
    url = base.rstrip("/") + "/health"
    while True:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=15) as response:
                    await response.read()
        except Exception:
            pass
        await asyncio.sleep(600)


async def main() -> None:
    setup_logging()
    logger = logging.getLogger("honortech")

    if not CONFIG.bot_token:
        logger.error(
            "BOT_TOKEN не задан. Создай файл .env рядом с bot.py и укажи "
            "BOT_TOKEN=<токен из @BotFather>."
        )
        return

    if ":" not in CONFIG.bot_token:
        logger.warning(
            "Токен выглядит необычно (нет «:»). Проверь значение BOT_TOKEN."
        )

    session = AiohttpSession(proxy=CONFIG.proxy_url) if CONFIG.proxy_url else None
    bot = Bot(
        token=CONFIG.bot_token,
        session=session,
        default=DefaultBotProperties(
            parse_mode=ParseMode.HTML,
            link_preview_is_disabled=True,
        ),
    )
    dispatcher = Dispatcher(storage=MemoryStorage())
    dispatcher.include_router(setup_routers())
    dispatcher.errors.register(on_error)

    tasks: list[asyncio.Task] = []
    try:
        if await CATALOG.restore_database():
            logger.info("SQLite восстановлен из резервной копии Firestore")
        await DB.init()
        await CATALOG.backup_database()
        await set_commands(bot)

        me = await bot.get_me()
        logger.info("HonorTech запущен как @%s (id=%s)", me.username, me.id)
        logger.info(
            "Администраторы: %s • Поддержка: %s",
            ", ".join(str(item) for item in sorted(CONFIG.admin_ids)),
            CONFIG.support_id,
        )

        tasks = [
            asyncio.create_task(_backup_loop()),
            asyncio.create_task(_keep_awake()),
        ]
        await bot.delete_webhook(drop_pending_updates=False)
        await dispatcher.start_polling(
            bot,
            allowed_updates=dispatcher.resolve_used_update_types(),
        )
    except Exception as exc:
        logger.exception("Бот остановлен из-за ошибки: %s", exc)
    finally:
        for task in tasks:
            task.cancel()
        await CATALOG.backup_database()
        await bot.session.close()
        logger.info("HonorTech остановлен")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass
