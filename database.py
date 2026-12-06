from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import aiosqlite

from config import CONFIG
from content import CATEGORY_ORDER


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    async def init(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        async with aiosqlite.connect(self.path) as db:
            await db.execute("PRAGMA journal_mode=WAL")
            await db.execute("PRAGMA foreign_keys=ON")
            await db.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id      INTEGER PRIMARY KEY,
                    username     TEXT,
                    first_name   TEXT,
                    last_name    TEXT,
                    joined_at    TEXT NOT NULL,
                    last_seen    TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS files (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    category        TEXT NOT NULL,
                    title           TEXT NOT NULL,
                    description     TEXT NOT NULL DEFAULT '',
                    preview_file_id TEXT,
                    file_id         TEXT NOT NULL,
                    file_name       TEXT,
                    file_size       INTEGER,
                    file_type       TEXT NOT NULL DEFAULT 'document',
                    created_by      INTEGER NOT NULL,
                    created_at      TEXT NOT NULL,
                    downloads       INTEGER NOT NULL DEFAULT 0
                );

                CREATE INDEX IF NOT EXISTS idx_files_category
                    ON files(category, id DESC);

                CREATE TABLE IF NOT EXISTS downloads (
                    id         INTEGER PRIMARY KEY AUTOINCREMENT,
                    file_id    INTEGER NOT NULL,
                    user_id    INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (file_id) REFERENCES files(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_downloads_file
                    ON downloads(file_id);
                """
            )
            await db.commit()

    async def add_user(self, user: Any) -> None:
        now = utc_now()
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                """
                INSERT INTO users (user_id, username, first_name, last_name, joined_at, last_seen)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    username = excluded.username,
                    first_name = excluded.first_name,
                    last_name = excluded.last_name,
                    last_seen = excluded.last_seen
                """,
                (
                    user.id,
                    getattr(user, "username", None),
                    getattr(user, "first_name", None),
                    getattr(user, "last_name", None),
                    now,
                    now,
                ),
            )
            await db.commit()

    async def count_users(self) -> int:
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute("SELECT COUNT(*) FROM users")
            row = await cursor.fetchone()
            return int(row[0] if row else 0)

    async def add_file(
        self,
        *,
        category: str,
        title: str,
        description: str,
        preview_file_id: str | None,
        file_id: str,
        file_name: str | None,
        file_size: int | None,
        file_type: str,
        created_by: int,
    ) -> int:
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                """
                INSERT INTO files (
                    category, title, description, preview_file_id,
                    file_id, file_name, file_size, file_type,
                    created_by, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    category,
                    title,
                    description,
                    preview_file_id,
                    file_id,
                    file_name,
                    file_size,
                    file_type,
                    created_by,
                    utc_now(),
                ),
            )
            await db.commit()
            return int(cursor.lastrowid)

    async def count_files(self, category: str | None = None) -> int:
        async with aiosqlite.connect(self.path) as db:
            if category:
                cursor = await db.execute(
                    "SELECT COUNT(*) FROM files WHERE category = ?", (category,)
                )
            else:
                cursor = await db.execute("SELECT COUNT(*) FROM files")
            row = await cursor.fetchone()
            return int(row[0] if row else 0)

    async def files_page(
        self, category: str, limit: int = 5, offset: int = 0
    ) -> list[dict[str, Any]]:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                """
                SELECT * FROM files
                WHERE category = ?
                ORDER BY id DESC
                LIMIT ? OFFSET ?
                """,
                (category, limit, offset),
            )
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]

    async def all_files(
        self,
        category: str | None = None,
        limit: int = 200,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            if category:
                cursor = await db.execute(
                    """
                    SELECT * FROM files
                    WHERE category = ?
                    ORDER BY id DESC
                    LIMIT ? OFFSET ?
                    """,
                    (category, limit, offset),
                )
            else:
                cursor = await db.execute(
                    """
                    SELECT * FROM files
                    ORDER BY id DESC
                    LIMIT ? OFFSET ?
                    """,
                    (limit, offset),
                )
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]

    async def get_file(self, file_id: int) -> dict[str, Any] | None:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("SELECT * FROM files WHERE id = ?", (file_id,))
            row = await cursor.fetchone()
            return dict(row) if row else None

    async def delete_file(self, file_id: int) -> bool:
        async with aiosqlite.connect(self.path) as db:
            await db.execute("DELETE FROM downloads WHERE file_id = ?", (file_id,))
            cursor = await db.execute("DELETE FROM files WHERE id = ?", (file_id,))
            await db.commit()
            return cursor.rowcount > 0

    async def update_file(
        self,
        file_id: int,
        *,
        title: str | None = None,
        description: str | None = None,
        preview_file_id: str | None = None,
        update_preview: bool = False,
    ) -> bool:
        fields: list[str] = []
        values: list[Any] = []
        if title is not None:
            fields.append("title = ?")
            values.append(title)
        if description is not None:
            fields.append("description = ?")
            values.append(description)
        if update_preview:
            fields.append("preview_file_id = ?")
            values.append(preview_file_id)
        if not fields:
            return False
        values.append(file_id)
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                f"UPDATE files SET {', '.join(fields)} WHERE id = ?", values
            )
            await db.commit()
            return cursor.rowcount > 0

    async def increment_download(self, file_id: int, user_id: int) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "UPDATE files SET downloads = downloads + 1 WHERE id = ?", (file_id,)
            )
            await db.execute(
                "INSERT INTO downloads (file_id, user_id, created_at) VALUES (?, ?, ?)",
                (file_id, user_id, utc_now()),
            )
            await db.commit()

    async def stats(self) -> dict[str, Any]:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            users = await (await db.execute("SELECT COUNT(*) AS n FROM users")).fetchone()
            files = await (await db.execute("SELECT COUNT(*) AS n FROM files")).fetchone()
            downloads = await (
                await db.execute("SELECT COALESCE(SUM(downloads), 0) AS n FROM files")
            ).fetchone()
            rows = await (
                await db.execute(
                    "SELECT category, COUNT(*) AS n FROM files GROUP BY category"
                )
            ).fetchall()
            by_category = {key: 0 for key in CATEGORY_ORDER}
            for row in rows:
                by_category[row["category"]] = int(row["n"])
            return {
                "users": int(users["n"] if users else 0),
                "files": int(files["n"] if files else 0),
                "downloads": int(downloads["n"] if downloads else 0),
                "by_category": by_category,
            }


DB = Database(CONFIG.db_path)
