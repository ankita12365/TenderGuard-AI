from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Application
    APP_NAME: str = "TenderGuard AI"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = False

    # Database
    DATABASE_URL: str = "postgresql://tenderguard:tenderguard@db:5432/tenderguard"

    # CORS — comma-separated origins
    ALLOWED_ORIGINS: str = "http://localhost:3000,http://frontend:3000"

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",")]

    # ── Risk scoring weights (must sum to 1.0) ───────────────────────────
    # Tunable at demo time via environment variables or .env file.
    SCORE_WEIGHT_PRICE_ANOMALY:    float = 0.40   # Isolation Forest sub-score
    SCORE_WEIGHT_REPEATED_WINNER:  float = 0.30   # vendor win-rate sub-score
    SCORE_WEIGHT_VENDOR_RELATION:  float = 0.30   # related-bidder sub-score

    # Isolation Forest contamination — expected fraction of outlier bids
    ISOLATION_FOREST_CONTAMINATION: float = 0.10

    # How many past tenders (per department) to look back for repeated-winner
    REPEATED_WINNER_WINDOW: int = 50

    # Model version string stamped on every RiskAssessment row
    SCORING_MODEL_VERSION: str = "trained-xgb-v2.0"

    # Part 1: Trained Model Paths
    MODEL_DIR: str = "ml"
    MODEL_FILE: str = "composite_xgb.joblib"
    MODEL_METADATA_FILE: str = "model_metadata.json"

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
