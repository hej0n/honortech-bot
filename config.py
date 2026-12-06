from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _env_ids(name: str, default: str) -> frozenset[int]:
    raw = os.getenv(name, default)
    result: set[int] = set()
    for chunk in raw.replace(";", ",").split(","):
        chunk = chunk.strip()
        if chunk.isdigit():
            result.add(int(chunk))
    return frozenset(result)


def _username(name: str) -> str | None:
    value = os.getenv(name, "").strip().lstrip("@")
    return value or None


SUPPORT_USERNAME = _username("SUPPORT_USERNAME")
SUPPORT_URL = os.getenv("SUPPORT_URL", "").strip() or (
    f"https://t.me/{SUPPORT_USERNAME}" if SUPPORT_USERNAME else None
)


@dataclass(frozen=True, slots=True)
class Config:
    bot_token: str
    admin_ids: frozenset[int]
    support_id: int
    support_username: str | None
    support_url: str | None
    bot_username: str | None
    webapp_url: str | None
    web_admin_password: str | None
    proxy_url: str | None
    db_path: Path
    log_path: Path
    assets_dir: Path
    firebase_api_key: str | None
    firebase_project_id: str | None
    firebase_admin_email: str | None
    firebase_admin_password: str | None
    cloudinary_cloud_name: str | None
    cloudinary_upload_preset: str | None
    bot_name: str = "HonorTech"


CONFIG = Config(
    bot_token=os.getenv("BOT_TOKEN", "").strip(),
    admin_ids=_env_ids("ADMIN_IDS", "8678715885,7147214493"),
    support_id=int(os.getenv("SUPPORT_ID", "7147214493")),
    support_username=SUPPORT_USERNAME,
    support_url=SUPPORT_URL,
    bot_username=_username("BOT_USERNAME"),
    webapp_url=os.getenv("WEBAPP_URL", "").strip() or None,
    web_admin_password=os.getenv("WEB_ADMIN_PASSWORD", "").strip() or None,
    proxy_url=os.getenv("PROXY_URL", "").strip() or None,
    db_path=BASE_DIR / os.getenv("DB_PATH", "data/honortech.db"),
    log_path=BASE_DIR / os.getenv("LOG_PATH", "data/honortech.log"),
    assets_dir=BASE_DIR / "assets",
    firebase_api_key=os.getenv("FIREBASE_API_KEY", "").strip() or None,
    firebase_project_id=os.getenv("FIREBASE_PROJECT_ID", "").strip() or None,
    firebase_admin_email=os.getenv("FIREBASE_ADMIN_EMAIL", "").strip() or None,
    firebase_admin_password=os.getenv("FIREBASE_ADMIN_PASSWORD", "").strip() or None,
    cloudinary_cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME", "").strip() or None,
    cloudinary_upload_preset=os.getenv("CLOUDINARY_UPLOAD_PRESET", "").strip() or None,
)


def is_admin(user_id: int | None) -> bool:
    return user_id is not None and user_id in CONFIG.admin_ids
