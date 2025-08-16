from typing import Optional, List
from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum


class JobStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class PDFUploadResponse(BaseModel):
    job_id: str
    filename: str
    status: JobStatus
    message: str
    created_at: datetime


class PDFProcessingStatus(BaseModel):
    job_id: str
    status: JobStatus
    progress: float = Field(ge=0.0, le=100.0)
    current_page: Optional[int] = None
    total_pages: Optional[int] = None
    positions_found: int = 0
    errors: List[str] = []
    updated_at: datetime


class ExtractionOptions(BaseModel):
    """Options for PDF extraction"""
    extract_images: bool = True
    extract_text: bool = True
    extract_notation: bool = True
    min_confidence: float = Field(default=0.7, ge=0.0, le=1.0)
    max_pages: Optional[int] = None
    page_range: Optional[List[int]] = None  # Specific pages to process
    use_ocr: bool = True
    use_ml_detection: bool = True