from __future__ import annotations

from aiogram import Router

from handlers import admin, user


def setup_routers() -> Router:
    root = Router(name="root")
    root.include_router(admin.router)
    root.include_router(user.router)
    return root
