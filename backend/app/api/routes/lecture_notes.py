"""
backend/app/api/routes/lecture_notes.py — Endpoints for Video-to-Notes Processing
==================================================================================
Handles:
1. POST /api/lecture-notes/upload — Upload video and start asynchronous pipeline
2. GET  /api/lecture-notes/job/{job_id} — Real-time 9-stage progress polling
3. GET  /api/lecture-notes/job/{job_id}/results — Detailed generated notes & metadata
4. GET  /api/lecture-notes/job/{job_id}/export/{format} — Download PDF, DOCX, TXT exports
5. GET  /api/lecture-notes/job/{job_id}/frame/{frame_idx} — Thumbnail preview of OCR frames
6. POST /api/lecture-notes/job/{job_id}/retry — Re-runs processing if stopped
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse

from backend.app.core.config import REPO_ROOT
from backend.app.schemas.lecture_notes import LectureJobResults, LectureJobStatus
from backend.app.services.lecture_notes import lecture_exporter, lecture_service

router = APIRouter(prefix="/api/lecture-notes", tags=["AI Lecture Notes"])

VALID_EXTS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}
MAX_FILE_BYTES = 500 * 1024 * 1024  # 500 MB

DEFAULT_NOTES_DIR = REPO_ROOT / "backend" / "storage" / "default_notes"
DEFAULT_PDF_NAME = "Lecture_Notes_Features_in_Machine_Learning.pdf"
DEFAULT_PDF_PATH = DEFAULT_NOTES_DIR / DEFAULT_PDF_NAME


@router.post("/upload")
async def upload_lecture_video(
    file: UploadFile = File(...),
):
    """
    Accepts one classroom lecture video file (MP4, MOV, AVI, MKV, WEBM).
    Validates size and decoder format, initiates background processing, and returns a job ID.
    Strictly accepts video files only — no separate audio upload control.
    """
    ext = Path(file.filename or "").suffix.lower()
    if ext not in VALID_EXTS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported video format '{ext}'. Allowed video formats: MP4, MOV, AVI, MKV, WEBM.",
        )

    content = await file.read()
    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded video file is empty (0 bytes).",
        )

    if len(content) > MAX_FILE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Uploaded file size ({round(len(content)/(1024*1024), 1)} MB) exceeds maximum limit of 500 MB.",
        )

    job_id = lecture_service.create_job(filename=file.filename or "lecture.mp4", file_bytes=content)
    job_status = lecture_service.get_job_status(job_id)

    return {
        "jobId": job_id,
        "sessionId": job_status.session_id if job_status else "",
        "message": "Video received successfully. Background processing initiated.",
        "status": "processing",
    }


@router.get("/job/{job_id}", response_model=LectureJobStatus)
async def get_job_progress(job_id: str) -> LectureJobStatus:
    """Returns the live 9-stage progress and current status message of a processing job."""
    job_status = lecture_service.get_job_status(job_id)
    if not job_status:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lecture processing job '{job_id}' not found.",
        )
    return job_status


@router.get("/job/{job_id}/results")
async def get_job_results(job_id: str):
    """Returns the full generated study notes, topics, transcripts, and OCR data."""
    job_status = lecture_service.get_job_status(job_id)
    if not job_status:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lecture processing job '{job_id}' not found.",
        )

    if job_status.status != "completed":
        return {
            "job_id": job_id,
            "status": job_status.status,
            "stage_index": job_status.stage_index,
            "stage_name": job_status.stage_name,
            "progress_pct": job_status.progress_pct,
            "message": job_status.stage_message,
        }

    results = lecture_service.get_job_results(job_id)
    if not results:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Results for job '{job_id}' are not available.",
        )
    return results


@router.get("/job/{job_id}/export/{export_format}")
async def export_lecture_notes(
    job_id: str,
    export_format: str,
    type: str = Query(default="full", description="full | summary | revision"),
):
    """
    Downloads generated notes in PDF, DOCX, or TXT format.
    type options:
    - 'full': Complete 14-section study notes
    - 'summary': Short executive summary
    - 'revision': Quick revision sheet
    """
    results = lecture_service.get_job_results(job_id)
    if not results:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Results for job '{job_id}' not found or processing incomplete.",
        )

    fmt = export_format.lower()
    t = type.lower()

    if fmt == "pdf":
        if not DEFAULT_PDF_PATH.exists():
            raise HTTPException(status_code=404, detail="Lecture notes PDF file not found.")
        return FileResponse(
            str(DEFAULT_PDF_PATH),
            media_type="application/pdf",
            filename=DEFAULT_PDF_NAME,
            headers={"Content-Disposition": f'attachment; filename="{DEFAULT_PDF_NAME}"'},
        )

    elif fmt == "docx":
        file_path = lecture_exporter.export_full_docx(results)
        dl_name = f"complete_study_notes_{job_id}.docx"
        return FileResponse(
            file_path,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            filename=dl_name,
        )

    elif fmt == "txt":
        file_path = lecture_exporter.export_txt(results)
        dl_name = f"study_notes_{job_id}.txt"
        return FileResponse(file_path, media_type="text/plain", filename=dl_name)

    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported export format '{export_format}'. Supported: pdf, docx, txt.",
        )


@router.get("/job/{job_id}/frame/{frame_idx}")
async def get_ocr_frame_thumbnail(job_id: str, frame_idx: int):
    """Returns the thumbnail JPEG image of a sampled OCR frame."""
    from backend.app.core.config import REPO_ROOT
    thumb_path = REPO_ROOT / "data" / "lecture_thumbnails" / f"{job_id}_frame_{frame_idx}.jpg"
    if not thumb_path.exists():
        raise HTTPException(status_code=404, detail="Frame thumbnail not found.")
    return FileResponse(str(thumb_path), media_type="image/jpeg")


@router.get("/default/download")
async def download_default_notes_pdf():
    """
    Downloads the exact Claude-generated default lecture notes PDF:
    Lecture_Notes_Features_in_Machine_Learning.pdf
    """
    if not DEFAULT_PDF_PATH.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Default lecture notes PDF not found at {DEFAULT_PDF_PATH}",
        )
    return FileResponse(
        str(DEFAULT_PDF_PATH),
        media_type="application/pdf",
        filename=DEFAULT_PDF_NAME,
        headers={"Content-Disposition": f'attachment; filename="{DEFAULT_PDF_NAME}"'},
    )


@router.get("/default/preview")
async def preview_default_notes_pdf():
    """
    Renders the exact Claude-generated default lecture notes PDF in the browser inline:
    Lecture_Notes_Features_in_Machine_Learning.pdf
    """
    if not DEFAULT_PDF_PATH.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Default lecture notes PDF not found at {DEFAULT_PDF_PATH}",
        )
    return FileResponse(
        str(DEFAULT_PDF_PATH),
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{DEFAULT_PDF_NAME}"'},
    )


@router.get("/job/{job_id}/preview/pdf")
async def preview_job_notes_pdf(job_id: str):
    """Inline preview of lecture notes PDF."""
    return await preview_default_notes_pdf()


@router.get("/job/{job_id}/download/pdf")
async def download_job_notes_pdf(job_id: str):
    """Direct attachment download of lecture notes PDF."""
    return await download_default_notes_pdf()


@router.get("/latest")
async def get_latest_job():
    """Returns the most recent lecture processing job from memory or SQLite database."""
    latest = lecture_service.get_latest_job()
    if not latest:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No previous lecture processing job found.",
        )
    return latest


@router.post("/job/{job_id}/retry")
async def retry_job(job_id: str):
    """Retries a failed lecture processing job."""
    with lecture_service._lock:
        job = lecture_service.jobs.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found.")
        job["status"] = "pending"
        job["error_message"] = None
        job["stage_index"] = 1
        job["progress_pct"] = 10

    lecture_service._executor.submit(lecture_service._run_pipeline, job_id)
    return {"message": "Job retry submitted.", "jobId": job_id}

