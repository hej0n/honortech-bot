from __future__ import annotations

from aiogram.types import (
    DisabledButton,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    WebAppInfo,
)

from config import CONFIG
from content import CATEGORY_ORDER, CATEGORIES, get_category

STYLE_PRIMARY = "primary"
STYLE_SUCCESS = "success"
STYLE_DANGER = "danger"


def shorten(text: str, limit: int = 46) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def button(
    text: str,
    *,
    callback_data: str | None = None,
    url: str | None = None,
    style: str | None = None,
    emoji: str | None = None,
    disabled: bool = False,
    web_app: str | None = None,
) -> InlineKeyboardButton:
    label = f"{emoji} {text}" if emoji else text
    kwargs: dict = {"text": label}
    if style:
        kwargs["style"] = style
    if web_app:
        kwargs["web_app"] = WebAppInfo(url=web_app)
    elif url:
        kwargs["url"] = url
    else:
        kwargs["callback_data"] = callback_data or "noop"
    if disabled:
        kwargs["disabled"] = DisabledButton()
    return InlineKeyboardButton(**kwargs)


def menu_row() -> list[InlineKeyboardButton]:
    return [button("В главное меню", callback_data="menu", emoji="🏠")]


def main_menu_kb(is_admin: bool) -> InlineKeyboardMarkup:
    rows = [
        [
            button("Виджеты", callback_data="sec:widgets", emoji="🧩"),
            button("Темы", callback_data="sec:themes", emoji="🎨"),
        ],
        [
            button("Шрифты", callback_data="sec:fonts", emoji="🔤"),
            button("Приложения", callback_data="sec:apps", emoji="📦"),
        ],
        [
            button(
                "Поддержка",
                callback_data="support",
                style=STYLE_PRIMARY,
                emoji="💬",
            )
        ],
    ]
    if CONFIG.webapp_url:
        rows.append(
            [
                button(
                    "Открыть приложение",
                    web_app=CONFIG.webapp_url,
                    style=STYLE_PRIMARY,
                    emoji="📱",
                )
            ]
        )
    if is_admin:
        rows.append(
            [
                button(
                    "Админ-панель",
                    callback_data="admin",
                    style=STYLE_SUCCESS,
                    emoji="👑",
                )
            ]
        )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def section_kb(category_key: str, is_admin: bool = False) -> InlineKeyboardMarkup:
    rows = [
        [
            button(
                "Выбрать",
                callback_data=f"catalog:{category_key}:0",
                style=STYLE_SUCCESS,
                emoji="📥",
            )
        ],
    ]
    if is_admin:
        rows.append(
            [
                button(
                    "Добавить файл",
                    callback_data=f"add:cat:{category_key}",
                    style=STYLE_SUCCESS,
                    emoji="➕",
                )
            ]
        )
    rows.append(
        [
            button("В главное меню", callback_data="menu", emoji="🏠"),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def catalog_kb(
    category_key: str,
    files: list[dict],
    page: int,
    total_pages: int,
    is_admin: bool = False,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [
            button("В главное меню", callback_data="menu", emoji="🏠"),
            button("К разделу", callback_data=f"sec:{category_key}", emoji="🔙"),
        ]
    ]
    category = get_category(category_key)
    icon = category.emoji if category else "📄"
    for file in files:
        rows.append(
            [
                button(
                    shorten(str(file["title"])),
                    callback_data=f"item:{file['id']}:{page}",
                    emoji=icon,
                )
            ]
        )

    if total_pages > 1:
        nav: list[InlineKeyboardButton] = []
        if page > 0:
            nav.append(
                button("Назад", callback_data=f"catalog:{category_key}:{page - 1}", emoji="⬅️")
            )
        nav.append(
            button(
                f"{page + 1} / {total_pages}",
                disabled=True,
            )
        )
        if page < total_pages - 1:
            nav.append(
                button(
                    "Далее",
                    callback_data=f"catalog:{category_key}:{page + 1}",
                    emoji="➡️",
                )
            )
        rows.append(nav)

    if not files and is_admin:
        rows.append(
            [
                button(
                    "Добавить файл",
                    callback_data=f"add:cat:{category_key}",
                    style=STYLE_SUCCESS,
                    emoji="➕",
                )
            ]
        )

    return InlineKeyboardMarkup(inline_keyboard=rows)


def item_kb(
    file_id: int,
    category_key: str,
    page: int,
    *,
    admin_back: bool = False,
) -> InlineKeyboardMarkup:
    rows = [
        [
            button(
                "Скачать",
                callback_data=f"dl:{file_id}",
                style=STYLE_SUCCESS,
                emoji="⬇️",
            )
        ],
    ]
    if admin_back:
        rows.append(
            [
                button(
                    "В админ-панель",
                    callback_data="admin",
                    style=STYLE_PRIMARY,
                    emoji="👑",
                )
            ]
        )
    else:
        rows.append(
            [
                button(
                    "К каталогу",
                    callback_data=f"catalog:{category_key}:{page}",
                    emoji="🔙",
                )
            ]
        )
    rows.append([button("В главное меню", callback_data="menu", emoji="🏠")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def support_kb(support_url: str | None = None) -> InlineKeyboardMarkup:
    if support_url:
        write = button(
            "Написать в поддержку",
            url=support_url,
            style=STYLE_PRIMARY,
            emoji="✈️",
        )
    else:
        write = button(
            "Написать в поддержку",
            callback_data="support:write",
            style=STYLE_PRIMARY,
            emoji="✉️",
        )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [write],
            [
                button("Быстрые ответы", callback_data="support:quick", emoji="⚡"),
                button("Частые вопросы", callback_data="support:faq", emoji="❓"),
            ],
            menu_row(),
        ]
    )


def support_subpage_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                button("Назад в поддержку", callback_data="support", emoji="🔙"),
                button("В главное меню", callback_data="menu", emoji="🏠"),
            ]
        ]
    )


