from pathlib import Path
from fastapi import APIRouter
from app.core.database import check_db_connection
from app.services.ml_model import ml_model_service
from app.services.nlp import nlp_service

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


@router.get("/models")
async def model_health_check():
    """Checks ML classifier, NLP extractor, and evaluation artifact availability."""
    ml_dir = Path(__file__).resolve().parents[3] / "ml"
    xgb_loaded = bool(ml_model_service.is_loaded)
    nlp_ok = nlp_service is not None
    meta_ok = (ml_dir / "model_metadata.json").exists()
    eval_lab_ok = (ml_dir / "advanced_evaluation_lab.json").exists()

    all_ready = xgb_loaded and nlp_ok
    return {
        "status": "ok" if all_ready else "degraded",
        "xgboost_loaded": xgb_loaded,
        "nlp_service_ready": nlp_ok,
        "metadata_available": meta_ok,
        "evaluation_lab_available": eval_lab_ok,
        "feature_count": len(getattr(ml_model_service, "feature_names", []) or []),
        "model_version": getattr(ml_model_service, "model_version", "unknown"),
    }
