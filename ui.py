from __future__ import annotations

import logging
from typing import Any

from aiogram import Bot
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import FSInputFile, InlineKeyboardMarkup, InputMediaPhoto, Message

from content import COVERS
from storage import is_local, local_path

logger = logging.getLogger(__name__)

_COVER_CACHE: dict[str, str] = {}


def _is_not_modified(exc: Exception) -> bool:
    return "message is not modified" in str(exc).lower()


def _resolve_photo(photo: str) -> str | FSInputFile:
    if photo in COVERS:
        cached = _COVER_CACHE.get(photo)
        if cached:
            return cached
        return FSInputFile(COVERS[photo])
    if is_local(photo):
        path = local_path(photo)
        if path is None or not path.exists():
            raise FileNotFoundError(f"Локальное превью не найдено: {photo}")
        return FSInputFile(path)
    return photo


def _remember_cover(photo: str, message: Message) -> None:
    if photo in COVERS and getattr(message, "photo", None):
        _COVER_CACHE[photo] = message.photo[-1].file_id


def has_photo(message: Any) -> bool:
    return bool(getattr(message, "photo", None))


async def safe_delete(message: Message) -> None:
    try:
        await message.delete()
    except Exception:
        pass


async def send_photo(
    bot: Bot,
    chat_id: int,
    photo: str,
    caption: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> Message:
    message = await bot.send_photo(
        chat_id=chat_id,
        photo=_resolve_photo(photo),
        caption=caption,
        reply_markup=reply_markup,
        parse_mode=ParseMode.HTML,
    )
    _remember_cover(photo, message)
    return message


async def edit_photo(
    message: Message,
    photo: str,
    caption: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> Message:
    try:
        edited = await message.edit_media(
            media=InputMediaPhoto(
                media=_resolve_photo(photo),
                caption=caption,
                parse_mode=ParseMode.HTML,
            ),
            reply_markup=reply_markup,
        )
    except TelegramBadRequest as exc:
        if _is_not_modified(exc):
            return message
        raise
    _remember_cover(photo, edited)
    return edited


async def show_photo(
    bot: Bot,
    chat_id: int,
    photo: str,
    caption: str,
    reply_markup: InlineKeyboardMarkup | None = None,
    *,
    screen_message: Message | None = None,
) -> Message:
    if screen_message is not None and has_photo(screen_message):
        try:
            return await edit_photo(screen_message, photo, caption, reply_markup)
        except (TelegramBadRequest, FileNotFoundError):
            pass
    if screen_message is not None:
        await safe_delete(screen_message)
    return await send_photo(bot, chat_id, photo, caption, reply_markup)


async def send_text(
    bot: Bot,
    chat_id: int,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> Message:
    return await bot.send_message(
        chat_id=chat_id,
        text=text,
        reply_markup=reply_markup,
        parse_mode=ParseMode.HTML,
        disable_web_page_preview=True,
    )


async def edit_text(
    message: Message,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> Message:
    try:
        return await message.edit_text(
            text=text,
            reply_markup=reply_markup,
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )
    except TelegramBadRequest as exc:
        if _is_not_modified(exc):
            return message
        raise


async def edit_by_id(
    bot: Bot,
    chat_id: int,
    message_id: int,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> bool:
    """Edit a text message by id. Returns False when it cannot be edited."""
    try:
        await bot.edit_message_text(
            chat_id=chat_id,
            message_id=message_id,
            text=text,
            reply_markup=reply_markup,
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )
        return True
    except TelegramBadRequest as exc:
        return _is_not_modified(exc)


async def show_text(
    bot: Bot,
    chat_id: int,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
    *,
    screen_message: Message | None = None,
) -> Message:
    if screen_message is not None and not has_photo(screen_message):
        try:
            return await edit_text(screen_message, text, reply_markup)
        except TelegramBadRequest:
            pass
    if screen_message is not None:
        await safe_delete(screen_message)
    return await send_text(bot, chat_id, text, reply_markup)


async def send_payload(
    bot: Bot,
    chat_id: int,
    file_type: str,
    file_id: str,
    caption: str,
    file_name: str | None = None,
) -> Message:
    payload: str | FSInputFile = file_id
    if is_local(file_id):
        path = local_path(file_id)
        if path is None or not path.exists():
            raise FileNotFoundError(f"Локальный файл не найден: {file_id}")
        payload = FSInputFile(path, filename=file_name or path.name)

    if file_type == "video":
        return await bot.send_video(
            chat_id=chat_id, video=payload, caption=caption, parse_mode=ParseMode.HTML
        )
    if file_type == "animation":
        return await bot.send_animation(
            chat_id=chat_id,
            animation=payload,
            caption=caption,
            parse_mode=ParseMode.HTML,
        )
    if file_type == "audio":
        return await bot.send_audio(
            chat_id=chat_id, audio=payload, caption=caption, parse_mode=ParseMode.HTML
        )
    if file_type == "photo":
        return await bot.send_photo(
            chat_id=chat_id, photo=payload, caption=caption, parse_mode=ParseMode.HTML
        )
    return await bot.send_document(
        chat_id=chat_id, document=payload, caption=caption, parse_mode=ParseMode.HTML
    )
