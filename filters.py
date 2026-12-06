from __future__ import annotations

from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from config import is_admin


class AdminOnlyMiddleware(BaseMiddleware):
    """Passes through only administrators of HonorTech."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if is_admin(getattr(user, "id", None)):
            return await handler(event, data)

        if isinstance(event, CallbackQuery):
            await event.answer("Недостаточно прав", show_alert=True)
        elif isinstance(event, Message):
            try:
                await event.answer("Недостаточно прав")
            except Exception:
                pass
        return None
