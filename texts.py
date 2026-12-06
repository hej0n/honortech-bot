from __future__ import annotations

import html
from datetime import datetime
from typing import Any

from content import CATEGORIES, CATEGORY_ORDER, Category


def h(value: Any) -> str:
    return html.escape(str(value or ""), quote=False)


def shorten(text: str, limit: int = 240) -> str:
    text = " ".join(str(text).split())
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def progress(step: int, total: int = 5) -> str:
    step = max(0, min(step, total))
    return "◆" * step + "◇" * (total - step)


def human_size(size: int | None) -> str:
    if not size:
        return "—"
    value = float(size)
    for unit in ("Б", "КБ", "МБ", "ГБ"):
        if value < 1024 or unit == "ГБ":
            if unit == "Б":
                return f"{int(value)} {unit}"
            return f"{value:.1f} {unit}"
        value /= 1024
    return "—"


def format_date(raw: str | None) -> str:
    if not raw:
        return "—"
    try:
        return datetime.fromisoformat(raw).strftime("%d.%m.%Y")
    except ValueError:
        return "—"


def category_title(key: str) -> str:
    category = CATEGORIES.get(key)
    return category.title if category else "Материалы"


def main_menu_text() -> str:
    return (
        "✨ <b>HONORTECH</b>\n"
        "<i>Темы • Виджеты • Дизайн для твоего телефона</i>\n\n"
        "▸ Выбери раздел ниже — и найди свой стиль.\n\n"
        "💎 Авторские материалы\n"
        "🛡️ Ручная проверка\n"
        "🔄 Регулярные обновления"
    )


def section_text(category: Category, count: int) -> str:
    return (
        f"{category.emoji} <b>{h(category.title)}</b>\n"
        f"<i>{h(category.tagline)}</i>\n\n"
        f"<blockquote>{h(category.description)}</blockquote>\n\n"
        f"📁 <b>В коллекции:</b> {count} {materials_word(count)}\n"
        "▸ Нажми «Выбрать», чтобы открыть каталог."
    )


def catalog_text(
    category: Category, files: list[dict[str, Any]], page: int, total_pages: int
) -> str:
    lines = [
        f"{category.emoji} <b>{h(category.title)}</b>",
        "<i>Коллекция HonorTech</i>",
        "",
    ]
    if not files:
        lines.append(
            "<blockquote>В этом разделе пока нет материалов.\n"
            "Скоро здесь появятся новые работы — заглядывай.</blockquote>"
        )
        return "\n".join(lines)

    for index, file in enumerate(files, start=1):
        lines.append(f"<b>{index:02d}</b>  {h(file['title'])}")
    lines.extend(["", f"<i>Страница {page + 1} из {total_pages}</i>"])
    return "\n".join(lines)


def item_text(file: dict[str, Any]) -> str:
    category = CATEGORIES.get(str(file["category"]))
    description = str(file.get("description") or "").strip()
    if not description:
        description = "Авторский материал из коллекции HonorTech."
    return (
        f"📄 <b>{h(file['title'])}</b>\n"
        f"<i>{h(category.title if category else 'HonorTech')} • HonorTech</i>\n\n"
        f"{h(description)}\n\n"
        "<blockquote>"
        f"📦 <b>Формат:</b> {h(file.get('file_name') or file.get('file_type') or 'файл')}\n"
        f"💾 <b>Размер:</b> {human_size(file.get('file_size'))}\n"
        f"⬇️ <b>Скачиваний:</b> {int(file.get('downloads') or 0)}\n"
        f"📅 <b>Добавлено:</b> {format_date(file.get('created_at'))}"
        "</blockquote>"
    )


