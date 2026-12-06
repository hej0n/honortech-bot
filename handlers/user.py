from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    WebAppInfo,
)

from catalog import CATALOG
from config import CONFIG, is_admin
from database import DB
from keyboards import (
    main_menu_kb,
    support_failed_kb,
    support_sent_kb,
    support_write_kb,
)
from screens import (
    open_catalog,
    open_faq,
    open_item,
    open_main_menu,
    open_quick_answers,
    open_section,
    open_support,
)
from texts import (
    download_caption,
    support_failed_text,
    support_forward_text,
    support_sent_text,
    support_write_text,
)
from ui import edit_by_id, send_payload, show_text

logger = logging.getLogger(__name__)

router = Router(name="user")


class SupportChat(StatesGroup):
    message = State()


async def _touch_user(message: Message) -> None:
    if message.from_user is None:
        return
    try:
        await DB.add_user(message.from_user)
        await CATALOG.upsert_user(message.from_user)
    except Exception:
        pass


@router.message(CommandStart(deep_link=True))
async def cmd_start_deep(
    message: Message, command: CommandObject, state: FSMContext
) -> None:
    await state.clear()
    await _touch_user(message)
    payload = (command.args or "").strip()
    if payload.startswith("file_"):
        try:
            file_id = int(payload[5:])
        except ValueError:
            file_id = 0
        file = await DB.get_file(file_id) if file_id else None
        if file is not None:
            try:
                await send_payload(
                    message.bot,
                    message.chat.id,
                    str(file.get("file_type") or "document"),
                    str(file["file_id"]),
                    download_caption(file),
                    file.get("file_name"),
                )
                await DB.increment_download(
                    file_id, message.from_user.id if message.from_user else 0
                )
                await CATALOG.increment_download(file_id)
            except Exception:
                await message.answer(
                    "Не удалось отправить файл. Попробуй ещё раз или напиши в поддержку."
                )
    await open_main_menu(message)


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await _touch_user(message)
    await open_main_menu(message)


@router.message(Command("app"))
async def cmd_app(message: Message, state: FSMContext) -> None:
    await state.clear()
    await _touch_user(message)
    if not CONFIG.webapp_url:
        await message.answer(
            "Мини-приложение ещё не настроено.\n"
            "Укажи WEBAPP_URL в .env и перезапусти бота."
        )
        return
    await message.answer(
        "📱 <b>HonorTech в приложении</b>\n\n"
        "Удобный каталог с разделами, превью и скачиванием в один тап.",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="Открыть приложение",
                        web_app=WebAppInfo(url=CONFIG.webapp_url),
                    )
                ]
            ]
        ),
    )


@router.message(Command("menu"))
async def cmd_menu(message: Message, state: FSMContext) -> None:
    await state.clear()
    await _touch_user(message)
    await open_main_menu(message)


@router.message(Command("support"))
async def cmd_support(message: Message, state: FSMContext) -> None:
    await state.clear()
    await open_support(message)


