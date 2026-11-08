import os
import shutil
from pathlib import Path
import pandas as pd
import numpy as np

RAW_DATA_DIR = Path(r"C:\Users\prash\OneDrive\Documents\Desktop\ClassVision_Dataset\raw_data")
BASE_DIR = Path(r"C:\Users\prash\OneDrive\Documents\Desktop\ClassVision_Dataset")

def organize_dataset():
    # 1. Create directory structure
    processed_dir = BASE_DIR / "processed_data"
    proc_images_dir = processed_dir / "images"
    proc_frames_dir = processed_dir / "extracted_frames"
    proc_ann_dir = processed_dir / "annotations"

    metadata_dir = BASE_DIR / "metadata"
    train_dir = BASE_DIR / "train"
    val_dir = BASE_DIR / "validation"
    test_dir = BASE_DIR / "test"
    reports_dir = BASE_DIR / "reports"

    for d in [proc_images_dir, proc_frames_dir, proc_ann_dir, metadata_dir, train_dir, val_dir, test_dir, reports_dir]:
        d.mkdir(parents=True, exist_ok=True)

    # 2. Read student metadata
    meta_csv = metadata_dir / "student_metadata.csv"
    if not meta_csv.exists():
        print(f"Error: {meta_csv} not found.")
        return

    df_students = pd.read_csv(meta_csv)
    # Sort deterministically
    df_students = df_students.sort_values(by=["folder_name"]).reset_index(drop=True)

    # Assign Anonymous IDs: anon_stu_001 to anon_stu_049
    df_students["anonymous_id"] = [f"anon_stu_{i+1:03d}" for i in range(len(df_students))]

    # 3. Deterministic train/val/test split by student (70% train, 15% val, 15% test)
    # 49 students: 35 train (~71%), 7 val (~14%), 7 test (~14%)
    np.random.seed(42)
    shuffled_indices = np.random.permutation(len(df_students))
    train_idx = shuffled_indices[:35]
    val_idx = shuffled_indices[35:42]
    test_idx = shuffled_indices[42:]

    df_students["split"] = ""
    df_students.loc[train_idx, "split"] = "train"
    df_students.loc[val_idx, "split"] = "validation"
    df_students.loc[test_idx, "split"] = "test"

    print("Split breakdown:")
    print(df_students["split"].value_counts())

    # Save updated student metadata with anonymous ID and split
    df_students.to_csv(metadata_dir / "student_metadata.csv", index=False)

    # 4. Copy and organize photos under processed_data/images/<anon_id>/
    image_ann_records = []
    for _, row in df_students.iterrows():
        anon_id = row["anonymous_id"]
        folder_name = row["folder_name"]
        raw_folder = RAW_DATA_DIR / folder_name

        dest_folder = proc_images_dir / anon_id
        dest_folder.mkdir(parents=True, exist_ok=True)

        images = [f for f in raw_folder.iterdir() if f.suffix.lower() in ['.jpg', '.jpeg', '.png', '.webp', '.bmp']]
        images = sorted(images, key=lambda x: x.name)

        for img_idx, img_path in enumerate(images):
            # Target filename: anon_stu_001_raw_01.jpg
            target_name = f"{anon_id}_raw_{img_idx+1:02d}{img_path.suffix.lower()}"
            target_path = dest_folder / target_name
            if not target_path.exists():
                shutil.copy2(img_path, target_path)

            image_ann_records.append({
                "anonymous_id": anon_id,
                "folder_name": folder_name,
                "raw_file_name": img_path.name,
                "processed_file_name": target_name,
                "processed_path": str(target_path),
                "split": row["split"],
                "orientation_label": "UNVERIFIED" # Will be verified in Phase 3
            })

    df_img_ann = pd.DataFrame(image_ann_records)
    df_img_ann.to_csv(metadata_dir / "image_annotations.csv", index=False)
    print(f"Organized {len(df_img_ann)} images into {proc_images_dir}")

if __name__ == "__main__":
    organize_dataset()