def support_write_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                button(
                    "Отмена",
                    callback_data="support",
                    emoji="🔙",
                ),
                button("В главное меню", callback_data="menu", emoji="🏠"),
            ]
        ]
    )


def support_sent_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                button(
                    "Написать ещё",
                    callback_data="support:write",
                    style=STYLE_PRIMARY,
                    emoji="✉️",
                )
            ],
            menu_row(),
        ]
    )


def support_failed_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                button(
                    "Повторить",
                    callback_data="support:write",
                    style=STYLE_PRIMARY,
                    emoji="🔄",
                )
            ],
            menu_row(),
        ]
    )


def admin_panel_kb() -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [
            button(
                "Добавить файл",
                callback_data="admin:add",
                style=STYLE_SUCCESS,
                emoji="➕",
            )
        ],
        [
            button(
                "Управление файлами",
                callback_data="admin:manage",
                style=STYLE_PRIMARY,
                emoji="🗂️",
            )
        ],
    ]
    if CONFIG.webapp_url:
        rows.append(
            [
                button(
                    "Админка сайта",
                    web_app=f"{CONFIG.webapp_url.rstrip('/')}?admin=1",
                    style=STYLE_SUCCESS,
                    emoji="🌐",
                )
            ]
        )
    rows.append([button("В главное меню", callback_data="menu", emoji="🏠")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_cancel_kb(*, skip: str | None = None) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if skip:
        rows.append(
            [
                button(
                    "Пропустить",
                    callback_data=skip,
                    emoji="➡️",
                )
            ]
        )
    rows.append(
        [
            button(
                "Отмена",
                callback_data="add:cancel",
                style=STYLE_DANGER,
                emoji="✖️",
            )
        ]
    )
    rows.append(menu_row())
    return InlineKeyboardMarkup(inline_keyboard=rows)


def add_category_kb() -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    pair: list[InlineKeyboardButton] = []
    for key in CATEGORY_ORDER:
        category = CATEGORIES[key]
        pair.append(
            button(
                category.title,
                callback_data=f"add:cat:{key}",
                emoji=category.emoji,
            )
        )
        if len(pair) == 2:
            rows.append(pair)
            pair = []
    if pair:
        rows.append(pair)
    rows.append(
        [
            button(
                "Отмена",
                callback_data="add:cancel",
                style=STYLE_DANGER,
                emoji="✖️",
            )
        ]
    )
    rows.append(menu_row())
    return InlineKeyboardMarkup(inline_keyboard=rows)


def add_confirm_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                button(
                    "Опубликовать",
                    callback_data="add:confirm",
                    style=STYLE_SUCCESS,
                    emoji="✅",
                )
            ],
            [
                button(
                    "Отмена",
                    callback_data="add:cancel",
                    style=STYLE_DANGER,
                    emoji="✖️",
                )
            ],
            menu_row(),
        ]
    )


