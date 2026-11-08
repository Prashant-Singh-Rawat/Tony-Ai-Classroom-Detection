"""
backend/app/api/routes/lecture_notes.py — Endpoints for Real AI Lecture Notes Pipeline
=========================================================================================
Handles:
 POST /api/lecture-notes/upload              — Upload video, start real AI pipeline
 GET  /api/lecture-notes/job/{job_id}        — Real-time 11-stage progress polling
 GET  /api/lecture-notes/job/{job_id}/results — Full AI-generated notes & metadata
 GET  /api/lecture-notes/job/{job_id}/pdf    — Download/preview generated PDF
 GET  /api/lecture-notes/job/{job_id}/transcript — Transcript segments
 GET  /api/lecture-notes/job/{job_id}/topics  — Topic segments
 GET  /api/lecture-notes/job/{job_id}/notes  — Study notes JSON
 GET  /api/lecture-notes/job/{job_id}/summary — Summaries JSON
 GET  /api/lecture-notes/job/{job_id}/questions — Questions JSON
 GET  /api/lecture-notes/latest             — Latest completed job
 POST /api/lecture-notes/job/{job_id}/retry — Retry failed job

NOTE: Static /default/download and /default/preview endpoints have been removed.
      Every video upload now generates its own unique AI notes from actual content.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import APIRouter, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse, StreamingResponse

from backend.app.core.config import REPO_ROOT
from backend.app.database.db import SessionLocal
from backend.app.database.models import LectureJobRecord
from backend.app.schemas.lecture_notes import LectureJobStatus
from backend.app.services.lecture_notes import lecture_service

router = APIRouter(prefix="/api/lecture-notes", tags=["AI Lecture Notes"])

VALID_EXTS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}
MAX_FILE_BYTES = 500 * 1024 * 1024  # 500 MB

PDF_OUTPUT_DIR = REPO_ROOT / "data" / "lecture_pdfs"
UPLOAD_DIR = REPO_ROOT / "data" / "lecture_uploads"


@router.post("/upload")
async def upload_lecture_video(file: UploadFile = File(...)):
    """
    Accepts a classroom lecture video (MP4, MOV, AVI, MKV, WEBM).
    Validates format and size, then starts the real multimodal AI pipeline.
    Returns a job ID for progress polling.
    """
    ext = Path(file.filename or "").suffix.lower()
    if ext not in VALID_EXTS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported video format '{ext}'. Allowed: MP4, MOV, AVI, MKV, WEBM.",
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
            detail=f"File size ({round(len(content)/(1024*1024),1)} MB) exceeds 500 MB limit.",
        )

    job_id = lecture_service.create_job(filename=file.filename or "lecture.mp4", file_bytes=content)
    job_status = lecture_service.get_job_status(job_id)

    return {
        "jobId": job_id,
        "sessionId": job_status.session_id if job_status else "",
        "message": "Video received. Real AI processing pipeline started.",
        "status": "processing",
        "pipeline": "real_ai",
    }


@router.get("/job/{job_id}", response_model=LectureJobStatus)
async def get_job_progress(job_id: str) -> LectureJobStatus:
    """Returns the live 11-stage progress and status message of a processing job."""
    job_status = lecture_service.get_job_status(job_id)
    if not job_status:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lecture processing job '{job_id}' not found.",
        )
    return job_status


@router.get("/job/{job_id}/results")
async def get_job_results(job_id: str):
    """Returns the full AI-generated study notes, topics, transcripts, and PDF info."""
    job_status = lecture_service.get_job_status(job_id)
    if not job_status:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lecture processing job '{job_id}' not found.",
        )

    if job_status.status not in ("completed", "failed"):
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
            detail=f"Results for job '{job_id}' are not yet available.",
        )
    return results


@router.get("/job/{job_id}/video")
async def get_job_video(job_id: str):
    """Streams the uploaded lecture video file for in-browser playback."""
    candidates = list(UPLOAD_DIR.glob(f"*{job_id}*"))
    video_candidates = [c for c in candidates if c.suffix.lower() in (".mp4", ".mov", ".avi", ".mkv", ".webm")]
    if not video_candidates:
        results = lecture_service.get_job_results(job_id)
        if results and results.get("filename"):
            fn = results["filename"]
            p = UPLOAD_DIR / fn
            if p.exists():
                video_candidates = [p]
    if not video_candidates:
        raise HTTPException(status_code=404, detail="Lecture video file not found.")
    video_path = video_candidates[0]
    return FileResponse(
        str(video_path),
        media_type="video/mp4",
        headers={"Accept-Ranges": "bytes"}
    )


@router.get("/job/{job_id}/pdf")
async def get_job_pdf(
    job_id: str,
    inline: bool = Query(default=False, description="Set true for browser preview; false for download"),
):
    """
    Downloads or previews the AI-generated lecture notes PDF for a completed job.
    Use ?inline=true for browser preview, default is download.
    """
    results = lecture_service.get_job_results(job_id)
    if not results:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job '{job_id}' results not found. Processing may still be running.",
        )

    pdf_filename = results.get("pdf_filename", f"lecture_notes_{job_id}.pdf")
    pdf_path = PDF_OUTPUT_DIR / pdf_filename

    if not pdf_path.exists():
        # Try to find any matching pdf
        candidates = list(PDF_OUTPUT_DIR.glob(f"*{job_id}*.pdf"))
        if candidates:
            pdf_path = candidates[0]
            pdf_filename = pdf_path.name
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Generated PDF not found. PDF generation may have failed.",
            )

    disposition = "inline" if inline else "attachment"
    return FileResponse(
        str(pdf_path),
        media_type="application/pdf",
        filename=pdf_filename,
        headers={"Content-Disposition": f'{disposition}; filename="{pdf_filename}"'},
    )


@router.get("/job/{job_id}/export/{export_format}")
async def export_lecture_notes(
    job_id: str,
    export_format: str,
    type: str = Query(default="full", description="full | summary | revision"),
):
    """Downloads generated notes in PDF, DOCX, or TXT format."""
    results = lecture_service.get_job_results(job_id)
    if not results:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Results for job '{job_id}' not found or processing incomplete.",
        )

    fmt = export_format.lower()
    if fmt == "pdf":
        return await get_job_pdf(job_id=job_id, inline=False)
    elif fmt == "docx":
        from backend.app.services.lecture_notes.exporter import lecture_exporter
        file_path = lecture_exporter.export_full_docx(results)
        dl_name = f"complete_study_notes_{job_id}.docx"
        return FileResponse(
            file_path,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            filename=dl_name,
        )
    elif fmt == "txt":
        from backend.app.services.lecture_notes.exporter import lecture_exporter
        file_path = lecture_exporter.export_txt(results)
        dl_name = f"study_notes_{job_id}.txt"
        return FileResponse(file_path, media_type="text/plain", filename=dl_name)
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported export format '{export_format}'. Supported: pdf, docx, txt.",
        )


@router.get("/job/{job_id}/transcript")
async def get_job_transcript(job_id: str):
    """Returns the speech transcript segments for a completed job."""
    results = lecture_service.get_job_results(job_id)
    if not results:
        raise HTTPException(status_code=404, detail="Job results not found.")
    return {
        "job_id": job_id,
        "language": results.get("transcript_language", "en"),
        "full_text": results.get("transcript_full_text", ""),
        "segments": results.get("transcript_segments", []),
    }


@router.get("/job/{job_id}/topics")
async def get_job_topics(job_id: str):
    """Returns the identified topic segments for a completed job."""
    results = lecture_service.get_job_results(job_id)
    if not results:
        raise HTTPException(status_code=404, detail="Job results not found.")
    return {
        "job_id": job_id,
        "topics": results.get("topics", []),
    }


@router.get("/job/{job_id}/notes")
async def get_job_notes(job_id: str):
    """Returns the AI-generated study notes for a completed job."""
    results = lecture_service.get_job_results(job_id)
    if not results:
        raise HTTPException(status_code=404, detail="Job results not found.")
    return {
        "job_id": job_id,
        "notes": results.get("notes", {}),
    }


@router.get("/job/{job_id}/summary")
async def get_job_summary(
    job_id: str,
    summary_type: str = Query(default="complete", description="complete | short | topic_wise | revision"),
):
    """Returns the summary for a completed job."""
    results = lecture_service.get_job_results(job_id)
    if not results:
        raise HTTPException(status_code=404, detail="Job results not found.")
    summaries = results.get("summaries", {})
    if summary_type == "short":
        return {"job_id": job_id, "summary": summaries.get("short_summary", "")}
    if summary_type == "topic_wise":
        return {"job_id": job_id, "summary": summaries.get("topic_wise_summary", [])}
    if summary_type == "revision":
        return {"job_id": job_id, "summary": summaries.get("quick_revision_sheet", [])}
    return {"job_id": job_id, "summary": summaries.get("complete_summary", "")}


@router.get("/job/{job_id}/questions")
async def get_job_questions(job_id: str):
    """Returns practice questions and MCQs for a completed job."""
    results = lecture_service.get_job_results(job_id)
    if not results:
        raise HTTPException(status_code=404, detail="Job results not found.")
    return {
        "job_id": job_id,
        "questions": results.get("questions", {}),
    }


@router.get("/latest")
async def get_latest_job():
    """Returns the most recently completed lecture processing job."""
    latest = lecture_service.get_latest_job()
    if not latest:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No completed lecture processing job found.",
        )
    return latest


@router.get("/history")
async def get_lecture_history():
    """Returns historical lecture processing jobs from the persistent database."""
    db = SessionLocal()
    try:
        records = (
            db.query(LectureJobRecord)
            .order_by(LectureJobRecord.created_at.desc())
            .limit(50)
            .all()
        )
        history = []
        for r in records:
            title = r.filename.replace(".mp4", "").replace(".avi", "").replace(".mov", "").replace(".webm", "").replace("_", " ").title() if r.filename else "Lecture Video"
            history.append({
                "job_id": r.id,
                "session_id": r.session_id,
                "filename": r.filename,
                "title": title,
                "duration": r.duration_formatted or "—",
                "duration_seconds": r.duration_seconds,
                "status": r.status,
                "created_at": str(r.created_at) if r.created_at else None,
                "has_notes": bool(r.results_json),
                "pdf_url": f"/api/lecture-notes/job/{r.id}/pdf" if r.status == "completed" else None,
            })
        return {"total": len(history), "jobs": history}
    finally:
        db.close()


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
        job["progress_pct"] = 8

    lecture_service._executor.submit(lecture_service._run_pipeline, job_id)
    return {"message": "Job retry submitted.", "jobId": job_id}


@router.put("/job/{job_id}/notes")
async def update_job_notes(job_id: str, payload: dict):
    """Allows user to edit and save updated notes, automatically regenerating PDF/DOCX."""
    try:
        updated_res = lecture_service.update_notes(job_id, payload.get("notes", payload))
        return {
            "message": "Notes updated successfully and document exports regenerated.",
            "job_id": job_id,
            "notes": updated_res.get("notes", {}),
            "pdf_download_url": f"/api/lecture-notes/job/{job_id}/pdf",
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/job/{job_id}/regenerate")
async def regenerate_full_notes(job_id: str):
    """Regenerates the complete 12-section notes and exports from source transcript and OCR."""
    try:
        updated_res = lecture_service.regenerate_notes(job_id)
        return {
            "message": "Full notes successfully regenerated.",
            "job_id": job_id,
            "notes": updated_res.get("notes", {}),
            "pdf_download_url": f"/api/lecture-notes/job/{job_id}/pdf",
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/job/{job_id}/chapter/{chapter_idx}/regenerate")
async def regenerate_chapter_notes(job_id: str, chapter_idx: int):
    """Regenerates a specific chapter within the lecture notes."""
    try:
        updated_res = lecture_service.regenerate_notes(job_id, chapter_idx=chapter_idx)
        return {
            "message": f"Chapter {chapter_idx+1} successfully regenerated.",
            "job_id": job_id,
            "chapter": updated_res.get("notes", {}).get("chapters", [])[chapter_idx] if "chapters" in updated_res.get("notes", {}) else {},
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

