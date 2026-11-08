import os
import sys
import hashlib
from pathlib import Path
import cv2
import pandas as pd
from PIL import Image

RAW_DATA_DIR = Path(r"C:\Users\prash\OneDrive\Documents\Desktop\ClassVision_Dataset\raw_data")
OUTPUT_BASE = Path(r"C:\Users\prash\OneDrive\Documents\Desktop\ClassVision_Dataset")

def file_hash(filepath):
    hasher = hashlib.md5()
    with open(filepath, 'rb') as f:
        buf = f.read(65536)
        while len(buf) > 0:
            hasher.update(buf)
            buf = f.read(65536)
    return hasher.hexdigest()

def audit_dataset():
    if not RAW_DATA_DIR.exists():
        print(f"Error: {RAW_DATA_DIR} does not exist.")
        return

    student_folders = [f for f in RAW_DATA_DIR.iterdir() if f.is_dir()]
    print(f"Total student folders found: {len(student_folders)}")

    student_records = []
    file_records = []
    all_hashes = {}
    duplicate_files = []

    for folder in sorted(student_folders):
        folder_name = folder.name
        # Parse name and roll number if possible
        parts = folder_name.rsplit('_', 1)
        if len(parts) == 2:
            student_name, roll_no = parts[0], parts[1]
        else:
            student_name, roll_no = folder_name, "UNKNOWN"

        files = [f for f in folder.iterdir() if f.is_file()]
        image_files = []
        video_files = []
        other_files = []

        for f in files:
            ext = f.suffix.lower()
            if ext in ['.jpg', '.jpeg', '.png', '.webp', '.bmp']:
                image_files.append(f)
            elif ext in ['.mp4', '.avi', '.mov', '.mkv', '.webm']:
                video_files.append(f)
            else:
                other_files.append(f)

        # Audit Images
        valid_images = 0
        corrupted_images = 0
        image_details = []

        for img_path in image_files:
            f_hash = file_hash(img_path)
            if f_hash in all_hashes:
                duplicate_files.append((str(img_path), str(all_hashes[f_hash])))
            else:
                all_hashes[f_hash] = img_path

            is_corrupt = False
            w, h, channels = 0, 0, 0
            try:
                with Image.open(img_path) as img:
                    img.verify()
                # Reopen to get dimensions and check reading
                cv_img = cv2.imread(str(img_path))
                if cv_img is None:
                    is_corrupt = True
                else:
                    h, w, channels = cv_img.shape
            except Exception as e:
                is_corrupt = True

            if is_corrupt:
                corrupted_images += 1
            else:
                valid_images += 1

            image_details.append({
                "student_name": student_name,
                "roll_no": roll_no,
                "folder_name": folder_name,
                "file_name": img_path.name,
                "file_path": str(img_path),
                "file_size_bytes": img_path.stat().st_size,
                "width": w,
                "height": h,
                "channels": channels,
                "is_corrupt": is_corrupt,
                "file_hash": f_hash
            })

        # Audit Videos
        valid_videos = 0
        corrupted_videos = 0
        video_details = []

        for vid_path in video_files:
            f_hash = file_hash(vid_path)
            if f_hash in all_hashes:
                duplicate_files.append((str(vid_path), str(all_hashes[f_hash])))
            else:
                all_hashes[f_hash] = vid_path

            is_corrupt = False
            vw, vh, fps, frame_count, duration = 0, 0, 0.0, 0, 0.0
            try:
                cap = cv2.VideoCapture(str(vid_path))
                if not cap.isOpened():
                    is_corrupt = True
                else:
                    vw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                    vh = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                    fps = float(cap.get(cv2.CAP_PROP_FPS))
                    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                    duration = frame_count / fps if fps > 0 else 0.0
                    ret, frame = cap.read()
                    if not ret or frame is None:
                        is_corrupt = True
                cap.release()
            except Exception as e:
                is_corrupt = True

            if is_corrupt:
                corrupted_videos += 1
            else:
                valid_videos += 1

            video_details.append({
                "student_name": student_name,
                "roll_no": roll_no,
                "folder_name": folder_name,
                "file_name": vid_path.name,
                "file_path": str(vid_path),
                "file_size_bytes": vid_path.stat().st_size,
                "width": vw,
                "height": vh,
                "fps": round(fps, 2),
                "frame_count": frame_count,
                "duration_seconds": round(duration, 2),
                "is_corrupt": is_corrupt,
                "file_hash": f_hash
            })

        has_three_photos = (len(image_files) == 3)
        has_video = (len(video_files) >= 1)

        student_records.append({
            "student_name": student_name,
            "roll_no": roll_no,
            "folder_name": folder_name,
            "total_images": len(image_files),
            "valid_images": valid_images,
            "corrupted_images": corrupted_images,
            "has_three_photos": has_three_photos,
            "total_videos": len(video_files),
            "valid_videos": valid_videos,
            "corrupted_videos": corrupted_videos,
            "has_video": has_video,
            "status": "COMPLETE" if (has_three_photos and has_video and corrupted_images == 0 and corrupted_videos == 0) else "INCOMPLETE"
        })

        file_records.extend(image_details)
        file_records.extend(video_details)

    # Convert to DataFrames
    df_students = pd.DataFrame(student_records)
    df_files = pd.DataFrame(file_records)

    print("\n--- DATASET SUMMARY ---")
    print(f"Total Students: {len(df_students)}")
    print(f"Students with exactly 3 images: {df_students['has_three_photos'].sum()} / {len(df_students)}")
    print(f"Students with at least 1 video: {df_students['has_video'].sum()} / {len(df_students)}")
    print(f"Fully Complete Students: {(df_students['status'] == 'COMPLETE').sum()} / {len(df_students)}")
    print(f"Total Corrupted Images: {df_students['corrupted_images'].sum()}")
    print(f"Total Corrupted Videos: {df_students['corrupted_videos'].sum()}")
    print(f"Identical Duplicates Found: {len(duplicate_files)}")

    # Print any incomplete students
    incomplete = df_students[df_students['status'] != 'COMPLETE']
    if not incomplete.empty:
        print("\n--- INCOMPLETE STUDENTS ---")
        for _, row in incomplete.iterrows():
            print(f"- {row['folder_name']}: Images={row['total_images']} (Valid={row['valid_images']}), Videos={row['total_videos']} (Valid={row['valid_videos']})")

    # Create destination directories
    metadata_dir = OUTPUT_BASE / "metadata"
    reports_dir = OUTPUT_BASE / "reports"
    metadata_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)

    df_students.to_csv(metadata_dir / "student_metadata.csv", index=False)
    df_files.to_csv(metadata_dir / "dataset_quality_report.csv", index=False)
    print(f"\nMetadata CSVs written to {metadata_dir}")

if __name__ == "__main__":
    audit_dataset()

