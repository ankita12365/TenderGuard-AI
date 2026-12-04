from fastapi import APIRouter
from app.core.database import check_db_connection

router = APIRouter()


@router.get("")
async def health_check():
    """Basic liveness probe."""
    return {"status": "ok", "service": "TenderGuard AI"}


@router.get("/db")
async def db_health_check():
    """Checks whether the database connection is alive."""
    db_ok = await check_db_connection()
    return {
        "status": "ok" if db_ok else "degraded",
        "database": "connected" if db_ok else "unreachable",
    }