def support_text(
    support_id: int,
    support_url: str | None = None,
    support_username: str | None = None,
) -> str:
    if support_url:
        label = f"@{h(support_username)}" if support_username else "Поддержка HonorTech"
        contact = f'👤 <b>Контакт:</b> <a href="{h(support_url)}">{label}</a>'
    else:
        contact = f"👤 <b>Контакт:</b> <code>{support_id}</code>"
    return (
        "💬 <b>Поддержка HonorTech</b>\n"
        "<i>Нужна помощь? Напишите нам</i>\n\n"
        "<blockquote>Если у тебя возник вопрос по установке, работе файлов "
        "или сотрудничеству — напиши нам. Мы обязательно поможем.</blockquote>\n\n"
        "⏰ <b>Время ответа:</b> обычно до 24 часов\n"
        f"{contact}"
    )


def support_write_text() -> str:
    return (
        "✉️ <b>Сообщение в поддержку</b>\n"
        "<i>Опиши вопрос — мы поможем</i>\n\n"
        "<blockquote>Можно отправить текст, фото или файл. "
        "Сообщение уйдёт напрямую в поддержку HonorTech.</blockquote>\n\n"
        "▸ Чем больше деталей, тем быстрее ответ.\n"
        "▸ Чтобы выйти, нажми «Отмена»."
    )


def support_sent_text() -> str:
    return (
        "✅ <b>Сообщение отправлено</b>\n\n"
        "<blockquote>Поддержка получила твой вопрос и ответит, "
        "как только сможет. Обычно это занимает до 24 часов.</blockquote>\n\n"
        "▸ Если нужно добавить детали — нажми «Написать ещё»."
    )


def support_failed_text(support_id: int) -> str:
    return (
        "⚠️ <b>Не удалось отправить</b>\n\n"
        "<blockquote>Поддержка временно недоступна. "
        "Попробуй ещё раз чуть позже.</blockquote>\n\n"
        f"🆔 <b>ID поддержки:</b> <code>{support_id}</code>\n"
        "▸ Если вопрос срочный — напиши администратору HonorTech."
    )


def support_forward_text(user: Any) -> str:
    name = h(" ".join(filter(None, [user.first_name, user.last_name]))) or "Пользователь"
    username = f"@{h(user.username)}" if user.username else "без username"
    return (
        "💬 <b>Новое сообщение в поддержку</b>\n\n"
        f'👤 <a href="tg://user?id={int(user.id)}">{name}</a>\n'
        f"🔗 {username}\n"
        f"🆔 <code>{int(user.id)}</code>\n"
        f"🕘 {datetime.now().strftime('%d.%m.%Y %H:%M')}"
    )


def quick_answers_text() -> str:
    return (
        "⚡ <b>Быстрые ответы</b>\n"
        "<i>Коротко о главном</i>\n\n"
        "<b>01</b>  <b>Как скачать файл?</b>\n"
        "Открой нужный раздел, выбери материал и нажми «Скачать» — "
        "бот пришлёт файл прямо в чат.\n\n"
        "<b>02</b>  <b>Как установить виджет или тему?</b>\n"
        "Скачай архив, распакуй его и следуй инструкции внутри. "
        "Способ установки зависит от оболочки телефона.\n\n"
        "<b>03</b>  <b>Файл не открывается?</b>\n"
        "Проверь, что архив скачан полностью, и открой его через "
        "файловый менеджер. Если не помогло — напиши в поддержку.\n\n"
        "<b>04</b>  <b>Подходит ли моему телефону?</b>\n"
        "В описании материала указан формат. Если сомневаешься — "
        "уточни у поддержки перед установкой."
    )


def faq_text() -> str:
    return (
        "❓ <b>Частые вопросы</b>\n"
        "<i>Всё, что важно знать</i>\n\n"
        "<b>01</b>  <b>Куда сохраняются файлы?</b>\n"
        "В папку загрузок Telegram. Оттуда архив можно открыть или "
        "переместить в удобное место.\n\n"
        "<b>02</b>  <b>Почему файл приходит документом?</b>\n"
        "Так сохраняется оригинальный формат и содержимое архива "
        "без сжатия.\n\n"
        "<b>03</b>  <b>Можно ли вернуться к материалу позже?</b>\n"
        "Да, открой раздел заново — все материалы остаются в каталоге.\n\n"
        "<b>04</b>  <b>Куда писать, если нужна помощь?</b>\n"
        "В поддержку по кнопке ниже. Пришли описание проблемы и, "
        "если можно, скриншот.\n\n"
        "<b>05</b>  <b>Хочу предложить свою работу.</b>\n"
        "Напиши в поддержку — обсудим сотрудничество."
    )


