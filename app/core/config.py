from typing import List, Optional
from pydantic_settings import BaseSettings
from pydantic import Field, validator
import os


class Settings(BaseSettings):
    # API Settings
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "ChessDuel PDF FEN Extractor"
    VERSION: str = "1.0.0"
    
    # Server Settings
    HOST: str = Field(default="0.0.0.0", env="HOST")
    PORT: int = Field(default=8000, env="PORT")
    DEBUG: bool = Field(default=True, env="DEBUG")
    
    # CORS Settings
    BACKEND_CORS_ORIGINS: List[str] = Field(
        default=["http://localhost:3000", "http://localhost:5173"],
        env="BACKEND_CORS_ORIGINS"
    )
    
    # Redis Settings
    REDIS_URL: str = Field(default="redis://localhost:6379", env="REDIS_URL")
    
    # Celery Settings
    CELERY_BROKER_URL: str = Field(default="redis://localhost:6379/0", env="CELERY_BROKER_URL")
    CELERY_RESULT_BACKEND: str = Field(default="redis://localhost:6379/0", env="CELERY_RESULT_BACKEND")
    
    # Storage Settings
    USE_S3: bool = Field(default=False, env="USE_S3")
    S3_ENDPOINT_URL: Optional[str] = Field(default=None, env="S3_ENDPOINT_URL")
    S3_ACCESS_KEY: Optional[str] = Field(default=None, env="S3_ACCESS_KEY")
    S3_SECRET_KEY: Optional[str] = Field(default=None, env="S3_SECRET_KEY")
    S3_BUCKET_NAME: str = Field(default="chessduel-pdfs", env="S3_BUCKET_NAME")
    
    # Local Storage
    UPLOAD_DIR: str = Field(default="uploads", env="UPLOAD_DIR")
    TEMP_DIR: str = Field(default="temp", env="TEMP_DIR")
    
    # PDF Processing Settings
    MAX_FILE_SIZE: int = Field(default=50 * 1024 * 1024, env="MAX_FILE_SIZE")  # 50MB
    ALLOWED_EXTENSIONS: List[str] = [".pdf"]
    MAX_PAGES_PER_PDF: int = Field(default=100, env="MAX_PAGES_PER_PDF")
    
    # Chess Recognition Settings
    MIN_BOARD_SIZE: int = Field(default=200, env="MIN_BOARD_SIZE")  # Minimum board size in pixels
    CONFIDENCE_THRESHOLD: float = Field(default=0.7, env="CONFIDENCE_THRESHOLD")
    
    # ML Model Settings
    USE_GPU: bool = Field(default=False, env="USE_GPU")
    MODEL_PATH: str = Field(default="app/ml_models", env="MODEL_PATH")
    BOARD_DETECTOR_MODEL: str = "board_detector.onnx"
    PIECE_CLASSIFIER_MODEL: str = "piece_classifier.onnx"
    
    # OCR Settings
    TESSERACT_CMD: Optional[str] = Field(default=None, env="TESSERACT_CMD")
    OCR_LANGUAGES: List[str] = Field(default=["eng"], env="OCR_LANGUAGES")
    
    # Cache Settings
    CACHE_TTL: int = Field(default=3600, env="CACHE_TTL")  # 1 hour
    ENABLE_CACHE: bool = Field(default=True, env="ENABLE_CACHE")
    
    # Database Settings (Optional)
    DATABASE_URL: Optional[str] = Field(default=None, env="DATABASE_URL")
    
    # Security Settings
    SECRET_KEY: str = Field(default="your-secret-key-here", env="SECRET_KEY")
    ALGORITHM: str = Field(default="HS256", env="ALGORITHM")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=30, env="ACCESS_TOKEN_EXPIRE_MINUTES")
    
    # Logging
    LOG_LEVEL: str = Field(default="INFO", env="LOG_LEVEL")
    LOG_FILE: Optional[str] = Field(default=None, env="LOG_FILE")
    
    class Config:
        env_file = ".env"
        case_sensitive = True
        
    @validator("BACKEND_CORS_ORIGINS", pre=True)
    def assemble_cors_origins(cls, v: str | List[str]) -> List[str]:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",")]
        elif isinstance(v, (list, str)):
            return v
        raise ValueError(v)
    
    @validator("UPLOAD_DIR", "TEMP_DIR", "MODEL_PATH")
    def create_directories(cls, v: str) -> str:
        os.makedirs(v, exist_ok=True)
        return v


settings = Settings()