def manage_categories_kb() -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for key in CATEGORY_ORDER:
        category = CATEGORIES[key]
        rows.append(
            [
                button(
                    category.title,
                    callback_data=f"manage:{key}:0",
                    emoji=category.emoji,
                )
            ]
        )
    rows.append(
        [
            button(
                "Назад в админ-панель",
                callback_data="admin",
                style=STYLE_PRIMARY,
                emoji="🔙",
            ),
            button("В главное меню", callback_data="menu", emoji="🏠"),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def manage_list_kb(
    category_key: str, files: list[dict], page: int, total_pages: int
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [
            button("В главное меню", callback_data="menu", emoji="🏠"),
            button("К разделам", callback_data="admin:manage", emoji="🔙"),
        ]
    ]
    for file in files:
        rows.append(
            [
                button(
                    shorten(str(file["title"])),
                    callback_data=f"mng:{file['id']}:{page}",
                    emoji="📄",
                )
            ]
        )
    if total_pages > 1:
        nav: list[InlineKeyboardButton] = []
        if page > 0:
            nav.append(
                button(
                    "Назад",
                    callback_data=f"manage:{category_key}:{page - 1}",
                    emoji="⬅️",
                )
            )
        nav.append(button(f"{page + 1} / {total_pages}", disabled=True))
        if page < total_pages - 1:
            nav.append(
                button(
                    "Далее",
                    callback_data=f"manage:{category_key}:{page + 1}",
                    emoji="➡️",
                )
            )
        rows.append(nav)
    rows.append(
        [
            button(
                "В админ-панель",
                callback_data="admin",
                style=STYLE_PRIMARY,
                emoji="👑",
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def manage_item_kb_for(file: dict, page: int) -> InlineKeyboardMarkup:
    category = str(file["category"])
    file_id = int(file["id"])
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                button(
                    "Изменить превью",
                    callback_data=f"mng:photo:{file_id}:{page}",
                    style=STYLE_PRIMARY,
                    emoji="🖼️",
                )
            ],
            [
                button(
                    "Изменить название",
                    callback_data=f"mng:title:{file_id}:{page}",
                    style=STYLE_PRIMARY,
                    emoji="✏️",
                )
            ],
            [
                button(
                    "Изменить описание",
                    callback_data=f"mng:desc:{file_id}:{page}",
                    style=STYLE_PRIMARY,
                    emoji="📝",
                )
            ],
            [
                button(
                    "Удалить файл",
                    callback_data=f"mng:del:{file_id}:{page}",
                    style=STYLE_DANGER,
                    emoji="🗑️",
                )
            ],
            [
                button(
                    "К списку",
                    callback_data=f"manage:{category}:{page}",
                    emoji="🔙",
                ),
                button("В главное меню", callback_data="menu", emoji="🏠"),
            ],
        ]
    )


def delete_confirm_kb(file_id: int, page: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                button(
                    "Да, удалить",
                    callback_data=f"mng:del_yes:{file_id}:{page}",
                    style=STYLE_DANGER,
                    emoji="🗑️",
                )
            ],
            [
                button(
                    "Отмена",
                    callback_data=f"mng:{file_id}:{page}",
                    emoji="🔙",
                ),
                button("В главное меню", callback_data="menu", emoji="🏠"),
            ],
        ]
    )


def edit_cancel_kb(file_id: int, page: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                button(
                    "Отмена",
                    callback_data=f"mng:{file_id}:{page}",
                    emoji="🔙",
                ),
                button("В главное меню", callback_data="menu", emoji="🏠"),
            ]
        ]
    )


def edit_preview_kb(
    file_id: int, page: int, *, has_preview: bool
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if has_preview:
        rows.append(
            [
                button(
                    "Убрать фото",
                    callback_data=f"mng:photo_reset:{file_id}:{page}",
                    emoji="🗑️",
                )
            ]
        )
    rows.append(
        [
            button(
                "Отмена",
                callback_data=f"mng:{file_id}:{page}",
                emoji="🔙",
            ),
            button("В главное меню", callback_data="menu", emoji="🏠"),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)
