from __future__ import annotations

from typing import Any

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from catalog import CATALOG
from content import get_category
from database import DB
from filters import AdminOnlyMiddleware
from keyboards import (
    add_confirm_kb,
    admin_cancel_kb,
    edit_cancel_kb,
    edit_preview_kb,
    manage_item_kb_for,
)
from screens import (
    open_add_categories,
    open_admin_panel,
    open_delete_confirm,
    open_edit_description,
    open_edit_preview,
    open_edit_title,
    open_item,
    open_manage_categories,
    open_manage_item,
    open_manage_list,
)
from storage import remove_local
from ui import edit_by_id, has_photo, safe_delete, send_text
import texts as t

router = Router(name="admin")
router.message.middleware(AdminOnlyMiddleware())
router.callback_query.middleware(AdminOnlyMiddleware())

NON_COMMAND = ~F.text.startswith("/")


class AddFile(StatesGroup):
    preview = State()
    file = State()
    title = State()
    description = State()
    confirm = State()


class EditFile(StatesGroup):
    preview = State()
    title = State()
    description = State()


def _extract_file(message: Message) -> dict[str, Any] | None:
    if message.animation:
        animation = message.animation
        return {
            "file_id": animation.file_id,
            "file_name": animation.file_name,
            "file_size": animation.file_size,
            "file_type": "animation",
        }
    if message.video:
        video = message.video
        return {
            "file_id": video.file_id,
            "file_name": video.file_name,
            "file_size": video.file_size,
            "file_type": "video",
        }
    if message.audio:
        audio = message.audio
        return {
            "file_id": audio.file_id,
            "file_name": audio.file_name,
            "file_size": audio.file_size,
            "file_type": "audio",
        }
    if message.document:
        doc = message.document
        return {
            "file_id": doc.file_id,
            "file_name": doc.file_name,
            "file_size": doc.file_size,
            "file_type": "document",
        }
    if message.photo:
        photo = message.photo[-1]
        return {
            "file_id": photo.file_id,
            "file_name": None,
            "file_size": photo.file_size,
            "file_type": "photo",
        }
    return None


async def _delete_input(message: Message) -> None:
    try:
        await message.delete()
    except Exception:
        pass


def _chat_id(event: CallbackQuery | Message) -> int:
    if isinstance(event, CallbackQuery):
        return event.message.chat.id if event.message else event.from_user.id
    return event.chat.id


async def _prompt(
    bot,
    chat_id: int,
    state: FSMContext,
    text: str,
    markup,
) -> None:
    data = await state.get_data()
    screen_id = data.get("screen_id")
    if screen_id and await edit_by_id(bot, chat_id, int(screen_id), text, markup):
        return
    sent = await send_text(bot, chat_id, text, markup)
    await state.update_data(screen_id=sent.message_id)


async def _edit_screen(
    bot, chat_id: int, screen_id: int | None, text: str, markup
) -> Message:
    if screen_id and await edit_by_id(bot, chat_id, int(screen_id), text, markup):
        return
    return await send_text(bot, chat_id, text, markup)


# ---------------------------------------------------------------- commands ----


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await open_admin_panel(message)


@router.message(Command("admin"))
async def cmd_admin(message: Message, state: FSMContext) -> None:
    await state.clear()
    await open_admin_panel(message)


# ------------------------------------------------------------- navigation -----


