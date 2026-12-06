from __future__ import annotations

from pathlib import Path

from config import BASE_DIR

LOCAL_PREFIX = "local:"


def is_local(value: str | None) -> bool:
    return bool(value and str(value).startswith(LOCAL_PREFIX))


def relative_path(value: str) -> Path:
    return Path(str(value)[len(LOCAL_PREFIX) :])


def local_path(value: str | None) -> Path | None:
    """Resolve a local: reference against the project directory."""
    if not is_local(value):
        return None
    base = BASE_DIR.resolve()
    path = (base / relative_path(str(value))).resolve()
    if path != base and base not in path.parents:
        return None
    return path


def as_local(path: Path) -> str:
    return LOCAL_PREFIX + path.resolve().relative_to(BASE_DIR.resolve()).as_posix()


def remove_local(value: str | None) -> None:
    """Delete a local: file if it exists. Telegram file_id values are ignored."""
    path = local_path(value)
    if path is not None and path.exists() and path.is_file():
        try:
            path.unlink()
        except OSError:
            pass


def ensure_dirs() -> None:
    for name in ("uploads", "previews"):
        (BASE_DIR / "data" / name).mkdir(parents=True, exist_ok=True)
