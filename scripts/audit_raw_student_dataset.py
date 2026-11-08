r"""
scripts/audit_raw_student_dataset.py
====================================
Performs a rigorous, non-destructive audit of:
C:\Users\prash\OneDrive\Documents\Desktop\ClassVision_Dataset\raw_data

Checks:
- Student folders (names, roll numbers)
- Photographs per student (count, image dimensions, corruptions, duplicate hashes)
- Videos per student (count, duration, fps, resolution, readability)
- Outputs detailed report structure
"""

import hashlib
import json
import os
from pathlib import Path
import cv2
from PIL import Image

DATASET_ROOT = Path(r"C:\Users\prash\OneDrive\Documents\Desktop\ClassVision_Dataset\raw_data")
OUTPUT_REPORT = Path("reports/dataset_audit_raw.json")
OUTPUT_REPORT.parent.mkdir(parents=True, exist_ok=True)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def audit():
    if not DATASET_ROOT.exists():
        print(f"Error: {DATASET_ROOT} does not exist.")
        return

    folders = sorted([f for f in DATASET_ROOT.iterdir() if f.is_dir()])
    print(f"Found {len(folders)} student directories in {DATASET_ROOT}")

    results = {
        "dataset_root": str(DATASET_ROOT),
        "total_folders": len(folders),
        "students": [],
        "summary": {
            "total_images": 0,
            "valid_images": 0,
            "corrupt_images": 0,
            "total_videos": 0,
            "valid_videos": 0,
            "corrupt_videos": 0,
            "students_with_3_photos": 0,
            "students_with_1_video": 0,
            "duplicate_image_hashes": 0,
        }
    }

    seen_hashes = {}
    duplicate_hashes = []

    for folder in folders:
        name_parts = folder.name.rsplit("_", 1)
        name = name_parts[0] if len(name_parts) > 1 else folder.name
        roll = name_parts[1] if len(name_parts) > 1 else "Unknown"

        student_info = {
            "folder_name": folder.name,
            "parsed_name": name,
            "parsed_roll": roll,
            "images": [],
            "videos": [],
            "status": "VALID",
        }

        # Check files
        files = list(folder.iterdir())
        images = [f for f in files if f.suffix.lower() in [".jpg", ".jpeg", ".png", ".webp"]]
        videos = [f for f in files if f.suffix.lower() in [".mp4", ".avi", ".mov", ".mkv"]]

        results["summary"]["total_images"] += len(images)
        results["summary"]["total_videos"] += len(videos)

        if len(images) == 3:
            results["summary"]["students_with_3_photos"] += 1
        if len(videos) == 1:
            results["summary"]["students_with_1_video"] += 1

        for img_p in images:
            img_data = {"filename": img_p.name, "size_bytes": img_p.stat().st_size}
            try:
                with Image.open(img_p) as pil_img:
                    w, h = pil_img.size
                    fmt = pil_img.format
                    img_data.update({"width": w, "height": h, "format": fmt, "is_valid": True})
                    results["summary"]["valid_images"] += 1
            except Exception as e:
                img_data.update({"is_valid": False, "error": str(e)})
                results["summary"]["corrupt_images"] += 1
                student_info["status"] = "CORRUPT_IMAGE"

            # Check hash
            h_val = sha256_file(img_p)
            img_data["sha256"] = h_val
            if h_val in seen_hashes:
                duplicate_hashes.append((str(img_p), seen_hashes[h_val]))
            else:
                seen_hashes[h_val] = str(img_p)

            student_info["images"].append(img_data)

        for vid_p in videos:
            vid_data = {"filename": vid_p.name, "size_bytes": vid_p.stat().st_size}
            try:
                cap = cv2.VideoCapture(str(vid_p))
                if not cap.isOpened():
                    vid_data["is_valid"] = False
                    vid_data["error"] = "Cannot open with cv2.VideoCapture"
                    results["summary"]["corrupt_videos"] += 1
                    student_info["status"] = "CORRUPT_VIDEO"
                else:
                    frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                    fps = cap.get(cv2.CAP_PROP_FPS)
                    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                    duration_s = round(frames / fps, 2) if fps > 0 else 0.0
                    vid_data.update({
                        "is_valid": True,
                        "frame_count": frames,
                        "fps": round(fps, 2),
                        "width": w,
                        "height": h,
                        "duration_seconds": duration_s,
                    })
                    results["summary"]["valid_videos"] += 1
                cap.release()
            except Exception as e:
                vid_data["is_valid"] = False
                vid_data["error"] = str(e)
                results["summary"]["corrupt_videos"] += 1

            student_info["videos"].append(vid_data)

        results["students"].append(student_info)

    results["summary"]["duplicate_image_hashes"] = len(duplicate_hashes)
    results["duplicate_files"] = duplicate_hashes

    with open(OUTPUT_REPORT, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    print(f"\nAudit complete! Saved summary to {OUTPUT_REPORT}")
    print(f"Total students audited: {len(results['students'])}")
    print(f"Total images: {results['summary']['total_images']} (Valid: {results['summary']['valid_images']}, Corrupt: {results['summary']['corrupt_images']})")
    print(f"Total videos: {results['summary']['total_videos']} (Valid: {results['summary']['valid_videos']}, Corrupt: {results['summary']['corrupt_videos']})")
    print(f"Students with exactly 3 photos: {results['summary']['students_with_3_photos']}/{len(folders)}")
    print(f"Students with exactly 1 video: {results['summary']['students_with_1_video']}/{len(folders)}")
    print(f"Duplicate image hashes found: {len(duplicate_hashes)}")


if __name__ == "__main__":
    audit()
