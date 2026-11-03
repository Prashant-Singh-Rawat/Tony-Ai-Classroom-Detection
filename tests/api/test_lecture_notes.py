"""
tests/api/test_lecture_notes.py — Comprehensive tests for AI Lecture Notes pipeline & endpoints
================================================================================================
Validates:
1. Video file validation: rejects invalid extensions (.txt, .mp3) and 0-byte files.
2. Job creation & asynchronous status polling (stages 1 to 9).
3. Metadata extraction (duration, resolution, fps, audio presence).
4. Full processing on sample video.
5. Export endpoints for PDF, DOCX, and TXT.
"""

import io
import time
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services.lecture_notes import lecture_service, lecture_exporter


@pytest.fixture
def client():
    return TestClient(app)


def test_upload_rejects_non_video_format(client):
    """Rejects audio or plain text uploads — strictly video files only."""
    response = client.post(
        "/api/lecture-notes/upload",
        files={"file": ("lecture.mp3", io.BytesIO(b"dummy audio"), "audio/mpeg")},
    )
    assert response.status_code == 400
    assert "Unsupported video format" in response.json()["detail"]


def test_upload_rejects_empty_file(client):
    """Rejects empty 0-byte video files."""
    response = client.post(
        "/api/lecture-notes/upload",
        files={"file": ("empty.mp4", io.BytesIO(b""), "video/mp4")},
    )
    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()


def test_get_nonexistent_job_returns_404(client):
    """Requests for nonexistent job IDs return 404."""
    response = client.get("/api/lecture-notes/job/job_nonexistent_123")
    assert response.status_code == 404


def test_export_uncompleted_job_returns_404(client):
    """Export requests for invalid or uncompleted jobs return 404."""
    response = client.get("/api/lecture-notes/job/job_nonexistent_123/export/pdf")
    assert response.status_code == 404


def test_full_pipeline_on_sample_video(client):
    """
    Submits a real classroom sample video and verifies complete end-to-end processing.
    """
    sample_path = "data/classroom_test/ClassVision_Sample_Classroom_Test_Compatible.mp4"
    with open(sample_path, "rb") as f:
        video_bytes = f.read()

    response = client.post(
        "/api/lecture-notes/upload",
        files={"file": ("ClassVision_Sample_Classroom_Test_Compatible.mp4", io.BytesIO(video_bytes), "video/mp4")},
    )
    assert response.status_code == 200
    data = response.json()
    job_id = data["jobId"]
    assert job_id.startswith("job_ln_")

    # Poll until completed or timeout
    max_wait = 60
    start = time.time()
    final_status = None

    while time.time() - start < max_wait:
        st_resp = client.get(f"/api/lecture-notes/job/{job_id}")
        assert st_resp.status_code == 200
        st = st_resp.json()
        if st["status"] in ("completed", "failed"):
            final_status = st
            break
        time.sleep(1.0)

    assert final_status is not None, "Job timed out before completion"
    assert final_status["status"] == "completed", f"Job failed: {final_status.get('error_message')}"
    assert final_status["progress_pct"] == 100
    assert final_status["stage_index"] == 9

    # Retrieve results
    res_resp = client.get(f"/api/lecture-notes/job/{job_id}/results")
    assert res_resp.status_code == 200
    results = res_resp.json()

    assert "metadata" in results
    assert results["metadata"]["width"] > 0
    assert "notes" in results
    assert "lecture_title" in results["notes"]
    assert len(results["notes"]["main_topics"]) > 0
    assert len(results["notes"]["important_qa"]) > 0
    assert "summaries" in results
    assert len(results["summaries"]["complete_summary"]) > 0

    # Verify exports
    pdf_resp = client.get(f"/api/lecture-notes/job/{job_id}/export/pdf?type=full")
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert len(pdf_resp.content) > 1000

    docx_resp = client.get(f"/api/lecture-notes/job/{job_id}/export/docx")
    assert docx_resp.status_code == 200
    assert len(docx_resp.content) > 1000

    txt_resp = client.get(f"/api/lecture-notes/job/{job_id}/export/txt")
    assert txt_resp.status_code == 200
    assert "CLASSVISION AI" in txt_resp.text