@router.callback_query(F.data == "menu")
async def cb_menu(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.answer()
    await open_main_menu(callback)


@router.callback_query(F.data == "noop")
async def cb_noop(callback: CallbackQuery) -> None:
    await callback.answer()


@router.callback_query(F.data.startswith("sec:"))
async def cb_section(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.answer()
    key = (callback.data or "").split(":", 2)[1]
    await open_section(callback, key)


@router.callback_query(F.data.regexp(r"^catalog:[a-z]+:\d+$"))
async def cb_catalog(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    _, key, page = (callback.data or "").split(":")
    await callback.answer()
    await open_catalog(callback, key, int(page))


@router.callback_query(F.data.regexp(r"^item:\d+:\d+$"))
async def cb_item(callback: CallbackQuery) -> None:
    _, file_id, page = (callback.data or "").split(":")
    await callback.answer()
    await open_item(callback, int(file_id), int(page))


@router.callback_query(F.data.regexp(r"^dl:\d+$"))
async def cb_download(callback: CallbackQuery) -> None:
    file_id = int((callback.data or "").split(":", 1)[1])
    file = await DB.get_file(file_id)
    if file is None:
        await callback.answer("Материал не найден", show_alert=True)
        return

    await callback.answer("Отправляю файл…")
    user_id = callback.from_user.id if callback.from_user else 0
    try:
        await send_payload(
            callback.bot,
            callback.message.chat.id if callback.message else user_id,
            str(file.get("file_type") or "document"),
            str(file["file_id"]),
            download_caption(file),
            file.get("file_name"),
        )
    except Exception:
        if callback.message:
            await callback.message.answer(
                "Не удалось отправить файл. Попробуй ещё раз чуть позже "
                "или напиши в поддержку."
            )
        return

    try:
        await DB.increment_download(file_id, user_id)
        await CATALOG.increment_download(file_id)
    except Exception:
        pass


@router.callback_query(F.data == "support")
async def cb_support(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.answer()
    await open_support(callback)


@router.callback_query(F.data == "support:quick")
async def cb_support_quick(callback: CallbackQuery) -> None:
    await callback.answer()
    await open_quick_answers(callback)


@router.callback_query(F.data == "support:faq")
async def cb_support_faq(callback: CallbackQuery) -> None:
    await callback.answer()
    await open_faq(callback)


@router.callback_query(F.data == "support:write")
async def cb_support_write(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    if CONFIG.support_url:
        await open_support(callback)
        return

    chat_id = callback.message.chat.id if callback.message else callback.from_user.id
    sent = await show_text(
        callback.bot,
        chat_id,
        support_write_text(),
        support_write_kb(),
        screen_message=callback.message,
    )
    await state.set_state(SupportChat.message)
    await state.update_data(screen_id=sent.message_id)


async def _finish_support(
    bot,
    chat_id: int,
    screen_id: int | None,
    state: FSMContext,
    text: str,
    markup,
) -> None:
    await state.clear()
    if screen_id and await edit_by_id(bot, chat_id, int(screen_id), text, markup):
        return
    await bot.send_message(
        chat_id=chat_id,
        text=text,
        reply_markup=markup,
        parse_mode=ParseMode.HTML,
        disable_web_page_preview=True,
    )


@router.message(SupportChat.message, ~F.text.startswith("/"))
async def support_message(message: Message, state: FSMContext) -> None:
    user = message.from_user
    if user is None:
        return

    data = await state.get_data()
    screen_id = data.get("screen_id")
    chat_id = message.chat.id
    try:
        await message.bot.send_message(
            chat_id=CONFIG.support_id,
            text=support_forward_text(user),
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )
        await message.bot.copy_message(
            chat_id=CONFIG.support_id,
            from_chat_id=chat_id,
            message_id=message.message_id,
        )
    except Exception as exc:
        logger.warning("Support relay failed for user %s: %s", user.id, exc)
        await _finish_support(
            message.bot,
            chat_id,
            screen_id,
            state,
            support_failed_text(CONFIG.support_id),
            support_failed_kb(),
        )
        return

    await _finish_support(
        message.bot,
        chat_id,
        screen_id,
        state,
        support_sent_text(),
        support_sent_kb(),
    )


@router.message(F.chat.type == "private", F.text)
async def fallback_text(message: Message, state: FSMContext) -> None:
    if await state.get_state() is not None:
        return
    await message.answer(
        "Я работаю через кнопки — выбери нужный раздел в меню.",
        reply_markup=main_menu_kb(
            is_admin(message.from_user.id if message.from_user else None)
        ),
    )


@router.message(F.chat.type == "private")
async def fallback_other(message: Message, state: FSMContext) -> None:
    if await state.get_state() is not None:
        return
    await message.answer(
        "Похоже, это не то, что я умею. Открой меню и выбери раздел.",
        reply_markup=main_menu_kb(
            is_admin(message.from_user.id if message.from_user else None)
        ),
    )
