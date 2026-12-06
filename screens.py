from __future__ import annotations

from math import ceil
from typing import Any

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, Message

from config import CONFIG, is_admin
from content import get_category
from database import DB
from keyboards import (
    add_category_kb,
    admin_panel_kb,
    catalog_kb,
    delete_confirm_kb,
    edit_cancel_kb,
    edit_preview_kb,
    item_kb,
    main_menu_kb,
    manage_categories_kb,
    manage_item_kb_for,
    manage_list_kb,
    section_kb,
    support_kb,
    support_subpage_kb,
)
import texts as t
from ui import show_photo, show_text

PAGE_SIZE = 5


def _screen_message(event: CallbackQuery | Message) -> Message | None:
    if isinstance(event, CallbackQuery):
        return event.message if isinstance(event.message, Message) else None
    return None


def _chat_id(event: CallbackQuery | Message) -> int:
    if isinstance(event, CallbackQuery):
        if event.message is not None:
            return event.message.chat.id
        return event.from_user.id
    return event.chat.id


async def _photo(
    event: CallbackQuery | Message,
    photo: str,
    caption: str,
    markup,
) -> Message:
    return await show_photo(
        event.bot,
        _chat_id(event),
        photo,
        caption,
        markup,
        screen_message=_screen_message(event),
    )


async def _text(
    event: CallbackQuery | Message,
    text: str,
    markup,
) -> Message:
    return await show_text(
        event.bot,
        _chat_id(event),
        text,
        markup,
        screen_message=_screen_message(event),
    )


async def open_main_menu(event: CallbackQuery | Message) -> Message:
    return await _photo(
        event,
        "main",
        t.main_menu_text(),
        main_menu_kb(is_admin(event.from_user.id if event.from_user else None)),
    )


async def open_section(event: CallbackQuery | Message, category_key: str) -> Message:
    category = get_category(category_key)
    if category is None:
        return await open_main_menu(event)
    count = await DB.count_files(category_key)
    return await _photo(
        event,
        category_key,
        t.section_text(category, count),
        section_kb(category_key, is_admin(event.from_user.id if event.from_user else None)),
    )


async def open_catalog(
    event: CallbackQuery | Message, category_key: str, page: int = 0
) -> Message:
    category = get_category(category_key)
    if category is None:
        return await open_main_menu(event)

    total = await DB.count_files(category_key)
    total_pages = max(1, ceil(total / PAGE_SIZE))
    page = max(0, min(page, total_pages - 1))
    files = await DB.files_page(category_key, limit=PAGE_SIZE, offset=page * PAGE_SIZE)
    return await _photo(
        event,
        category_key,
        t.catalog_text(category, files, page, total_pages),
        catalog_kb(
            category_key,
            files,
            page,
            total_pages,
            is_admin(event.from_user.id if event.from_user else None),
        ),
    )


async def open_item(
    event: CallbackQuery | Message,
    file_id: int,
    page: int = 0,
    *,
    admin_back: bool = False,
) -> Message | None:
    file = await DB.get_file(file_id)
    if file is None:
        return None
    category = get_category(str(file["category"]))
    if category is None:
        return None
    photo = str(file.get("preview_file_id") or category.key)
    caption = t.item_text(file)
    markup = item_kb(file_id, category.key, page, admin_back=admin_back)
    try:
        return await _photo(event, photo, caption, markup)
    except (TelegramBadRequest, FileNotFoundError):
        if photo == category.key:
            raise
        return await _photo(event, category.key, caption, markup)


async def open_support(event: CallbackQuery | Message) -> Message:
    return await _photo(
        event,
        "support",
        t.support_text(
            CONFIG.support_id, CONFIG.support_url, CONFIG.support_username
        ),
        support_kb(CONFIG.support_url),
    )


async def open_quick_answers(event: CallbackQuery | Message) -> Message:
    return await _photo(
        event,
        "support",
        t.quick_answers_text(),
        support_subpage_kb(),
    )


async def open_faq(event: CallbackQuery | Message) -> Message:
    return await _photo(
        event,
        "support",
        t.faq_text(),
        support_subpage_kb(),
    )


async def open_admin_panel(event: CallbackQuery | Message) -> Message:
    stats = await DB.stats()
    return await _text(event, t.admin_panel_text(stats), admin_panel_kb())


async def open_add_categories(event: CallbackQuery | Message) -> Message:
    return await _text(event, t.add_category_text(), add_category_kb())


async def open_manage_categories(event: CallbackQuery | Message) -> Message:
    return await _text(event, t.manage_categories_text(), manage_categories_kb())


async def open_manage_list(
    event: CallbackQuery | Message, category_key: str, page: int = 0
) -> Message:
    category = get_category(category_key)
    if category is None:
        return await open_manage_categories(event)
    total = await DB.count_files(category_key)
    total_pages = max(1, ceil(total / PAGE_SIZE))
    page = max(0, min(page, total_pages - 1))
    files = await DB.files_page(category_key, limit=PAGE_SIZE, offset=page * PAGE_SIZE)
    return await _text(
        event,
        t.manage_list_text(category, files, page, total_pages),
        manage_list_kb(category_key, files, page, total_pages),
    )


async def open_manage_item(
    event: CallbackQuery | Message, file_id: int, page: int = 0
) -> Message | None:
    file = await DB.get_file(file_id)
    if file is None:
        return None
    return await _text(
        event,
        t.manage_item_text(file),
        manage_item_kb_for(file, page),
    )


async def open_delete_confirm(
    event: CallbackQuery | Message, file: dict[str, Any], page: int = 0
) -> Message:
    return await _text(
        event,
        t.delete_confirm_text(file),
        delete_confirm_kb(int(file["id"]), page),
    )


async def open_edit_title(
    event: CallbackQuery | Message, file: dict[str, Any], page: int = 0
) -> Message:
    return await _text(
        event,
        t.edit_title_text(file),
        edit_cancel_kb(int(file["id"]), page),
    )


async def open_edit_preview(
    event: CallbackQuery | Message, file: dict[str, Any], page: int = 0
) -> Message:
    return await _text(
        event,
        t.edit_preview_text(file),
        edit_preview_kb(
            int(file["id"]), page, has_preview=bool(file.get("preview_file_id"))
        ),
    )


async def open_edit_description(
    event: CallbackQuery | Message, file: dict[str, Any], page: int = 0
) -> Message:
    return await _text(
        event,
        t.edit_description_text(file),
        edit_cancel_kb(int(file["id"]), page),
    )
