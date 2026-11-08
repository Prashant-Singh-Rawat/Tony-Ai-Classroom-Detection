import cv2
import numpy as np
import pandas as pd
from pathlib import Path
from ultralytics import YOLO

BASE_DIR = Path(r"C:\Users\prash\OneDrive\Documents\Desktop\ClassVision_Dataset")
IMAGES_DIR = BASE_DIR / "processed_data" / "images"
METADATA_DIR = BASE_DIR / "metadata"

def classify_orientations():
    print("Loading YOLOv8n-pose for preliminary orientation estimation...")
    model = YOLO("models/yolov8n-pose.pt")

    ann_csv = METADATA_DIR / "image_annotations.csv"
    if not ann_csv.exists():
        print("Annotations CSV not found!")
        return

    df_ann = pd.read_csv(ann_csv)
    student_groups = df_ann.groupby("anonymous_id")

    updated_records = []

    for anon_id, group in student_groups:
        stu_images = []
        for _, row in group.iterrows():
            img_path = Path(row["processed_path"])
            if not img_path.exists():
                continue

            img = cv2.imread(str(img_path))
            res = model(img, verbose=False)
            if not res or len(res[0].boxes) == 0:
                stu_images.append({
                    "row": row,
                    "yaw_score": 0.0,
                    "confidence": 0.0,
                    "has_kpts": False
                })
                continue

            kpts = res[0].keypoints[0].data[0].cpu().numpy()
            nose, leye, reye, lear, rear = kpts[0], kpts[1], kpts[2], kpts[3], kpts[4]

            # In image space: Left eye is on the right side of image from camera view,
            # Right eye is on the left side of image from camera view.
            # Person turning their RIGHT: their right ear is visible, nose moves towards image right.
            # Person turning their LEFT: their left ear is visible, nose moves towards image left.
            ear_diff = lear[2] - rear[2]
            eye_diff = (leye[0] - nose[0]) - (nose[0] - reye[0]) if (leye[2] > 0.3 and reye[2] > 0.3) else 0

            # Composite yaw score:
            # Positive -> student facing LEFT (camera sees their left profile)
            # Negative -> student facing RIGHT (camera sees their right profile)
            # Close to 0 -> student facing FRONT (both ears visible)
            yaw_score = ear_diff * 1.5 + (eye_diff / 100.0)

            stu_images.append({
                "row": row,
                "yaw_score": yaw_score,
                "lear_conf": float(lear[2]),
                "rear_conf": float(rear[2]),
                "has_kpts": True
            })

        # Sort the 3 photos by yaw_score:
        # Lowest score -> RIGHT
        # Middle score -> FRONT
        # Highest score -> LEFT
        if len(stu_images) == 3:
            stu_images.sort(key=lambda x: x["yaw_score"])
            stu_images[0]["assigned_view"] = "RIGHT"
            stu_images[1]["assigned_view"] = "FRONT"
            stu_images[2]["assigned_view"] = "LEFT"
        else:
            for item in stu_images:
                item["assigned_view"] = "FRONT"

        for item in stu_images:
            r = item["row"].to_dict()
            r["orientation_label"] = item["assigned_view"]
            r["estimated_yaw_score"] = round(item["yaw_score"], 3)
            updated_records.append(r)

    df_updated = pd.DataFrame(updated_records)
    df_updated.to_csv(METADATA_DIR / "image_annotations.csv", index=False)
    print(f"Successfully annotated {len(df_updated)} images.")
    print("Orientation distribution:")
    print(df_updated["orientation_label"].value_counts())

if __name__ == "__main__":
    classify_orientations()

