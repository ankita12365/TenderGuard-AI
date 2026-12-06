from pydantic_settings import BaseSettings
import os


class Settings(BaseSettings):
    # Application
    APP_NAME: str = "TenderGuard AI"
    APP_VERSION: str = "0.2.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False

    # Security
    JWT_SECRET_KEY: str = ""
    
    # Default User - Only used for INITIAL seeding, never in production
    # Set via environment variables. NEVER commit real credentials to source control.
    DEFAULT_USER_EMAIL: str = os.getenv("DEFAULT_USER_EMAIL", "")
    DEFAULT_USER_NAME: str = os.getenv("DEFAULT_USER_NAME", "")
    DEFAULT_USER_PASSWORD: str = os.getenv("DEFAULT_USER_PASSWORD", "")
    
    # Demo Mode - Set to "true" to enable destructive operations (quarantine deletion, bulk resets)
    # MUST be "false" or unset in production environments
    DEMO_MODE: bool = os.getenv("DEMO_MODE", "false").lower() in ("true", "1", "yes")
    
    # Rate Limiting
    ENABLE_RATE_LIMITING: bool = True
    MAX_UPLOAD_SIZE_MB: int = 50
    API_RATE_LIMIT_PER_MINUTE: int = 60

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
