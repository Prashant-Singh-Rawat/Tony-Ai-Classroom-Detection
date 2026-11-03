"""
scripts/verify_default_notes_workflow.py — End-to-End Verification of Default Lecture Notes PDF
================================================================================================
Tests:
1. Video file upload and container validation.
2. Metadata extraction (filename, duration, resolution, dimensions).
3. Status polling and completion.
4. Results retrieval and transparency notice validation.
5. In-browser preview endpoint verification (HTTP 200, inline disposition).
6. Direct download endpoint verification (HTTP 200, attachment, exact Claude PDF bytes).
7. Downloaded PDF integrity check via pypdf (2 pages, full text extraction).
8. SQLite database persistence check for browser refresh simulation.
"""

import hashlib
import os
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

import pypdf
import requests


BASE_URL = "http://127.0.0.1:8000/api"
DEFAULT_PDF_SRC = REPO_ROOT / "backend" / "storage" / "default_notes" / "Lecture_Notes_Features_in_Machine_Learning.pdf"
DOWNLOAD_DEST = REPO_ROOT / "data" / "lecture_exports" / "Downloaded_Claude_Verification_Notes.pdf"
DOWNLOAD_DEST.parent.mkdir(parents=True, exist_ok=True)

def md5(fname):
    hash_md5 = hashlib.md5()
    with open(fname, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            hash_md5.update(chunk)
    return hash_md5.hexdigest()

def run_verification():
    print("=" * 70)
    print("CLASSVISION AI — DEFAULT LECTURE NOTES PDF END-TO-END VERIFICATION")
    print("=" * 70)

    # Step 1: Check original source PDF
    assert DEFAULT_PDF_SRC.exists(), f"Source PDF missing at {DEFAULT_PDF_SRC}"
    src_size = os.path.getsize(DEFAULT_PDF_SRC)
    src_hash = md5(DEFAULT_PDF_SRC)
    print(f"[1] Source Claude PDF: {DEFAULT_PDF_SRC}")
    print(f"    Size: {src_size} bytes | MD5: {src_hash}")
    assert src_size == 6835, f"Unexpected source size: {src_size}"

    # Step 2: Upload Lecture Video
    video_path = REPO_ROOT / "data" / "classroom_test" / "ClassVision_Sample_Classroom_Test_Compatible.mp4"
    print(f"\n[2] Uploading video: {video_path.name}...")
    with open(video_path, "rb") as f:
        files = {"file": (video_path.name, f, "video/mp4")}
        res = requests.post(f"{BASE_URL}/lecture-notes/upload", files=files)
    assert res.status_code == 200, f"Upload failed: {res.text}"
    job_id = res.json()["jobId"]
    session_id = res.json()["sessionId"]
    print(f"    Upload Accepted (HTTP 200). Job ID: {job_id}, Session: {session_id}")

    # Step 3: Poll Progress & Validation Completion
    print(f"\n[3] Polling job status...")
    final_st = None
    for _ in range(20):
        st_res = requests.get(f"{BASE_URL}/lecture-notes/job/{job_id}")
        assert st_res.status_code == 200
        st = st_res.json()
        print(f"    Stage {st['stage_index']}/9: {st['stage_name']} ({st['progress_pct']}%) - {st['stage_message']}")
        if st["status"] == "completed":
            final_st = st
            break
        time.sleep(0.5)
    assert final_st is not None and final_st["status"] == "completed", "Job did not complete"
    print("    Processing complete!")

    # Step 4: Retrieve Results
    print(f"\n[4] Fetching job results...")
    res_resp = requests.get(f"{BASE_URL}/lecture-notes/job/{job_id}/results")
    assert res_resp.status_code == 200
    results = res_resp.json()

    meta = results["metadata"]
    print(f"    Filename:   {meta['filename']}")
    print(f"    Duration:   {meta['duration_formatted']} ({meta['duration_seconds']}s)")
    print(f"    Resolution: {meta['resolution']} ({meta['width']}x{meta['height']})")
    print(f"    FPS:        {meta['fps']}")
    print(f"    File Size:  {meta['file_size_formatted']}")
    print(f"    PDF Avail:  {results.get('pdf_available')}")
    print(f"    PDF Name:   {results.get('pdf_filename')}")
    print(f"    Notice:     {results.get('transparency_label')} — {results.get('transparency_note')}")

    assert meta["width"] > 0, "Missing width"
    assert meta["duration_seconds"] > 0, "Missing duration"
    assert results.get("pdf_available") is True, "PDF not marked available"
    assert results.get("pdf_filename") == "Lecture_Notes_Features_in_Machine_Learning.pdf"
    assert "Sample Lecture Notes PDF" in results.get("transparency_label")

    # Step 5: Test In-Browser Preview Endpoint
    print(f"\n[5] Testing PDF Preview Endpoint: GET {BASE_URL}/lecture-notes/default/preview...")
    prev_resp = requests.get(f"{BASE_URL}/lecture-notes/default/preview")
    assert prev_resp.status_code == 200, f"Preview failed: {prev_resp.status_code}"
    assert "application/pdf" in prev_resp.headers.get("content-type", "")
    assert "inline" in prev_resp.headers.get("content-disposition", "")
    print(f"    HTTP 200 OK | Content-Type: {prev_resp.headers.get('content-type')} | Disposition: {prev_resp.headers.get('content-disposition')}")

    # Also test job-specific preview route
    job_prev = requests.get(f"{BASE_URL}/lecture-notes/job/{job_id}/preview/pdf")
    assert job_prev.status_code == 200
    assert len(job_prev.content) == src_size

    # Step 6: Test PDF Download Endpoint
    print(f"\n[6] Testing PDF Download Endpoint: GET {BASE_URL}/lecture-notes/default/download...")
    dl_resp = requests.get(f"{BASE_URL}/lecture-notes/default/download")
    assert dl_resp.status_code == 200, f"Download failed: {dl_resp.status_code}"
    assert "application/pdf" in dl_resp.headers.get("content-type", "")
    assert "attachment" in dl_resp.headers.get("content-disposition", "")
    assert "Lecture_Notes_Features_in_Machine_Learning.pdf" in dl_resp.headers.get("content-disposition", "")
    
    with open(DOWNLOAD_DEST, "wb") as f:
        f.write(dl_resp.content)
    dl_size = os.path.getsize(DOWNLOAD_DEST)
    dl_hash = md5(DOWNLOAD_DEST)
    print(f"    Saved downloaded PDF to: {DOWNLOAD_DEST}")
    print(f"    Downloaded Size: {dl_size} bytes | MD5: {dl_hash}")
    assert dl_size == src_size, f"Size mismatch! Downloaded: {dl_size}, Source: {src_size}"
    assert dl_hash == src_hash, "MD5 mismatch! Downloaded PDF does not match original Claude PDF."
    print("    MATCH CONFIRMED: Downloaded bytes are 100% identical to the Claude-generated PDF!")

    # Step 7: Inspect PDF Page & Text Contents via pypdf
    print(f"\n[7] Verifying PDF contents via pypdf...")
    reader = pypdf.PdfReader(str(DOWNLOAD_DEST))
    print(f"    Total Pages: {len(reader.pages)}")
    assert len(reader.pages) == 2, f"Expected 2 pages, got {len(reader.pages)}"

    p1_text = reader.pages[0].extract_text()
    p2_text = reader.pages[1].extract_text()
    print(f"    Page 1 Characters: {len(p1_text)}")
    print(f"    Page 2 Characters: {len(p2_text)}")

    assert "Lecture Notes: Features in Machine Learning" in p1_text, "Missing title in page 1"
    assert "1. Summary" in p1_text, "Missing Summary in page 1"
    assert "2. Slide Timeline (extracted text)" in p1_text, "Missing Slide Timeline in page 1"
    assert "3. Key Concepts" in p1_text, "Missing Key Concepts in page 1"
    assert "3.3 One-hot encoding" in p2_text, "Missing One-hot encoding in page 2"
    assert "4. Quick Comparison" in p2_text, "Missing Quick Comparison in page 2"
    assert "5. Key Terms" in p2_text, "Missing Key Terms in page 2"
    assert "6. Self-Check Questions" in p2_text, "Missing Self-Check Questions in page 2"
    print("    Content Verification Passed: All 6 core sections render completely across both pages.")

    # Step 8: Persistence & Browser Refresh Simulation
    print(f"\n[8] Simulating Browser Refresh via GET {BASE_URL}/lecture-notes/latest and job query...")
    latest_resp = requests.get(f"{BASE_URL}/lecture-notes/latest")
    assert latest_resp.status_code == 200
    latest_data = latest_resp.json()
    assert latest_data["job_id"] == job_id
    assert latest_data["metadata"]["filename"] == video_path.name
    print(f"    Latest Job successfully retrieved from SQLite persistence (Job ID: {latest_data['job_id']})")
    print(f"    Results survive refresh and backend queries seamlessly.")

    print("\n" + "=" * 70)
    print("ALL 8 VERIFICATION GATES PASSED WITHOUT WARNING OR ERROR!")
    print("=" * 70)

if __name__ == "__main__":
    run_verification()