def admin_panel_text(stats: dict[str, Any]) -> str:
    lines = [
        "👑 <b>Админ-панель</b>",
        "<i>Управление контентом HonorTech</i>",
        "",
        "📊 <b>Статистика</b>",
        "<blockquote>"
        f"👥 Пользователи — <b>{stats['users']}</b>\n"
        f"📁 Материалы — <b>{stats['files']}</b>\n"
        f"⬇️ Скачивания — <b>{stats['downloads']}</b>"
        "</blockquote>",
        "",
        "🗂️ <b>По разделам</b>",
        "<blockquote>",
    ]
    for key in CATEGORY_ORDER:
        category = CATEGORIES[key]
        lines.append(
            f"{category.emoji} {category.title} — "
            f"<b>{stats['by_category'].get(key, 0)}</b>"
        )
    lines.append("</blockquote>")
    return "\n".join(lines)


def add_category_text() -> str:
    return (
        "➕ <b>Новый материал</b>\n"
        "<i>Шаг 1 из 5</i>\n"
        f"<code>{progress(1)}</code>\n\n"
        "Выбери раздел, в который нужно добавить файл."
    )


def add_preview_text() -> str:
    return (
        "🖼️ <b>Фото предпросмотра</b>\n"
        "<i>Шаг 2 из 5</i>\n"
        f"<code>{progress(2)}</code>\n\n"
        "<blockquote>Отправь изображение для карточки материала. "
        "Оно появится в каталоге и на странице файла.</blockquote>\n\n"
        "Если обложка не нужна — пропусти этот шаг."
    )


def add_file_text() -> str:
    return (
        "📦 <b>Файл материала</b>\n"
        "<i>Шаг 3 из 5</i>\n"
        f"<code>{progress(3)}</code>\n\n"
        "Отправь сам файл сообщением-документом.\n\n"
        "💡 Нажми на скрепку → «Файл», чтобы Telegram не сжал "
        "и не изменил его."
    )


def add_title_text() -> str:
    return (
        "✏️ <b>Название</b>\n"
        "<i>Шаг 4 из 5</i>\n"
        f"<code>{progress(4)}</code>\n\n"
        "Напиши название материала.\n\n"
        "▸ Например: <i>Monochrome — минималистичные виджеты</i>\n"
        "▸ Максимум 80 символов."
    )


def add_description_text() -> str:
    return (
        "📝 <b>Описание</b>\n"
        "<i>Шаг 5 из 5</i>\n"
        f"<code>{progress(5)}</code>\n\n"
        "Добавь короткое описание: особенности, настроение, "
        "советы по установке.\n\n"
        "▸ Максимум 500 символов.\n"
        "▸ Можно пропустить."
    )


def add_confirm_text(data: dict[str, Any], category: Category) -> str:
    description = shorten(str(data.get("description") or ""), 240)
    if not description:
        description = "Без описания"
    preview = "добавлено" if data.get("preview_file_id") else "нет"
    return (
        "✅ <b>Проверь карточку</b>\n"
        "<i>Всё готово к публикации</i>\n\n"
        "<blockquote>"
        f"🗂️ <b>Раздел:</b> {h(category.title)}\n"
        f"✏️ <b>Название:</b> {h(data.get('title'))}\n"
        f"📝 <b>Описание:</b> {h(description)}\n"
        f"📦 <b>Файл:</b> {h(shorten(str(data.get('file_name') or data.get('file_type') or 'файл'), 60))}\n"
        f"🖼️ <b>Превью:</b> {preview}"
        "</blockquote>"
    )


def manage_categories_text() -> str:
    return (
        "🗂️ <b>Управление файлами</b>\n"
        "<i>Выбери раздел</i>\n\n"
        "<blockquote>Здесь можно открыть карточку, изменить название "
        "или описание и удалить материал.</blockquote>"
    )


