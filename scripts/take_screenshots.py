import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
screenshots_dir = REPO_ROOT / "docs" / "screenshots"
screenshots_dir.mkdir(parents=True, exist_ok=True)

out1 = screenshots_dir / "01_lecture_notes_results_page.png"
out2 = screenshots_dir / "02_lecture_notes_upload_page.png"

edge_path = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

url1 = "http://127.0.0.1:5174/lecture-notes?jobId=job_ln_46c9597da054"
url2 = "http://127.0.0.1:5174/lecture-notes"

cmd1 = [
    edge_path,
    "--headless",
    "--disable-gpu",
    f"--screenshot={out1}",
    "--window-size=1280,1024",
    url1
]

cmd2 = [
    edge_path,
    "--headless",
    "--disable-gpu",
    f"--screenshot={out2}",
    "--window-size=1280,1024",
    url2
]

print("Capturing results page...")
subprocess.run(cmd1, capture_output=True)
print("Results screenshot created:", out1.exists(), out1.stat().st_size if out1.exists() else 0)

print("Capturing upload page...")
subprocess.run(cmd2, capture_output=True)
print("Upload screenshot created:", out2.exists(), out2.stat().st_size if out2.exists() else 0)

