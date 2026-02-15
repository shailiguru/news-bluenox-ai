from __future__ import annotations

from fastapi import APIRouter

from backend.database import get_db
from backend.models import SettingsUpdate

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("")
def get_settings() -> dict:
    with get_db() as db:
        rows = db.execute("SELECT key, value FROM settings").fetchall()
        return {"settings": {r["key"]: r["value"] for r in rows}}


@router.put("")
def update_settings(body: SettingsUpdate) -> dict:
    with get_db() as db:
        for key, value in body.settings.items():
            db.execute(
                """INSERT INTO settings (key, value, updated_at)
                   VALUES (?, ?, datetime('now'))
                   ON CONFLICT(key) DO UPDATE SET value = ?, updated_at = datetime('now')""",
                (key, value, value),
            )
    return {"ok": True}