def manage_list_text(
    category: Category, files: list[dict], page: int, total_pages: int
) -> str:
    lines = [
        f"{category.emoji} <b>{h(category.title)}</b>",
        "<i>Управление материалами</i>",
        "",
    ]
    if not files:
        lines.append("<blockquote>В этом разделе пока нет файлов.</blockquote>")
    else:
        for index, file in enumerate(files, start=1):
            lines.append(f"<b>{index:02d}</b>  {h(file['title'])}")
        lines.extend(["", f"<i>Страница {page + 1} из {total_pages}</i>"])
    return "\n".join(lines)


def manage_item_text(file: dict[str, Any]) -> str:
    category = CATEGORIES.get(str(file["category"]))
    description = shorten(str(file.get("description") or ""), 300) or "Без описания"
    preview = "своё фото" if file.get("preview_file_id") else "обложка раздела"
    return (
        f"📄 <b>{h(file['title'])}</b>\n"
        f"<i>{h(category.title if category else '—')} • ID {int(file['id'])}</i>\n\n"
        f"{h(description)}\n\n"
        "<blockquote>"
        f"📦 <b>Файл:</b> {h(file.get('file_name') or file.get('file_type') or '—')}\n"
        f"💾 <b>Размер:</b> {human_size(file.get('file_size'))}\n"
        f"🖼️ <b>Превью:</b> {preview}\n"
        f"⬇️ <b>Скачиваний:</b> {int(file.get('downloads') or 0)}\n"
        f"📅 <b>Добавлено:</b> {format_date(file.get('created_at'))}\n"
        f"👤 <b>Автор:</b> <code>{int(file.get('created_by') or 0)}</code>"
        "</blockquote>"
    )


def delete_confirm_text(file: dict[str, Any]) -> str:
    return (
        "🗑️ <b>Удалить материал?</b>\n\n"
        f"<blockquote>«{h(file['title'])}» будет удалён из каталога.</blockquote>\n\n"
        "<i>Это действие нельзя отменить.</i>"
    )


def edit_title_text(file: dict[str, Any]) -> str:
    return (
        "✏️ <b>Новое название</b>\n\n"
        f"<blockquote>Текущее: <i>{h(file['title'])}</i></blockquote>\n\n"
        "Отправь новое название одним сообщением. Максимум 80 символов."
    )


def edit_description_text(file: dict[str, Any]) -> str:
    current = shorten(str(file.get("description") or ""), 200) or "Без описания"
    return (
        "📝 <b>Новое описание</b>\n\n"
        f"<blockquote>Текущее: <i>{h(current)}</i></blockquote>\n\n"
        "Отправь новое описание одним сообщением. Максимум 500 символов."
    )


def edit_preview_text(file: dict[str, Any]) -> str:
    current = "своё фото" if file.get("preview_file_id") else "обложка раздела"
    return (
        "🖼️ <b>Новое фото предпросмотра</b>\n\n"
        f"<blockquote>Сейчас: <i>{current}</i></blockquote>\n\n"
        "Отправь изображение одним сообщением — оно станет обложкой "
        "карточки материала.\n\n"
        "▸ Лучше всего подходит горизонтальное фото.\n"
        "▸ «Убрать фото» вернёт обложку раздела."
    )


def download_caption(file: dict[str, Any]) -> str:
    category = CATEGORIES.get(str(file["category"]))
    description = shorten(str(file.get("description") or ""), 400)
    lines = [
        f"📄 <b>{h(file['title'])}</b>",
        f"<i>{h(category.title if category else 'HonorTech')} • HonorTech</i>",
    ]
    if description:
        lines.extend(["", h(description)])
    lines.extend(["", "✨ Спасибо, что выбираешь HonorTech."])
    return "\n".join(lines)


def materials_word(count: int) -> str:
    if count % 10 == 1 and count % 100 != 11:
        return "материал"
    if count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14):
        return "материала"
    return "материалов"
