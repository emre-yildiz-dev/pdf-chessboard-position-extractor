from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks, Depends
from fastapi.responses import JSONResponse
from typing import Optional, Dict
import uuid
import shutil
from pathlib import Path
from loguru import logger
import asyncio
from datetime import datetime

from app.core.config import settings
from app.schemas.pdf import (
    PDFUploadResponse, 
    PDFProcessingStatus, 
    ExtractionOptions,
    JobStatus
)
from app.schemas.fen import ChessPositionResponse
from app.services.fen_generator import FENExtractionOrchestrator
from app.models.chess import ExtractionResult

router = APIRouter()

# In-memory job storage (replace with Redis/database in production)
jobs: Dict[str, Dict] = {}


@router.post("/upload", response_model=PDFUploadResponse)
async def upload_pdf(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    extract_images: bool = True,
    extract_text: bool = True,
    extract_notation: bool = True,
    min_confidence: float = 0.7,
    use_ocr: bool = True,
    use_ml_detection: bool = True,
    max_pages: Optional[int] = None
):
    """Upload a PDF file for chess position extraction"""
    
    # Validate file
    if not file.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")
    
    if file.size > settings.MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400, 
            detail=f"File too large. Maximum size is {settings.MAX_FILE_SIZE / 1024 / 1024}MB"
        )
    
    # Generate job ID
    job_id = str(uuid.uuid4())
    
    # Save file
    upload_path = Path(settings.UPLOAD_DIR) / f"{job_id}.pdf"
    try:
        with open(upload_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        logger.error(f"Failed to save file: {e}")
        raise HTTPException(status_code=500, detail="Failed to save uploaded file")
    
    # Create extraction options
    options = ExtractionOptions(
        extract_images=extract_images,
        extract_text=extract_text,
        extract_notation=extract_notation,
        min_confidence=min_confidence,
        max_pages=max_pages,
        use_ocr=use_ocr,
        use_ml_detection=use_ml_detection
    )
    
    # Initialize job
    jobs[job_id] = {
        "status": JobStatus.PENDING,
        "filename": file.filename,
        "progress": 0,
        "result": None,
        "error": None
    }
    
    # Start background processing
    background_tasks.add_task(process_pdf, job_id, str(upload_path), options)
    
    return PDFUploadResponse(
        job_id=job_id,
        filename=file.filename,
        status=JobStatus.PENDING,
        message="PDF uploaded successfully. Processing started.",
        created_at=datetime.now()
    )


async def process_pdf(job_id: str, pdf_path: str, options: ExtractionOptions):
    """Background task to process PDF"""
    try:
        # Update job status
        jobs[job_id]["status"] = JobStatus.PROCESSING
        
        # Process PDF
        orchestrator = FENExtractionOrchestrator()
        result = await orchestrator.extract_from_pdf(pdf_path, options, job_id)
        
        # Store result
        jobs[job_id]["result"] = result
        jobs[job_id]["status"] = JobStatus.COMPLETED
        jobs[job_id]["progress"] = 100
        
        # Cleanup
        orchestrator.cleanup()
        
    except Exception as e:
        logger.error(f"PDF processing failed for job {job_id}: {e}")
        jobs[job_id]["status"] = JobStatus.FAILED
        jobs[job_id]["error"] = str(e)
    
    finally:
        # Clean up uploaded file after processing
        try:
            Path(pdf_path).unlink()
        except:
            pass


@router.get("/{job_id}/status", response_model=PDFProcessingStatus)
async def get_job_status(job_id: str):
    """Get the status of a PDF processing job"""
    
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = jobs[job_id]
    
    return PDFProcessingStatus(
        job_id=job_id,
        status=job["status"],
        progress=job.get("progress", 0),
        positions_found=len(job["result"].positions_found) if job.get("result") else 0,
        errors=job["result"].errors if job.get("result") else [],
        updated_at=datetime.now()
    )


@router.get("/{job_id}/results")
async def get_job_results(job_id: str):
    """Get the extraction results for a completed job"""
    
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = jobs[job_id]
    
    if job["status"] != JobStatus.COMPLETED:
        raise HTTPException(
            status_code=400, 
            detail=f"Job is not completed. Current status: {job['status']}"
        )
    
    result: ExtractionResult = job["result"]
    
    # Convert to response format
    positions = []
    for pos in result.positions_found:
        positions.append(ChessPositionResponse(
            fen=pos.fen,
            confidence=pos.confidence,
            page_number=pos.page_number,
            position_type=pos.position_type,
            bbox=list(pos.image_bbox) if pos.image_bbox else None,
            metadata={}
        ))
    
    return {
        "job_id": job_id,
        "filename": result.filename,
        "total_pages": result.total_pages,
        "positions_found": len(positions),
        "positions": positions,
        "processing_time": result.processing_time,
        "errors": result.errors
    }


@router.delete("/{job_id}")
async def cancel_job(job_id: str):
    """Cancel a running job"""
    
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = jobs[job_id]
    
    if job["status"] in [JobStatus.COMPLETED, JobStatus.FAILED]:
        raise HTTPException(status_code=400, detail="Job already finished")
    
    # Mark as failed (cancelled)
    job["status"] = JobStatus.FAILED
    job["error"] = "Job cancelled by user"
    
    # Clean up uploaded file
    upload_path = Path(settings.UPLOAD_DIR) / f"{job_id}.pdf"
    if upload_path.exists():
        upload_path.unlink()
    
    return {"message": "Job cancelled successfully"}


@router.post("/extract-from-url")
async def extract_from_url(
    background_tasks: BackgroundTasks,
    url: str,
    options: ExtractionOptions = ExtractionOptions()
):
    """Extract chess positions from a PDF URL"""
    import httpx
    import tempfile
    
    # Download PDF
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(url, follow_redirects=True)
            response.raise_for_status()
            
            if response.headers.get("content-type") != "application/pdf":
                raise HTTPException(status_code=400, detail="URL does not point to a PDF file")
            
    except httpx.RequestError as e:
        raise HTTPException(status_code=400, detail=f"Failed to download PDF: {str(e)}")
    
    # Save to temporary file
    job_id = str(uuid.uuid4())
    temp_path = Path(settings.TEMP_DIR) / f"{job_id}.pdf"
    
    with open(temp_path, "wb") as f:
        f.write(response.content)
    
    # Initialize job
    jobs[job_id] = {
        "status": JobStatus.PENDING,
        "filename": url.split("/")[-1] or "downloaded.pdf",
        "progress": 0,
        "result": None,
        "error": None
    }
    
    # Process in background
    background_tasks.add_task(process_pdf, job_id, str(temp_path), options)
    
    return PDFUploadResponse(
        job_id=job_id,
        filename=jobs[job_id]["filename"],
        status=JobStatus.PENDING,
        message="PDF downloaded and processing started.",
        created_at=datetime.now()
    )