from fastapi import APIRouter

from blockchain import db

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict:
    db_ok = False
    try:
        if db.client is not None:
            await db.client.admin.command("ping")
            db_ok = True
    except Exception:  # noqa: BLE001 — degrade gracefully when DB is unreachable
        db_ok = False

    return {
        "status": "ok" if db_ok else "degraded",
        "database": db_ok,
    }
