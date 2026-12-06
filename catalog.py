from __future__ import annotations

import asyncio
import base64
import json
import logging
import time
from typing import Any

import aiohttp
import aiosqlite

from config import CONFIG
from database import DB, utc_now
from storage import is_local, local_path

log = logging.getLogger(__name__)


def _value(value: Any) -> dict[str, Any]:
    if value is None:
        return {"nullValue": None}
    if isinstance(value, bool):
        return {"booleanValue": value}
    if isinstance(value, int):
        return {"integerValue": str(value)}
    if isinstance(value, float):
        return {"doubleValue": value}
    return {"stringValue": str(value)}


def _fields(data: dict[str, Any]) -> dict[str, Any]:
    return {
        key: _value(value)
        for key, value in data.items()
        if value is not None
    }


def _decode(document: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in (document.get("fields") or {}).items():
        if "integerValue" in value:
            result[key] = int(value["integerValue"])
        elif "doubleValue" in value:
            result[key] = float(value["doubleValue"])
        elif "booleanValue" in value:
            result[key] = bool(value["booleanValue"])
        elif "stringValue" in value:
            result[key] = value["stringValue"]
        elif "nullValue" in value:
            result[key] = None
    return result


class CatalogSync:
    """Пишет каталог бота в тот же Firestore, который читает сайт."""

    def __init__(self) -> None:
        self.project = CONFIG.firebase_project_id
        self.api_key = CONFIG.firebase_api_key
        self.email = CONFIG.firebase_admin_email
        self.password = CONFIG.firebase_admin_password
        self.cloud = CONFIG.cloudinary_cloud_name
        self.preset = CONFIG.cloudinary_upload_preset
        self._token_value: str | None = None
        self._refresh: str | None = None
        self._expires_at = 0.0
        self._lock = asyncio.Lock()

    @property
    def enabled(self) -> bool:
        return bool(self.project and self.api_key and self.email and self.password)

    @property
    def uploads_enabled(self) -> bool:
        return bool(self.cloud and self.preset)

    # ------------------------------------------------------------- auth ----

    async def _sign_in(self) -> None:
        url = (
            "https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword"
            f"?key={self.api_key}"
        )
        payload = {
            "email": self.email,
            "password": self.password,
            "returnSecureToken": True,
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=payload) as response:
                data = await response.json(content_type=None)
                if response.status != 200:
                    error = (data or {}).get("error", {}).get("message", "sign-in")
                    raise RuntimeError(f"Firebase sign-in: {error}")
        self._token_value = data["idToken"]
        self._refresh = data["refreshToken"]
        self._expires_at = time.time() + int(data.get("expiresIn", 3600))

    async def _refresh_token(self) -> None:
        url = f"https://securetoken.googleapis.com/v1/token?key={self.api_key}"
        payload = {"grant_type": "refresh_token", "refresh_token": self._refresh}
        async with aiohttp.ClientSession() as session:
            async with session.post(url, data=payload) as response:
                data = await response.json(content_type=None)
                if response.status != 200:
                    raise RuntimeError("Firebase token refresh failed")
        self._token_value = data["id_token"]
        self._refresh = data["refresh_token"]
        self._expires_at = time.time() + int(data.get("expires_in", 3600))

    async def _token(self) -> str:
        async with self._lock:
            if self._token_value and time.time() < self._expires_at - 60:
                return self._token_value
            if self._refresh:
                try:
                    await self._refresh_token()
                    return self._token_value
                except Exception:
                    self._refresh = None
            await self._sign_in()
            return self._token_value

    # -------------------------------------------------------- firestore ----

    async def _request(
        self,
        method: str,
        path: str,
        body: dict[str, Any] | None = None,
        params: list[tuple[str, str]] | None = None,
    ) -> dict[str, Any]:
        token = await self._token()
        url = (
            "https://firestore.googleapis.com/v1/projects/"
            f"{self.project}/databases/default/documents/{path}"
        )
        headers = {"Authorization": f"Bearer {token}"}
        async with aiohttp.ClientSession() as session:
            async with session.request(
                method, url, json=body, params=params, headers=headers
            ) as response:
                text = await response.text()
                if response.status >= 400:
                    raise RuntimeError(f"{method} {path}: {response.status} {text[:200]}")
                return json.loads(text) if text else {}

    async def _patch(
        self, path: str, data: dict[str, Any], mask: list[str] | None = None
    ) -> None:
        params = [( "updateMask.fieldPaths", key) for key in mask] if mask else None
        await self._request(
            "PATCH", path, {"fields": _fields(data)}, params
        )

    # --------------------------------------------------------- cloudinary ---

    async def _upload(self, data: bytes | None, filename: str) -> dict[str, Any] | None:
        if not data or not self.uploads_enabled:
            return None
        form = aiohttp.FormData()
        form.add_field(
            "file", data, filename=filename or "file", content_type="application/octet-stream"
        )
        form.add_field("upload_preset", self.preset)
        url = f"https://api.cloudinary.com/v1_1/{self.cloud}/auto/upload"
        async with aiohttp.ClientSession() as session:
            async with session.post(url, data=form) as response:
                payload = await response.json(content_type=None)
                if response.status >= 400:
                    error = (payload or {}).get("error", {}).get("message", "upload")
                    raise RuntimeError(f"Cloudinary: {error}")
        return payload

    async def _bytes(self, bot, value: str | None) -> bytes | None:
        if not value:
            return None
        if is_local(value):
            path = local_path(value)
            if path is not None and path.exists():
                return path.read_bytes()
            return None
        if bot is None:
            return None
        try:
            buffer = await bot.download(value)
            return buffer.read()
        except Exception as exc:
            log.warning("Не удалось скачать файл из Telegram: %s", exc)
            return None

    # ------------------------------------------------------------- backup ---

    async def backup_database(self) -> None:
        """Хранит SQLite в Firestore, чтобы пережить перезапуск Space."""
        if not self.enabled:
            return
        try:
            path = CONFIG.db_path
            if not path.exists():
                return
            async with aiosqlite.connect(path) as connection:
                await connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                await connection.commit()
            raw = path.read_bytes()
            if len(raw) > 800_000:
                log.warning(
                    "SQLite %s байт — слишком большая для бэкапа в Firestore",
                    len(raw),
                )
                return
            await self._patch(
                "ht_backup/db",
                {
                    "data": base64.b64encode(raw).decode("ascii"),
                    "size": len(raw),
                    "updated_at": utc_now(),
                },
            )
        except Exception:
            log.exception("Не удалось сохранить резервную копию базы")

    async def restore_database(self) -> bool:
        """Восстанавливает SQLite из Firestore на новом/пустом диске."""
        if not self.enabled:
            return False
        path = CONFIG.db_path
        if path.exists() and path.stat().st_size > 8192:
            return False
        try:
            document = await self._request("GET", "ht_backup/db")
        except Exception:
            return False
        encoded = _decode(document).get("data")
        if not encoded:
            return False
        try:
            data = base64.b64decode(encoded)
        except Exception:
            return False
        path.parent.mkdir(parents=True, exist_ok=True)
        for suffix in ("-wal", "-shm"):
            extra = path.with_name(path.name + suffix)
            if extra.exists():
                extra.unlink()
        path.write_bytes(data)
        return True

    # ------------------------------------------------------------ public ---

    async def publish(self, file_id: int, bot) -> None:
        try:
            await self._publish(file_id, bot)
        except Exception:
            log.exception("Не удалось опубликовать материал %s на сайте", file_id)

    async def _publish(self, file_id: int, bot) -> None:
        if not self.enabled:
            return
        row = await DB.get_file(file_id)
        if row is None:
            return

        downloads = int(row.get("downloads") or 0)
        try:
            existing = await self._request("GET", f"ht_files/{file_id}")
            downloads = max(downloads, int(_decode(existing).get("downloads") or 0))
        except Exception:
            pass

        uploaded = await self._upload(
            await self._bytes(bot, row.get("file_id")),
            row.get("file_name") or f"file-{file_id}",
        )
        preview = await self._upload(
            await self._bytes(bot, row.get("preview_file_id")),
            f"preview-{file_id}.jpg",
        )

        data: dict[str, Any] = {
            "category": row.get("category"),
            "title": row.get("title") or "",
            "description": row.get("description") or "",
            "file_name": row.get("file_name") or "",
            "file_size": int(row.get("file_size") or 0),
            "file_type": row.get("file_type") or "document",
            "downloads": downloads,
            "created_at": row.get("created_at") or utc_now(),
            "created_by": str(row.get("created_by") or ""),
            "legacy_id": int(file_id),
            "telegram_file_id": str(row.get("file_id") or ""),
            "file_url": (uploaded or {}).get("secure_url") or "",
            "file_public_id": (uploaded or {}).get("public_id") or "",
            "preview_url": (preview or {}).get("secure_url") or "",
            "preview_public_id": (preview or {}).get("public_id") or "",
        }
        await self._patch(f"ht_files/{file_id}", data)
        await self.backup_database()

    async def update(
        self,
        file_id: int,
        bot=None,
        *,
        preview_changed: bool = False,
        preview_reset: bool = False,
    ) -> None:
        try:
            await self._update(
                file_id,
                bot,
                preview_changed=preview_changed,
                preview_reset=preview_reset,
            )
        except Exception:
            log.exception("Не удалось обновить материал %s на сайте", file_id)

    async def _update(
        self,
        file_id: int,
        bot,
        *,
        preview_changed: bool,
        preview_reset: bool,
    ) -> None:
        if not self.enabled:
            return
        row = await DB.get_file(file_id)
        if row is None:
            return

        data: dict[str, Any] = {
            "title": row.get("title") or "",
            "description": row.get("description") or "",
        }
        if preview_reset:
            data["preview_url"] = ""
            data["preview_public_id"] = ""
        elif preview_changed and row.get("preview_file_id"):
            preview = await self._upload(
                await self._bytes(bot, row.get("preview_file_id")),
                f"preview-{file_id}.jpg",
            )
            if preview:
                data["preview_url"] = preview.get("secure_url") or ""
                data["preview_public_id"] = preview.get("public_id") or ""
        await self._patch(f"ht_files/{file_id}", data, list(data))
        await self.backup_database()

    async def delete(self, file_id: int) -> None:
        if not self.enabled:
            return
        try:
            await self._request("DELETE", f"ht_files/{file_id}")
            await self.backup_database()
        except Exception:
            log.exception("Не удалось удалить материал %s с сайта", file_id)

    async def increment_download(self, file_id: int) -> None:
        if not self.enabled:
            return
        try:
            document = await self._request("GET", f"ht_files/{file_id}")
            current = int(_decode(document).get("downloads") or 0)
            await self._patch(
                f"ht_files/{file_id}", {"downloads": current + 1}, ["downloads"]
            )
        except Exception:
            log.exception("Не удалось обновить счётчик %s", file_id)

    async def upsert_user(self, user: Any) -> None:
        if not self.enabled:
            return
        try:
            joined_at = utc_now()
            try:
                existing = await self._request("GET", f"ht_users/{user.id}")
                joined_at = _decode(existing).get("joined_at") or joined_at
            except Exception:
                pass
            await self._patch(
                f"ht_users/{user.id}",
                {
                    "user_id": str(user.id),
                    "username": getattr(user, "username", None) or "",
                    "first_name": getattr(user, "first_name", None) or "",
                    "joined_at": joined_at,
                    "last_seen": utc_now(),
                },
            )
        except Exception:
            log.exception("Не удалось сохранить пользователя %s", user.id)


CATALOG = CatalogSync()
