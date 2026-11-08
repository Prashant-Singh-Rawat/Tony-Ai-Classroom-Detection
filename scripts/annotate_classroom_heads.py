r"""
scripts/annotate_classroom_heads.py — Head Bounding Box Derivation from Pose Keypoints
======================================================================================
Derives anonymous head bounding boxes from anatomical upper-body keypoints
(nose, eyes, ears, shoulders) on classroom video frames.
Strictly privacy-preserving: stores only spatial coordinates [class_id, cx, cy, w, h] in YOLO format.
Zero biometrics, zero facial embeddings, zero personal identifiers.
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Tuple
import cv2
import numpy as np

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def extract_head_box_from_keypoints(
    kpts: np.ndarray,
    img_w: int,
    img_h: int,
    min_kpt_conf: float = 0.25,
) -> Tuple[float, float, float, float] | None:
    """
    Derives head bounding box (center_x, center_y, width, height) normalized [0, 1]
    from upper body keypoints (indices 0:5 = nose, eyes, ears; 5:7 = shoulders).
    """
    head_kpts = []
    # 0: nose, 1: left_eye, 2: right_eye, 3: left_ear, 4: right_ear
    for i in range(min(5, len(kpts))):
        pt = kpts[i]
        if len(pt) >= 3 and pt[2] >= min_kpt_conf:
            head_kpts.append((pt[0], pt[1]))

    # Shoulders
    left_shoulder = kpts[5] if len(kpts) > 5 and kpts[5][2] >= min_kpt_conf else None
    right_shoulder = kpts[6] if len(kpts) > 6 and kpts[6][2] >= min_kpt_conf else None

    if len(head_kpts) >= 2:
        xs = [p[0] for p in head_kpts]
        ys = [p[1] for p in head_kpts]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)

        head_w = max(max_x - min_x, 24.0)
        head_h = max(max_y - min_y, 24.0)

        # Padding to enclose entire head and hair
        pad_x = head_w * 0.45
        pad_y = head_h * 0.65

        x1 = max(0.0, min_x - pad_x)
        y1 = max(0.0, min_y - pad_y * 1.2)  # Extra padding on top for hair
        x2 = min(float(img_w), max_x + pad_x)
        x2_shoulder = max(left_shoulder[0], right_shoulder[0]) if (left_shoulder is not None and right_shoulder is not None) else x2
        y2 = min(float(img_h), max_y + pad_y)

        box_w = x2 - x1
        box_h = y2 - y1
        cx = (x1 + x2) / (2.0 * img_w)
        cy = (y1 + y2) / (2.0 * img_h)
        nw = box_w / img_w
        nh = box_h / img_h
        return cx, cy, nw, nh

    elif left_shoulder is not None and right_shoulder is not None:
        # Fallback: estimate head above shoulder midpoint
        sh_cx = (left_shoulder[0] + right_shoulder[0]) / 2.0
        sh_cy = (left_shoulder[1] + right_shoulder[1]) / 2.0
        sh_dist = abs(left_shoulder[0] - right_shoulder[0])
        head_size = max(sh_dist * 0.55, 28.0)

        cx = sh_cx / img_w
        cy = max(0.0, sh_cy - head_size * 0.75) / img_h
        nw = head_size / img_w
        nh = (head_size * 1.2) / img_h
        return cx, cy, nw, nh

    return None


def annotate_frames_from_video(
    video_path: str | Path,
    output_dir: str | Path,
    sample_stride: int = 15,
    max_frames: int = 40,
) -> int:
    """Extracts frames and generates YOLO head annotations using YOLO26n-pose / YOLOv8n-pose."""
    from ultralytics import YOLO

    video_path = Path(video_path)
    output_dir = Path(output_dir)
    images_dir = output_dir / "images"
    labels_dir = output_dir / "labels"
    images_dir.mkdir(parents=True, exist_ok=True)
    labels_dir.mkdir(parents=True, exist_ok=True)

    model_path = Path("models/checkpoints/yolo26n-pose.pt")
    if not model_path.exists():
        model_path = Path("models/checkpoints/yolov8n-pose.pt")
    if not model_path.exists():
        model_path = Path("yolov8n-pose.pt")

    logger.info("Loading pose model for head annotation: %s", model_path)
    model = YOLO(str(model_path))

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        logger.error("Failed to open video: %s", video_path)
        return 0

    frame_idx = 0
    saved_count = 0

    while True:
        ret, frame = cap.read()
        if not ret or saved_count >= max_frames:
            break

        if frame_idx % sample_stride == 0:
            h, w = frame.shape[:2]
            results = model(frame, conf=0.25, verbose=False)

            head_boxes = []
            if results and len(results) > 0 and results[0].keypoints is not None:
                kpts_data = results[0].keypoints.data.cpu().numpy()
                for kpts in kpts_data:
                    box = extract_head_box_from_keypoints(kpts, w, h)
                    if box:
                        head_boxes.append(box)

            if head_boxes:
                base_name = f"{video_path.stem}_frame_{frame_idx:05d}"
                img_file = images_dir / f"{base_name}.jpg"
                lbl_file = labels_dir / f"{base_name}.txt"

                cv2.imwrite(str(img_file), frame)
                with open(lbl_file, "w", encoding="utf-8") as lf:
                    for cx, cy, nw, nh in head_boxes:
                        lf.write(f"0 {cx:.6f} {cy:.6f} {nw:.6f} {nh:.6f}\n")
                saved_count += 1

        frame_idx += 1

    cap.release()
    logger.info("Extracted and annotated %d frames with head bounding boxes in %s", saved_count, output_dir)
    return saved_count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Derive YOLO head annotations from classroom footage")
    parser.add_argument("--video", default="data/sample_classroom.mp4", help="Path to input video")
    parser.add_argument("--output", default="data/classroom_heads_dataset", help="Output directory")
    parser.add_argument("--stride", type=int, default=10, help="Frame sample stride")
    parser.add_argument("--max_frames", type=int, default=30, help="Maximum frames to sample")
    args = parser.parse_args()

    v_path = Path(args.video)
    if not v_path.exists():
        stock_videos = list(Path(".").glob("**/*.mp4"))
        if stock_videos:
            v_path = stock_videos[0]
            logger.info("Using detected stock classroom video: %s", v_path)

    if v_path.exists():
        annotate_frames_from_video(v_path, args.output, args.stride, args.max_frames)
    else:
        logger.warning("No video available at %s", args.video)

