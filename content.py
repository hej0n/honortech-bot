from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from config import CONFIG


@dataclass(frozen=True, slots=True)
class Category:
    key: str
    title: str
    emoji: str
    tagline: str
    image: str
    description: str


CATEGORIES: dict[str, Category] = {
    "widgets": Category(
        key="widgets",
        title="Виджеты",
        emoji="🧩",
        tagline="Стильные и полезные виджеты для твоего телефона",
        image="widgets.png",
        description=(
            "Авторские виджеты, которые превращают рабочий стол "
            "в продуманное пространство. Выбирай настроение, "
            "цвет и сценарий — остальное уже готово."
        ),
    ),
    "themes": Category(
        key="themes",
        title="Темы",
        emoji="🎨",
        tagline="Стильные темы для твоего телефона",
        image="themes.png",
        description=(
            "Готовые визуальные истории для твоего экрана. "
            "От строгого минимализма до атмосферных фактур — "
            "найди тему, в которой тебе будет комфортно."
        ),
    ),
    "fonts": Category(
        key="fonts",
        title="Шрифты",
        emoji="🔤",
        tagline="Стильные шрифты для твоего телефона",
        image="fonts.png",
        description=(
            "Аккуратная типографика меняет впечатление от экрана "
            "сильнее, чем кажется. Подбери шрифт под свой ритм "
            "и характер."
        ),
    ),
    "apps": Category(
        key="apps",
        title="Приложения",
        emoji="📦",
        tagline="Стильные иконки и пакеты приложений для твоего телефона",
        image="apps.png",
        description=(
            "Единый стиль для иконок и приложений. Собери "
            "рабочий стол, который выглядит цельно — вплоть "
            "до последней детали."
        ),
    ),
}

CATEGORY_ORDER: tuple[str, ...] = ("widgets", "themes", "fonts", "apps")


def get_category(key: str) -> Category | None:
    return CATEGORIES.get(key)


COVERS: dict[str, Path] = {
    "main": CONFIG.assets_dir / "main_menu.png",
    "support": CONFIG.assets_dir / "support.png",
    **{key: CONFIG.assets_dir / category.image for key, category in CATEGORIES.items()},
}
