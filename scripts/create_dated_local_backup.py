import os
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

SOURCE_DIR = Path(r"c:\Users\prash\OneDrive\Documents\Desktop\Tony-Ai-Classroom-Detection")
BACKUP_BASE = Path(r"C:\Users\prash\OneDrive\Documents\Desktop\ClassVision_AI_Backups")

timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
BACKUP_DIR = BACKUP_BASE / f"ClassVision_AI_Backup_{timestamp_str}"

# Top-level directory exclusion list
EXCLUDE_DIRS = {
    ".git",
    ".venv",
    ".venv_cuda",
    "venv",
    "env",
    "ENV",
    "node_modules",
    "dist",
    ".next",
    "build",
    "audit_output",
    "datasets",
    "classvision-ai",
    "backups",
    "ClassVision_Dataset",
    "scratch",
    "screenshots",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
}

# Subdirectory path exclusion patterns
EXCLUDE_SUBDIRS = {
    "student_photos",
    "qr_codes",
    "lecture_pdfs",
    "lecture_uploads",
    "classroom_heads_dataset",
    "classroom_objects",
    "classroom_test",
    "chroma",
    "generated_reports",
    "test_clips",
}

# File name exclusion patterns
EXCLUDE_FILE_NAMES = {
    ".env",
    ".env.local",
    ".env.production",
    "bus.jpg",
    "real_webcam_test.jpg",
}

# File suffix exclusion patterns
EXCLUDE_SUFFIXES = {
    ".db",
    ".sqlite",
    ".sqlite3",
    ".db-wal",
    ".db-shm",
    ".db-journal",
    ".pyc",
    ".pyo",
    ".pyd",
    ".log",
    ".tmp",
}

def should_ignore(path: Path) -> bool:
    name = path.name
    
    # Check top-level / directory exclusion
    if path.is_dir():
        if name in EXCLUDE_DIRS or name in EXCLUDE_SUBDIRS:
            return True
        return False

    # Check file exclusions
    if name in EXCLUDE_FILE_NAMES:
        return True
    
    # Whitelist .env.example
    if name == ".env.example":
        return False
        
    for sfx in EXCLUDE_SUFFIXES:
        if name.endswith(sfx):
            return True

    return False

def copy_directory(src: Path, dst: Path):
    dst.mkdir(parents=True, exist_ok=True)
    file_count = 0
    total_bytes = 0

    for item in src.iterdir():
        if should_ignore(item):
            continue
        
        target = dst / item.name
        if item.is_dir():
            sub_count, sub_bytes = copy_directory(item, target)
            file_count += sub_count
            total_bytes += sub_bytes
        else:
            try:
                shutil.copy2(item, target)
                file_count += 1
                total_bytes += item.stat().st_size
            except Exception as e:
                print(f"Warning: could not copy {item}: {e}")

    return file_count, total_bytes

def main():
    print(f"======================================================================")
    print(f"CLASSVISION AI: CREATING DATED LOCAL PROJECT BACKUP")
    print(f"Source:      {SOURCE_DIR}")
    print(f"Destination: {BACKUP_DIR}")
    print(f"Timestamp:   {timestamp_str}")
    print(f"======================================================================")

    t0 = time.time()
    file_count, total_bytes = copy_directory(SOURCE_DIR, BACKUP_DIR)
    duration = time.time() - t0

    mb_size = total_bytes / (1024 * 1024)

    # Verification checklist
    print(f"\n--- VERIFYING BACKUP INTEGRITY ---")
    essential_paths = [
        BACKUP_DIR / "backend" / "app" / "main.py",
        BACKUP_DIR / "backend" / "app" / "database" / "models.py",
        BACKUP_DIR / "backend" / "app" / "services" / "face_recognition_service.py",
        BACKUP_DIR / "frontend" / "src" / "App.tsx",
        BACKUP_DIR / "frontend" / "package.json",
        BACKUP_DIR / ".env.example",
        BACKUP_DIR / ".gitignore",
        BACKUP_DIR / "models" / "face_recognition" / "w600k_mbf.onnx",
        BACKUP_DIR / "scripts" / "verify_15_face_recognition_scenarios.py",
        BACKUP_DIR / "tests" / "api" / "test_vision_endpoints.py"
    ]

    missing = []
    for p in essential_paths:
        exists = p.exists()
        status = "✓ FOUND" if exists else "✗ MISSING"
        rel = p.relative_to(BACKUP_DIR)
        print(f"[{status}] {rel}")
        if not exists:
            missing.append(str(rel))

    # Sensitive files audit inside backup
    sensitive_audit = [
        BACKUP_DIR / ".env",
        BACKUP_DIR / "classvision_ai.db",
        BACKUP_DIR / "data" / "student_photos",
        BACKUP_DIR / "data" / "qr_codes",
        BACKUP_DIR / "data" / "classroom_heads_dataset",
        BACKUP_DIR / "ClassVision_Dataset",
        BACKUP_DIR / "datasets",
        BACKUP_DIR / "audit_output"
    ]
    print(f"\n--- SENSITIVE DATA & BULK DATASET EXCLUSION AUDIT ---")
    leaked = []
    for sp in sensitive_audit:
        exists = sp.exists()
        status = "✓ SAFELY EXCLUDED" if not exists else "✗ LEAKED"
        rel = sp.name
        print(f"[{status}] {rel}")
        if exists:
            leaked.append(str(sp))

    print(f"\n======================================================================")
    print(f"BACKUP COMPLETE:")
    print(f"  Target Location: {BACKUP_DIR}")
    print(f"  Total Files:     {file_count}")
    print(f"  Total Size:      {mb_size:.2f} MB")
    print(f"  Time Taken:      {duration:.2f} seconds")
    print(f"  Integrity Check: {'100% PASSED' if not missing and not leaked else 'FAILED'}")
    print(f"======================================================================")

    # Save backup report in backup folder
    report_file = BACKUP_DIR / "BACKUP_METADATA.json"
    import json
    metadata = {
        "timestamp": timestamp_str,
        "source": str(SOURCE_DIR),
        "backup_destination": str(BACKUP_DIR),
        "total_files": file_count,
        "size_mb": round(mb_size, 2),
        "duration_seconds": round(duration, 2),
        "sensitive_files_excluded": len(leaked) == 0,
        "essential_files_present": len(missing) == 0
    }
    with open(report_file, "w") as f:
        json.dump(metadata, f, indent=2)

if __name__ == "__main__":
    main()