@router.callback_query(F.data == "admin")
async def cb_admin(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.answer()
    await open_admin_panel(callback)


@router.callback_query(F.data == "admin:add")
async def cb_admin_add(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.answer()
    await open_add_categories(callback)


@router.callback_query(F.data == "admin:manage")
async def cb_admin_manage(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.answer()
    await open_manage_categories(callback)


# ------------------------------------------------------------- add: steps -----


@router.callback_query(F.data.startswith("add:cat:"))
async def cb_add_category(callback: CallbackQuery, state: FSMContext) -> None:
    key = (callback.data or "").split(":", 2)[2]
    category = get_category(key)
    if category is None:
        await callback.answer("Раздел не найден", show_alert=True)
        return

    screen_id = None
    if callback.message:
        if has_photo(callback.message):
            await safe_delete(callback.message)
        else:
            screen_id = callback.message.message_id

    await state.set_state(AddFile.preview)
    await state.update_data(
        category=key,
        preview_file_id=None,
        description="",
        screen_id=screen_id,
    )
    await callback.answer()
    await _prompt(
        callback.bot,
        _chat_id(callback),
        state,
        t.add_preview_text(),
        admin_cancel_kb(skip="add:skip_photo"),
    )


@router.callback_query(AddFile.preview, F.data == "add:skip_photo")
async def cb_skip_photo(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await state.update_data(preview_file_id=None)
    await state.set_state(AddFile.file)
    await _prompt(
        callback.bot,
        _chat_id(callback),
        state,
        t.add_file_text(),
        admin_cancel_kb(),
    )


@router.message(AddFile.preview, F.photo)
async def step_preview_photo(message: Message, state: FSMContext) -> None:
    await state.update_data(preview_file_id=message.photo[-1].file_id)
    await state.set_state(AddFile.file)
    await _delete_input(message)
    await _prompt(
        message.bot,
        message.chat.id,
        state,
        t.add_file_text(),
        admin_cancel_kb(),
    )


@router.message(AddFile.preview, NON_COMMAND)
async def step_preview_invalid(message: Message, state: FSMContext) -> None:
    await _delete_input(message)
    await _prompt(
        message.bot,
        message.chat.id,
        state,
        "⚠️ Нужно именно фото. Отправь изображение или нажми «Пропустить».\n\n"
        + t.add_preview_text(),
        admin_cancel_kb(skip="add:skip_photo"),
    )


@router.message(AddFile.file, NON_COMMAND)
async def step_file(message: Message, state: FSMContext) -> None:
    info = _extract_file(message)
    if info is None:
        await _delete_input(message)
        await _prompt(
            message.bot,
            message.chat.id,
            state,
            "⚠️ Не вижу файла. Пришли документ, видео, аудио или фото.\n\n"
            + t.add_file_text(),
            admin_cancel_kb(),
        )
        return

    await state.update_data(**info)
    await state.set_state(AddFile.title)
    await _delete_input(message)
    await _prompt(
        message.bot,
        message.chat.id,
        state,
        t.add_title_text(),
        admin_cancel_kb(),
    )


@router.message(AddFile.title, NON_COMMAND)
async def step_title(message: Message, state: FSMContext) -> None:
    title = (message.text or "").strip()
    if not title or len(title) > 80:
        await _delete_input(message)
        await _prompt(
            message.bot,
            message.chat.id,
            state,
            "⚠️ Название должно быть от 1 до 80 символов.\n\n"
            + t.add_title_text(),
            admin_cancel_kb(),
        )
        return

    await state.update_data(title=title)
    await state.set_state(AddFile.description)
    await _delete_input(message)
    await _prompt(
        message.bot,
        message.chat.id,
        state,
        t.add_description_text(),
        admin_cancel_kb(skip="add:skip_desc"),
    )


@router.callback_query(AddFile.description, F.data == "add:skip_desc")
async def cb_skip_description(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await state.update_data(description="")
    await _show_confirm(callback, state)


@router.message(AddFile.description, NON_COMMAND)
async def step_description(message: Message, state: FSMContext) -> None:
    description = (message.text or "").strip()
    if len(description) > 500:
        await _delete_input(message)
        await _prompt(
            message.bot,
            message.chat.id,
            state,
            "⚠️ Описание не должно быть длиннее 500 символов.\n\n"
            + t.add_description_text(),
            admin_cancel_kb(skip="add:skip_desc"),
        )
        return

    await state.update_data(description=description)
    await _delete_input(message)
    await _show_confirm(message, state)


async def _show_confirm(
    event: CallbackQuery | Message, state: FSMContext
) -> None:
    data = await state.get_data()
    category = get_category(str(data.get("category") or ""))
    if category is None:
        await state.clear()
        await open_admin_panel(event)
        return
    await state.set_state(AddFile.confirm)
    await _prompt(
        event.bot,
        _chat_id(event),
        state,
        t.add_confirm_text(data, category),
        add_confirm_kb(),
    )


@router.callback_query(AddFile.confirm, F.data == "add:confirm")
async def cb_publish(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    category = get_category(str(data.get("category") or ""))
    required = ("file_id", "title")
    if category is None or any(not data.get(key) for key in required):
        await state.clear()
        await callback.answer("Данные потерялись, начни заново", show_alert=True)
        await open_admin_panel(callback)
        return

    file_id = await DB.add_file(
        category=category.key,
        title=str(data.get("title")),
        description=str(data.get("description") or ""),
        preview_file_id=data.get("preview_file_id"),
        file_id=str(data.get("file_id")),
        file_name=data.get("file_name"),
        file_size=data.get("file_size"),
        file_type=str(data.get("file_type") or "document"),
        created_by=callback.from_user.id,
    )
    await CATALOG.publish(file_id, callback.bot)
    await state.clear()
    await callback.answer("Материал опубликован")
    await open_item(callback, file_id, 0, admin_back=True)


@router.callback_query(F.data == "add:cancel")
async def cb_add_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.answer("Отменено")
    await open_admin_panel(callback)


# ---------------------------------------------------------- manage: lists -----


@router.callback_query(F.data.regexp(r"^manage:[a-z]+:\d+$"))
async def cb_manage_list(callback: CallbackQuery, state: FSMContext) -> None:
    _, key, page = (callback.data or "").split(":")
    await state.clear()
    await callback.answer()
    await open_manage_list(callback, key, int(page))


@router.callback_query(F.data.regexp(r"^mng:\d+:\d+$"))
async def cb_manage_item(callback: CallbackQuery, state: FSMContext) -> None:
    _, raw_id, raw_page = (callback.data or "").split(":")
    await state.clear()
    await callback.answer()
    await open_manage_item(callback, int(raw_id), int(raw_page))


@router.callback_query(F.data.regexp(r"^mng:del:\d+:\d+$"))
async def cb_delete_prompt(callback: CallbackQuery, state: FSMContext) -> None:
    _, _, raw_id, raw_page = (callback.data or "").split(":")
    file = await DB.get_file(int(raw_id))
    if file is None:
        await callback.answer("Материал не найден", show_alert=True)
        await open_manage_categories(callback)
        return
    await state.clear()
    await callback.answer()
    await open_delete_confirm(callback, file, int(raw_page))


@router.callback_query(F.data.regexp(r"^mng:del_yes:\d+:\d+$"))
async def cb_delete_confirm(callback: CallbackQuery, state: FSMContext) -> None:
    _, _, raw_id, raw_page = (callback.data or "").split(":")
    file = await DB.get_file(int(raw_id))
    if file is None:
        await callback.answer("Материал уже удалён", show_alert=True)
        await open_manage_categories(callback)
        return
    category = str(file["category"])
    await DB.delete_file(int(raw_id))
    await CATALOG.delete(int(raw_id))
    remove_local(file.get("file_id"))
    remove_local(file.get("preview_file_id"))
    await state.clear()
    await callback.answer("Материал удалён")
    await open_manage_list(callback, category, int(raw_page))


# ---------------------------------------------------------- manage: edit ------


@router.callback_query(F.data.regexp(r"^mng:photo:\d+:\d+$"))
async def cb_edit_preview(callback: CallbackQuery, state: FSMContext) -> None:
    _, _, raw_id, raw_page = (callback.data or "").split(":")
    file = await DB.get_file(int(raw_id))
    if file is None:
        await callback.answer("Материал не найден", show_alert=True)
        return
    await state.set_state(EditFile.preview)
    await state.update_data(
        edit_id=int(raw_id),
        edit_page=int(raw_page),
        screen_id=callback.message.message_id if callback.message else None,
    )
    await callback.answer()
    await open_edit_preview(callback, file, int(raw_page))


@router.callback_query(F.data.regexp(r"^mng:photo_reset:\d+:\d+$"))
async def cb_reset_preview(callback: CallbackQuery, state: FSMContext) -> None:
    _, _, raw_id, raw_page = (callback.data or "").split(":")
    file_id = int(raw_id)
    page = int(raw_page)
    file = await DB.get_file(file_id)
    if file is None:
        await callback.answer("Материал не найден", show_alert=True)
        return
    old_preview = file.get("preview_file_id")
    await DB.update_file(file_id, preview_file_id=None, update_preview=True)
    await CATALOG.update(file_id, preview_reset=True)
    remove_local(old_preview)
    await state.clear()
    await callback.answer("Превью убрано")
    await open_manage_item(callback, file_id, page)


@router.callback_query(F.data.regexp(r"^mng:title:\d+:\d+$"))
async def cb_edit_title(callback: CallbackQuery, state: FSMContext) -> None:
    _, _, raw_id, raw_page = (callback.data or "").split(":")
    file = await DB.get_file(int(raw_id))
    if file is None:
        await callback.answer("Материал не найден", show_alert=True)
        return
    await state.set_state(EditFile.title)
    await state.update_data(
        edit_id=int(raw_id),
        edit_page=int(raw_page),
        screen_id=callback.message.message_id if callback.message else None,
    )
    await callback.answer()
    await open_edit_title(callback, file, int(raw_page))


@router.callback_query(F.data.regexp(r"^mng:desc:\d+:\d+$"))
async def cb_edit_description(callback: CallbackQuery, state: FSMContext) -> None:
    _, _, raw_id, raw_page = (callback.data or "").split(":")
    file = await DB.get_file(int(raw_id))
    if file is None:
        await callback.answer("Материал не найден", show_alert=True)
        return
    await state.set_state(EditFile.description)
    await state.update_data(
        edit_id=int(raw_id),
        edit_page=int(raw_page),
        screen_id=callback.message.message_id if callback.message else None,
    )
    await callback.answer()
    await open_edit_description(callback, file, int(raw_page))


@router.message(EditFile.preview, F.photo)
async def save_preview(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    file_id = int(data.get("edit_id") or 0)
    page = int(data.get("edit_page") or 0)
    screen_id = data.get("screen_id")
    file = await DB.get_file(file_id)
    if file is None:
        await state.clear()
        await _delete_input(message)
        await open_admin_panel(message)
        return

    old_preview = file.get("preview_file_id")
    await DB.update_file(
        file_id,
        preview_file_id=message.photo[-1].file_id,
        update_preview=True,
    )
    await CATALOG.update(file_id, message.bot, preview_changed=True)
    remove_local(old_preview)
    updated = await DB.get_file(file_id) or file
    await _delete_input(message)
    await state.clear()
    await _edit_screen(
        message.bot,
        message.chat.id,
        screen_id,
        t.manage_item_text(updated),
        manage_item_kb_for(updated, page),
    )


@router.message(EditFile.preview, NON_COMMAND)
async def invalid_preview(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    file_id = int(data.get("edit_id") or 0)
    page = int(data.get("edit_page") or 0)
    file = await DB.get_file(file_id)
    if file is None:
        await state.clear()
        await _delete_input(message)
        await open_admin_panel(message)
        return

    await _delete_input(message)
    await _prompt(
        message.bot,
        message.chat.id,
        state,
        "⚠️ Нужно именно фото. Отправь изображение как фотографию.\n\n"
        + t.edit_preview_text(file),
        edit_preview_kb(
            file_id, page, has_preview=bool(file.get("preview_file_id"))
        ),
    )


@router.message(EditFile.title, NON_COMMAND)
async def save_title(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    file_id = int(data.get("edit_id") or 0)
    page = int(data.get("edit_page") or 0)
    screen_id = data.get("screen_id")
    file = await DB.get_file(file_id)
    if file is None:
        await state.clear()
        await _delete_input(message)
        await open_admin_panel(message)
        return

    title = (message.text or "").strip()
    if not title or len(title) > 80:
        await _delete_input(message)
        await _prompt(
            message.bot,
            message.chat.id,
            state,
            "⚠️ Название должно быть от 1 до 80 символов.\n\n"
            + t.edit_title_text(file),
            edit_cancel_kb(file_id, page),
        )
        return

    await DB.update_file(file_id, title=title)
    await CATALOG.update(file_id)
    updated = await DB.get_file(file_id) or file
    await _delete_input(message)
    await state.clear()
    await _edit_screen(
        message.bot,
        message.chat.id,
        screen_id,
        t.manage_item_text(updated),
        manage_item_kb_for(updated, page),
    )


@router.message(EditFile.description, NON_COMMAND)
async def save_description(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    file_id = int(data.get("edit_id") or 0)
    page = int(data.get("edit_page") or 0)
    screen_id = data.get("screen_id")
    file = await DB.get_file(file_id)
    if file is None:
        await state.clear()
        await _delete_input(message)
        await open_admin_panel(message)
        return

    description = (message.text or "").strip()
    if len(description) > 500:
        await _delete_input(message)
        await _prompt(
            message.bot,
            message.chat.id,
            state,
            "⚠️ Описание не должно быть длиннее 500 символов.\n\n"
            + t.edit_description_text(file),
            edit_cancel_kb(file_id, page),
        )
        return

    await DB.update_file(file_id, description=description)
    await CATALOG.update(file_id)
    updated = await DB.get_file(file_id) or file
    await _delete_input(message)
    await state.clear()
    await _edit_screen(
        message.bot,
        message.chat.id,
        screen_id,
        t.manage_item_text(updated),
        manage_item_kb_for(updated, page),
    )
