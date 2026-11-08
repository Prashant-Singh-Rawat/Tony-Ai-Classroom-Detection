import os
import cv2
import pandas as pd
from pathlib import Path

BASE_DIR = Path(r"C:\Users\prash\OneDrive\Documents\Desktop\ClassVision_Dataset")
RAW_DATA_DIR = BASE_DIR / "raw_data"
PROCESSED_FRAMES_DIR = BASE_DIR / "processed_data" / "extracted_frames"
METADATA_DIR = BASE_DIR / "metadata"

def extract_frames_from_videos(frame_interval=5):
    PROCESSED_FRAMES_DIR.mkdir(parents=True, exist_ok=True)
    df_students = pd.read_csv(METADATA_DIR / "student_metadata.csv")

    video_annotations = []
    total_extracted = 0

    for _, row in df_students.iterrows():
        anon_id = row["anonymous_id"]
        folder_name = row["folder_name"]
        split = row["split"]
        raw_folder = RAW_DATA_DIR / folder_name

        dest_student_dir = PROCESSED_FRAMES_DIR / anon_id
        dest_student_dir.mkdir(parents=True, exist_ok=True)

        videos = [f for f in raw_folder.iterdir() if f.suffix.lower() in ['.mp4', '.avi', '.mov', '.mkv', '.webm']]
        if not videos:
            continue

        vid_path = videos[0] # primary video
        cap = cv2.VideoCapture(str(vid_path))
        fps = float(cap.get(cv2.CAP_PROP_FPS))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        duration = total_frames / fps if fps > 0 else 0.0

        frame_idx = 0
        extracted_for_stu = 0
        prev_gray = None

        while True:
            ret, frame = cap.read()
            if not ret or frame is None:
                break

            # Sample every frame_interval frames
            if frame_idx % frame_interval == 0:
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                # Check for near identical duplicate frames
                if prev_gray is not None:
                    diff = cv2.absdiff(prev_gray, gray).mean()
                    if diff < 2.0:
                        frame_idx += 1
                        continue
                prev_gray = gray

                timestamp = round(frame_idx / max(1.0, fps), 3)
                frame_filename = f"{anon_id}_f{frame_idx:04d}_t{int(timestamp*1000)}ms.jpg"
                out_path = dest_student_dir / frame_filename
                cv2.imwrite(str(out_path), frame)

                extracted_for_stu += 1
                total_extracted += 1

                video_annotations.append({
                    "anonymous_id": anon_id,
                    "folder_name": folder_name,
                    "split": split,
                    "video_file": vid_path.name,
                    "frame_index": frame_idx,
                    "timestamp_sec": timestamp,
                    "frame_filename": frame_filename,
                    "frame_path": str(out_path),
                    "width": frame.shape[1],
                    "height": frame.shape[0],
                    "head_direction_label": "UNANNOTATED"
                })

            frame_idx += 1

        cap.release()

    df_vid_ann = pd.DataFrame(video_annotations)
    df_vid_ann.to_csv(METADATA_DIR / "video_annotations.csv", index=False)
    print(f"Extracted {total_extracted} unique frames from 49 student videos.")
    print(f"Video annotations saved to {METADATA_DIR / 'video_annotations.csv'}")

if __name__ == "__main__":
    extract_frames_from_videos(frame_interval=5)

