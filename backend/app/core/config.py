from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Application
    APP_NAME: str = "TenderGuard AI"
    APP_VERSION: str = "0.2.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False

    # Security
    JWT_SECRET_KEY: str = ""
    DEFAULT_USER_EMAIL: str = "user@tenderguard.gov"
    DEFAULT_USER_NAME: str = "TenderGuard User"
    DEFAULT_USER_PASSWORD: str = "demo123"

    # Database
    DATABASE_URL: str = "postgresql://tenderguard:tenderguard@db:5432/tenderguard"

    # CORS — comma-separated origins
    ALLOWED_ORIGINS: str = "http://localhost:3000,http://frontend:3000"

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    # ── Risk scoring weights (must sum to 1.0) ───────────────────────────
    SCORE_WEIGHT_PRICE_ANOMALY:    float = 0.40
    SCORE_WEIGHT_REPEATED_WINNER:  float = 0.30
    SCORE_WEIGHT_VENDOR_RELATION:  float = 0.30

    ISOLATION_FOREST_CONTAMINATION: float = 0.10
    REPEATED_WINNER_WINDOW: int = 50

    SCORING_MODEL_VERSION: str = "v3.1-calibrated-leakage-free"

    MODEL_DIR: str = "ml"
    MODEL_FILE: str = "composite_xgb.joblib"
    MODEL_METADATA_FILE: str = "model_metadata.json"

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
