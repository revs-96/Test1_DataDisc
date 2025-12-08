"""
Configuration settings for the Data Discrepancy Detection application.
Update these values according to your local PostgreSQL setup.
"""

import os
from dataclasses import dataclass
from typing import Optional


@dataclass
class DatabaseConfig:
    """PostgreSQL Database Configuration"""
    database_url: str = os.getenv("DATABASE_URL", "")
    host: str = os.getenv("PGHOST", os.getenv("DB_HOST", "localhost"))
    port: int = int(os.getenv("PGPORT", os.getenv("DB_PORT", "5432")))
    database: str = os.getenv("PGDATABASE", os.getenv("DB_NAME", "data_discrepancy_poc"))
    user: str = os.getenv("PGUSER", os.getenv("DB_USER", "postgres"))
    password: str = os.getenv("PGPASSWORD", os.getenv("DB_PASSWORD", "postgres"))
    
    @property
    def connection_string(self) -> str:
        if self.database_url:
            return self.database_url
        return f"postgresql://{self.user}:{self.password}@{self.host}:{self.port}/{self.database}"


@dataclass
class MLConfig:
    """Machine Learning Configuration"""
    embedding_model_name: str = "all-MiniLM-L6-v2"
    classifier_model_path: str = "backend/ml/model_store/classifier/lgb_model.txt"
    training_data_path: str = "backend/ml/training_data.csv"
    
    discrepancy_threshold: float = 0.5
    fuzzy_high_threshold: float = 0.95
    fuzzy_medium_threshold: float = 0.75
    date_tolerance_days: int = 0


@dataclass
class WorkerConfig:
    """Background Worker Configuration"""
    poll_interval_seconds: int = int(os.getenv("POLL_INTERVAL", "10"))
    batch_size: int = int(os.getenv("BATCH_SIZE", "50"))


@dataclass
class APIConfig:
    """API Server Configuration"""
    host: str = os.getenv("API_HOST", "0.0.0.0")
    port: int = int(os.getenv("API_PORT", "5000"))
    debug: bool = os.getenv("DEBUG", "True").lower() == "true"
    cors_origins: list = None
    
    def __post_init__(self):
        if self.cors_origins is None:
            self.cors_origins = ["*"]


class Config:
    """Main Configuration Container"""
    db = DatabaseConfig()
    ml = MLConfig()
    worker = WorkerConfig()
    api = APIConfig()


config = Config()
