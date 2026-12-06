from __future__ import annotations

import hashlib
import hmac
import io
import json
import mimetypes
import time
import uuid
import zipfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, quote

from aiogram import Bot
from aiogram.client.session.aiohttp import AiohttpSession
from fastapi import (
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Request,
    Response,
    UploadFile,
)
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from config import BASE_DIR, CONFIG, is_admin
from content import CATEGORIES, CATEGORY_ORDER, COVERS, get_category
from database import DB
from storage import as_local, ensure_dirs, is_local, local_path, remove_local

WEB_DIR = BASE_DIR / "web"
BOT: Bot | None = None
SESSION_COOKIE = "honortech_admin"
SESSION_TTL = 7 * 24 * 60 * 60
LOGIN_WINDOW = 60
LOGIN_MAX_FAILURES = 8
_login_failures: dict[str, list[float]] = {}
MAX_FILE = 50 * 1024 * 1024
MAX_PREVIEW = 10 * 1024 * 1024
MAX_FONT = 20 * 1024 * 1024
FONT_SUFFIXES = (".ttf", ".otf", ".woff", ".woff2", ".ttc")
FONT_MEDIA = {
    "ttf": "font/ttf",
    "otf": "font/otf",
    "woff": "font/woff",
    "woff2": "font/woff2",
    "ttc": "font/collection",
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    global BOT
    ensure_dirs()
    await DB.init()
    session = (
        AiohttpSession(proxy=CONFIG.proxy_url) if CONFIG.proxy_url else None
    )
    BOT = Bot(token=CONFIG.bot_token, session=session) if CONFIG.bot_token else None
    try:
        yield
    finally:
        if BOT is not None:
            await BOT.session.close()


app = FastAPI(title="HonorTech", lifespan=lifespan)


# ------------------------------------------------------------------ auth ----


def _session_secret() -> bytes:
    raw = f"{CONFIG.bot_token}:honortech-web-session".encode()
    return hashlib.sha256(raw).digest()


def _make_session(admin_id: int = 0) -> str:
    expires = int(time.time()) + SESSION_TTL
    payload = f"pw:{admin_id}:{expires}"
    signature = hmac.new(
        _session_secret(), payload.encode(), hashlib.sha256
    ).hexdigest()
    return f"{payload}:{signature}"


def _read_session(value: str | None) -> int | None:
    if not value:
        return None
    try:
        payload, signature = value.rsplit(":", 1)
        expected = hmac.new(
            _session_secret(), payload.encode(), hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(signature, expected):
            return None
        kind, raw_id, raw_expires = payload.split(":")
        if kind != "pw" or int(raw_expires) < time.time():
            return None
        return int(raw_id)
    except (ValueError, TypeError):
        return None


def _verify_init_data(init_data: str | None) -> dict[str, Any] | None:
    if not init_data or not CONFIG.bot_token:
        return None
    try:
        pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    except ValueError:
        return None
    received = pairs.pop("hash", None)
    if not received:
        return None
    check_string = "\n".join(f"{key}={value}" for key, value in sorted(pairs.items()))
    secret = hmac.new(
        b"WebAppData", CONFIG.bot_token.encode(), hashlib.sha256
    ).digest()
    calculated = hmac.new(
        secret, check_string.encode(), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(received, calculated):
        return None
    try:
        auth_date = int(pairs.get("auth_date", "0"))
    except ValueError:
        return None
    if auth_date and time.time() - auth_date > 2 * 24 * 60 * 60:
        return None
    try:
        user = json.loads(pairs.get("user", "{}"))
    except json.JSONDecodeError:
        return None
    return user if isinstance(user, dict) and user.get("id") else None


def get_user(request: Request) -> dict[str, Any] | None:
    telegram_user = _verify_init_data(request.headers.get("X-Telegram-Init-Data"))
    if telegram_user is not None:
        user_id = int(telegram_user["id"])
        return {
            "id": user_id,
            "first_name": telegram_user.get("first_name") or "Admin",
            "username": telegram_user.get("username"),
            "is_admin": is_admin(user_id),
            "via": "telegram",
        }

    admin_id = _read_session(request.cookies.get(SESSION_COOKIE))
    if admin_id is not None and CONFIG.web_admin_password:
        return {
            "id": admin_id,
            "first_name": "Веб-админ",
            "username": None,
            "is_admin": True,
            "via": "password",
        }
    return None


def admin_required(request: Request) -> dict[str, Any]:
    user = get_user(request)
    if user is None or not user["is_admin"]:
        raise HTTPException(status_code=403, detail="Доступ только для админов")
    return user


class LoginPayload(BaseModel):
    password: str


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _login_blocked(ip: str) -> bool:
    now = time.time()
    attempts = [stamp for stamp in _login_failures.get(ip, []) if now - stamp < LOGIN_WINDOW]
    _login_failures[ip] = attempts
    if not attempts and len(_login_failures) > 500:
        _login_failures.clear()
    return len(attempts) >= LOGIN_MAX_FAILURES


def _login_failed(ip: str) -> None:
    _login_failures.setdefault(ip, []).append(time.time())


# ------------------------------------------------------------- serializers ----


def serialize_file(row: dict[str, Any]) -> dict[str, Any]:
    category = CATEGORIES.get(str(row.get("category")))
    file_id = int(row["id"])
    bot_username = CONFIG.bot_username
    return {
        "id": file_id,
        "category": row.get("category"),
        "category_title": category.title if category else "Материалы",
        "title": row.get("title") or "",
        "description": row.get("description") or "",
        "file_name": row.get("file_name") or row.get("file_type") or "файл",
        "file_size": int(row.get("file_size") or 0),
        "file_type": row.get("file_type") or "document",
        "downloads": int(row.get("downloads") or 0),
        "created_at": row.get("created_at"),
        "preview_url": f"/api/files/{file_id}/preview",
        "download_url": f"/api/files/{file_id}/download",
        "font_url": f"/api/files/{file_id}/font",
        "telegram_url": (
            f"https://t.me/{bot_username}?start=file_{file_id}"
            if bot_username
            else None
        ),
        "has_preview": bool(row.get("preview_file_id")),
        "is_local": is_local(row.get("file_id")),
    }


def _guess_type(filename: str | None, content_type: str | None) -> str:
    content_type = (content_type or "").lower()
    suffix = Path(filename or "").suffix.lower()
    if content_type == "image/gif" or suffix == ".gif":
        return "animation"
    if content_type.startswith("video/") or suffix in {
        ".mp4",
        ".mov",
        ".mkv",
        ".webm",
    }:
        return "video"
    if content_type.startswith("audio/") or suffix in {
        ".mp3",
        ".m4a",
        ".ogg",
        ".wav",
        ".flac",
    }:
        return "audio"
    if content_type.startswith("image/") or suffix in {
        ".jpg",
        ".jpeg",
        ".png",
        ".webp",
    }:
        return "photo"
    return "document"


def _safe_suffix(filename: str | None) -> str:
    suffix = Path(filename or "").suffix.lower()
    if not suffix or len(suffix) > 10 or not suffix[1:].isalnum():
        return ""
    return suffix


def _save_upload(
    upload: UploadFile,
    folder: str,
    *,
    max_size: int,
    image_only: bool = False,
) -> tuple[Path, bytes]:
    if image_only:
        content_type = (upload.content_type or "").lower()
        suffix = _safe_suffix(upload.filename)
        if not content_type.startswith("image/") and suffix not in {
            ".jpg",
            ".jpeg",
            ".png",
            ".webp",
            ".gif",
        }:
            raise HTTPException(400, "Превью должно быть изображением")
    data = upload.file.read(max_size + 1)
    if not data:
        raise HTTPException(400, "Пустой файл")
    if len(data) > max_size:
        raise HTTPException(413, "Файл слишком большой")
    target_dir = BASE_DIR / "data" / folder
    target_dir.mkdir(parents=True, exist_ok=True)
    path = target_dir / f"{uuid.uuid4().hex}{_safe_suffix(upload.filename)}"
    path.write_bytes(data)
    return path, data


async def _telegram_bytes(file_id: str) -> tuple[bytes, str | None]:
    if BOT is None:
        raise HTTPException(503, "Бот не настроен")
    try:
        telegram_file = await BOT.get_file(file_id)
        if not telegram_file.file_path:
            raise ValueError("empty file path")
        buffer = await BOT.download_file(telegram_file.file_path)
        return buffer.getvalue(), telegram_file.file_path
    except Exception as exc:
        raise HTTPException(404, "Файл недоступен в Telegram") from exc


def _media_type(row: dict[str, Any], fallback: str) -> str:
    guessed, _ = mimetypes.guess_type(str(row.get("file_name") or ""))
    return guessed or fallback


def _font_suffix(name: str) -> str | None:
    lower = name.lower()
    for suffix in FONT_SUFFIXES:
        if lower.endswith(suffix):
            return suffix[1:]
    return None


def _extract_font(data: bytes, name: str) -> tuple[bytes, str] | None:
    """Return the first usable font, unpacking .hwt/.zip theme archives."""
    suffix = _font_suffix(name)
    if suffix is not None:
        return data, suffix
    if data[:2] != b"PK":
        return None
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            candidates = [
                item
                for item in archive.infolist()
                if not item.is_dir()
                and _font_suffix(item.filename) is not None
                and 0 < item.file_size <= MAX_FONT
            ]
            candidates.sort(key=lambda item: item.file_size, reverse=True)
            for item in candidates:
                font_suffix = _font_suffix(item.filename)
                if font_suffix is None:
                    continue
                return archive.read(item), font_suffix
    except (zipfile.BadZipFile, NotImplementedError, OSError):
        return None
    return None


# ------------------------------------------------------------------ app ----


@app.get("/health")
async def health() -> dict[str, bool]:
    return {"ok": True}


@app.get("/api/config")
async def api_config() -> dict[str, Any]:
    categories = []
    for key in CATEGORY_ORDER:
        category = CATEGORIES[key]
        categories.append(
            {
                "key": key,
                "title": category.title,
                "emoji": category.emoji,
                "tagline": category.tagline,
                "description": category.description,
                "image_url": (
                    f"/assets/web/{Path(category.image).stem}.jpg"
                ),
                "count": await DB.count_files(key),
            }
        )
    return {
        "name": CONFIG.bot_name,
        "bot_username": CONFIG.bot_username,
        "support_username": CONFIG.support_username,
        "hero_image_url": "/assets/web/main_menu.jpg",
        "categories": categories,
    }


@app.get("/api/me")
async def api_me(request: Request) -> dict[str, Any]:
    user = get_user(request)
    return {
        "authenticated": user is not None,
        "is_admin": bool(user and user["is_admin"]),
        "user": user,
    }


@app.post("/api/admin/login")
async def admin_login(payload: LoginPayload, request: Request, response: Response):
    if not CONFIG.web_admin_password:
        raise HTTPException(503, "Вход в веб-админку не настроен")
    ip = _client_ip(request)
    if _login_blocked(ip):
        raise HTTPException(429, "Слишком много попыток. Попробуй через минуту.")
    if not hmac.compare_digest(payload.password, CONFIG.web_admin_password):
        _login_failed(ip)
        raise HTTPException(401, "Неверный пароль")
    _login_failures.pop(ip, None)
    response.set_cookie(
        SESSION_COOKIE,
        _make_session(0),
        max_age=SESSION_TTL,
        httponly=True,
        samesite="lax",
        secure=request.url.scheme == "https",
    )
    return {"ok": True}


@app.post("/api/admin/logout")
async def admin_logout(response: Response):
    response.delete_cookie(SESSION_COOKIE)
    return {"ok": True}


@app.get("/api/files")
async def api_files(
    category: str | None = None,
    limit: int = 200,
    offset: int = 0,
) -> dict[str, Any]:
    limit = max(1, min(limit, 500))
    offset = max(0, offset)
    if category and get_category(category) is None:
        raise HTTPException(404, "Раздел не найден")
    files = await DB.all_files(category=category, limit=limit, offset=offset)
    total = await DB.count_files(category)
    return {"items": [serialize_file(row) for row in files], "total": total}


@app.get("/api/files/{file_id}")
async def api_file(file_id: int) -> dict[str, Any]:
    row = await DB.get_file(file_id)
    if row is None:
        raise HTTPException(404, "Материал не найден")
    return serialize_file(row)


@app.get("/api/files/{file_id}/font")
async def api_font(file_id: int):
    row = await DB.get_file(file_id)
    if row is None:
        raise HTTPException(404, "Материал не найден")

    source = str(row.get("file_id") or "")
    name = str(row.get("file_name") or "")
    if is_local(source):
        path = local_path(source)
        if path is None or not path.exists():
            raise HTTPException(404, "Файл не найден")
        data = path.read_bytes()
        name = name or path.name
    else:
        data, telegram_path = await _telegram_bytes(source)
        name = name or telegram_path or ""

    extracted = _extract_font(data, name)
    if extracted is None:
        raise HTTPException(415, "В этом файле нет шрифта для браузера")
    content, suffix = extracted
    return Response(
        content=content,
        media_type=FONT_MEDIA.get(suffix, "application/octet-stream"),
        headers={
            "Cache-Control": "public, max-age=86400",
            "Content-Disposition": "inline",
        },
    )


@app.get("/api/files/{file_id}/preview")
async def api_preview(file_id: int):
    row = await DB.get_file(file_id)
    if row is None:
        raise HTTPException(404, "Материал не найден")
    preview = row.get("preview_file_id")
    if is_local(preview):
        path = local_path(preview)
        if path is not None and path.exists():
            media = mimetypes.guess_type(path.name)[0] or "image/jpeg"
            return FileResponse(
                path,
                media_type=media,
                headers={"Cache-Control": "public, max-age=3600"},
            )
    elif preview:
        try:
            content, telegram_path = await _telegram_bytes(str(preview))
            media = mimetypes.guess_type(telegram_path or "")[0] or "image/jpeg"
            return Response(
                content=content,
                media_type=media,
                headers={"Cache-Control": "public, max-age=3600"},
            )
        except HTTPException:
            pass

    category = str(row.get("category") or "main")
    web_cover = CONFIG.assets_dir / "web" / f"{category}.jpg"
    if web_cover.exists():
        return FileResponse(
            web_cover,
            media_type="image/jpeg",
            headers={"Cache-Control": "public, max-age=3600"},
        )
    cover = COVERS.get(category) or COVERS.get("main")
    if cover is None or not cover.exists():
        raise HTTPException(404, "Превью не найдено")
    return FileResponse(
        cover,
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=3600"},
    )


@app.get("/api/files/{file_id}/download")
async def api_download(file_id: int, request: Request):
    row = await DB.get_file(file_id)
    if row is None:
        raise HTTPException(404, "Материал не найден")

    filename = str(row.get("file_name") or f"honortech-{file_id}")
    source = row.get("file_id")
    user = get_user(request)
    user_id = int(user["id"]) if user else 0

    if is_local(source):
        path = local_path(source)
        if path is None or not path.exists():
            raise HTTPException(404, "Файл не найден")
        media = _media_type(row, "application/octet-stream")
        await DB.increment_download(file_id, user_id)
        return FileResponse(path, filename=filename, media_type=media)

    content, _ = await _telegram_bytes(str(source))
    await DB.increment_download(file_id, user_id)
    media = _media_type(row, "application/octet-stream")
    encoded = quote(filename)
    return Response(
        content=content,
        media_type=media,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{encoded}",
        },
    )


@app.get("/api/admin/stats")
async def api_stats(user: dict[str, Any] = Depends(admin_required)):
    return await DB.stats()


# ---------------------------------------------------------------- admin -----


@app.post("/api/admin/files")
async def admin_create_file(
    category: str = Form(...),
    title: str = Form(...),
    description: str = Form(""),
    file: UploadFile = File(...),
    preview: UploadFile | None = File(None),
    user: dict[str, Any] = Depends(admin_required),
) -> dict[str, Any]:
    if get_category(category) is None:
        raise HTTPException(404, "Раздел не найден")
    title = title.strip()
    description = description.strip()
    if not title or len(title) > 80:
        raise HTTPException(400, "Название должно быть от 1 до 80 символов")
    if len(description) > 500:
        raise HTTPException(400, "Описание не должно быть длиннее 500 символов")

    file_path, file_data = _save_upload(file, "uploads", max_size=MAX_FILE)
    preview_value: str | None = None
    if preview is not None and preview.filename:
        preview_path, _ = _save_upload(
            preview, "previews", max_size=MAX_PREVIEW, image_only=True
        )
        preview_value = as_local(preview_path)

    file_id = await DB.add_file(
        category=category,
        title=title,
        description=description,
        preview_file_id=preview_value,
        file_id=as_local(file_path),
        file_name=file.filename or file_path.name,
        file_size=len(file_data),
        file_type=_guess_type(file.filename, file.content_type),
        created_by=int(user["id"]),
    )
    row = await DB.get_file(file_id)
    return serialize_file(row or {})


@app.patch("/api/admin/files/{file_id}")
async def admin_edit_file(
    file_id: int,
    title: str | None = Form(None),
    description: str | None = Form(None),
    preview: UploadFile | None = File(None),
    user: dict[str, Any] = Depends(admin_required),
) -> dict[str, Any]:
    row = await DB.get_file(file_id)
    if row is None:
        raise HTTPException(404, "Материал не найден")

    new_title = title.strip() if title is not None else None
    new_description = description.strip() if description is not None else None
    if new_title is not None and (not new_title or len(new_title) > 80):
        raise HTTPException(400, "Название должно быть от 1 до 80 символов")
    if new_description is not None and len(new_description) > 500:
        raise HTTPException(400, "Описание не должно быть длиннее 500 символов")

    update_preview = False
    preview_value: str | None = None
    if preview is not None and preview.filename:
        preview_path, _ = _save_upload(
            preview, "previews", max_size=MAX_PREVIEW, image_only=True
        )
        preview_value = as_local(preview_path)
        update_preview = True

    updated = await DB.update_file(
        file_id,
        title=new_title,
        description=new_description,
        preview_file_id=preview_value,
        update_preview=update_preview,
    )
    if not updated:
        raise HTTPException(400, "Нечего обновлять")
    if update_preview:
        old_preview = row.get("preview_file_id")
        if old_preview != preview_value:
            remove_local(old_preview)
    updated_row = await DB.get_file(file_id)
    return serialize_file(updated_row or {})


@app.delete("/api/admin/files/{file_id}")
async def admin_delete_file(
    file_id: int, user: dict[str, Any] = Depends(admin_required)
) -> dict[str, Any]:
    row = await DB.get_file(file_id)
    if row is None:
        raise HTTPException(404, "Материал не найден")
    removed = await DB.delete_file(file_id)
    if not removed:
        raise HTTPException(404, "Материал не найден")
    remove_local(row.get("file_id"))
    remove_local(row.get("preview_file_id"))
    return {"ok": True}


# ----------------------------------------------------------------- static ---


WEB_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/assets", StaticFiles(directory=CONFIG.assets_dir), name="assets")
app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")


@app.get("/app.css")
async def app_css():
    return FileResponse(WEB_DIR / "app.css", media_type="text/css")


@app.get("/app.js")
async def app_js():
    return FileResponse(WEB_DIR / "app.js", media_type="application/javascript")


@app.get("/firebase-config.js")
async def firebase_config_js():
    return FileResponse(
        WEB_DIR / "firebase-config.js", media_type="application/javascript"
    )


@app.get("/")
@app.get("/app")
@app.get("/admin")
async def index():
    return FileResponse(WEB_DIR / "index.html")
