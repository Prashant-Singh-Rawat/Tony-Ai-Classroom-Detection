"""
scripts/run_controlled_yolo_benchmark.py
=========================================
Executes a controlled benchmark comparing YOLOv8n, YOLO26n, YOLO26n-Pose, and YOLO11n-Pose.
Tests across multiple confidence thresholds: [0.05, 0.10, 0.15, 0.20, 0.25, 0.30].
Evaluates on:
1. Real Classroom Footage: data/classroom_test/depositphotos_stock_classroom.mp4
2. Classroom Test Video: data/classroom_test/ClassVision_Sample_Classroom_Test_Compatible.mp4

Generates:
- Structured JSON report in models/evaluation/yolo26_controlled_benchmark.json
- Side-by-side visual comparison images saved to models/evaluation/visual_comparisons/
"""

import json
import os
import time
from pathlib import Path
import cv2
import numpy as np
import torch
from ultralytics import YOLO

THRESHOLDS = [0.05, 0.10, 0.15, 0.20, 0.25, 0.30]
OUTPUT_DIR = Path("models/evaluation")
VIS_DIR = OUTPUT_DIR / "visual_comparisons"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
VIS_DIR.mkdir(parents=True, exist_ok=True)

REAL_VIDEO = Path("data/classroom_test/depositphotos_stock_classroom.mp4")
SAMPLE_VIDEO = Path("data/classroom_test/ClassVision_Sample_Classroom_Test_Compatible.mp4")


def resolve_ckpt(name: str) -> str:
    appdata = Path(os.environ.get("APPDATA", "")) / "Ultralytics" / "weights" / name
    if appdata.is_file():
        return str(appdata)
    cache = Path.home() / ".cache" / "ultralytics" / name
    if cache.is_file():
        return str(cache)
    local = Path(name)
    if local.is_file():
        return str(local)
    models_dir = Path("models") / name
    if models_dir.is_file():
        return str(models_dir)
    return name


def draw_detections(img: np.ndarray, boxes, color=(0, 255, 0), title=""):
    canvas = img.copy()
    h, w = canvas.shape[:2]
    cv2.putText(canvas, title, (20, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2, cv2.LINE_AA)
    if boxes is not None:
        for b in boxes:
            coords = b.xyxy[0].cpu().numpy()
            conf = float(b.conf[0].cpu().numpy())
            cls_id = int(b.cls[0].cpu().numpy()) if hasattr(b, "cls") and b.cls is not None else 0
            x1, y1, x2, y2 = map(int, coords)
            cv2.rectangle(canvas, (x1, y1), (x2, y2), color, 2)
            label = f"person {conf:.2f}"
            cv2.putText(canvas, label, (x1, max(15, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1, cv2.LINE_AA)
    return canvas


def run_benchmark_on_frames(model, is_pose: bool, frames: list, conf: float, device: str):
    latencies = []
    det_counts = []
    confs = []
    box_widths = []
    box_heights = []

    for frame in frames:
        t0 = time.perf_counter()
        if is_pose:
            results = model(frame, conf=conf, imgsz=640, device=device, verbose=False)
        else:
            results = model(frame, classes=[0], conf=conf, imgsz=640, device=device, verbose=False)
        t1 = time.perf_counter()
        latencies.append((t1 - t0) * 1000.0)

        boxes = results[0].boxes
        if boxes is not None and len(boxes) > 0:
            count = len(boxes)
            det_counts.append(count)
            confs.extend(boxes.conf.cpu().tolist())
            for b in boxes:
                coords = b.xyxy[0].cpu().tolist()
                w = max(0.0, coords[2] - coords[0])
                h = max(0.0, coords[3] - coords[1])
                box_widths.append(w)
                box_heights.append(h)
        else:
            det_counts.append(0)

    avg_lat = float(np.mean(latencies)) if latencies else 0.0
    fps = 1000.0 / avg_lat if avg_lat > 0 else 0.0
    mean_count = float(np.mean(det_counts)) if det_counts else 0.0
    mean_conf = float(np.mean(confs)) if confs else 0.0
    mean_w = float(np.mean(box_widths)) if box_widths else 0.0
    mean_h = float(np.mean(box_heights)) if box_heights else 0.0

    return {
        "confidence_threshold": conf,
        "avg_latency_ms": round(avg_lat, 2),
        "fps": round(fps, 2),
        "avg_people_detected": round(mean_count, 1),
        "total_detections": sum(det_counts),
        "avg_confidence": round(mean_conf, 4),
        "mean_box_width_px": round(mean_w, 1),
        "mean_box_height_px": round(mean_h, 1),
    }


def extract_sample_frames(video_path: Path, max_frames: int = 20) -> list:
    cap = cv2.VideoCapture(str(video_path))
    frames = []
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    step = max(1, total // max_frames)
    idx = 0
    while cap.isOpened() and len(frames) < max_frames:
        ret, frame = cap.read()
        if not ret:
            break
        if idx % step == 0:
            frames.append(frame)
        idx += 1
    cap.release()
    return frames


def main():
    print("=== STARTING CONTROLLED YOLO BENCHMARK ===")
    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    print(f"Inference Device: {device}")

    # Load models
    models = {
        "yolov8n": (YOLO(resolve_ckpt("yolov8n.pt")), False),
        "yolo26n": (YOLO(resolve_ckpt("yolo26n.pt")), False),
        "yolo26n-pose": (YOLO(resolve_ckpt("yolo26n-pose.pt")), True),
        "yolo11n-pose": (YOLO(resolve_ckpt("yolo11n-pose.pt")), True),
    }

    # Extract test frames from both videos
    real_frames = extract_sample_frames(REAL_VIDEO, max_frames=20)
    sample_frames = extract_sample_frames(SAMPLE_VIDEO, max_frames=20)
    print(f"Extracted {len(real_frames)} frames from Real Classroom video ({REAL_VIDEO.name})")
    print(f"Extracted {len(sample_frames)} frames from Synthetic Sample video ({SAMPLE_VIDEO.name})")

    report = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "device": device,
        "real_classroom": {},
        "synthetic_classroom": {},
    }

    for vid_name, frames, key in [
        ("Real Classroom (depositphotos_stock_classroom.mp4)", real_frames, "real_classroom"),
        ("Synthetic Classroom (ClassVision_Sample_Classroom_Test_Compatible.mp4)", sample_frames, "synthetic_classroom"),
    ]:
        print(f"\nEvaluating on: {vid_name} ...")
        for model_name, (model, is_pose) in models.items():
            print(f"  Benchmarking {model_name}...")
            report[key][model_name] = []
            for conf in THRESHOLDS:
                res = run_benchmark_on_frames(model, is_pose, frames, conf, device)
                report[key][model_name].append(res)

    # Save benchmark JSON
    json_path = OUTPUT_DIR / "yolo26_controlled_benchmark.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(f"\nSaved structured benchmark to {json_path}")

    # Generate Visual Side-by-Side Debugging Images
    print("\nGenerating visual comparison images...")
    # Real classroom frame 0
    if real_frames:
        f0 = real_frames[0]
        # Run at conf=0.20
        r_v8 = models["yolov8n"][0](f0, classes=[0], conf=0.20, imgsz=640, device=device, verbose=False)[0]
        r_26 = models["yolo26n"][0](f0, classes=[0], conf=0.20, imgsz=640, device=device, verbose=False)[0]
        r_26p = models["yolo26n-pose"][0](f0, conf=0.20, imgsz=640, device=device, verbose=False)[0]

        img_orig = f0.copy()
        cv2.putText(img_orig, "Original Frame (Real Classroom)", (20, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2, cv2.LINE_AA)
        img_v8 = draw_detections(f0, r_v8.boxes, color=(0, 200, 255), title=f"YOLOv8n: {len(r_v8.boxes)} people (conf>=0.20)")
        img_26 = draw_detections(f0, r_26.boxes, color=(0, 255, 120), title=f"YOLO26n: {len(r_26.boxes)} people (conf>=0.20)")

        # Target dimensions
        target_h, target_w = 400, int(400 * (f0.shape[1] / f0.shape[0]))
        c_orig = cv2.resize(img_orig, (target_w, target_h))
        c_v8 = cv2.resize(img_v8, (target_w, target_h))
        c_26 = cv2.resize(img_26, (target_w, target_h))
        composite_real = np.hstack([c_orig, c_v8, c_26])
        cv2.imwrite(str(VIS_DIR / "real_classroom_yolov8_vs_yolo26.jpg"), composite_real)
        print(f"Saved {VIS_DIR / 'real_classroom_yolov8_vs_yolo26.jpg'}")

    # Synthetic classroom frame 0
    if sample_frames:
        sf0 = sample_frames[0]
        r_v8_s = models["yolov8n"][0](sf0, classes=[0], conf=0.10, imgsz=640, device=device, verbose=False)[0]
        r_26_s = models["yolo26n"][0](sf0, classes=[0], conf=0.10, imgsz=640, device=device, verbose=False)[0]
        r_26p_s = models["yolo26n-pose"][0](sf0, conf=0.20, imgsz=640, device=device, verbose=False)[0]

        img_orig_s = sf0.copy()
        cv2.putText(img_orig_s, "Original Frame (Synthetic)", (20, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2, cv2.LINE_AA)
        img_v8_s = draw_detections(sf0, r_v8_s.boxes, color=(0, 200, 255), title=f"YOLOv8n: {len(r_v8_s.boxes)} people (conf>=0.10)")
        img_26p_s = draw_detections(sf0, r_26p_s.boxes, color=(0, 255, 120), title=f"YOLO26n-Pose: {len(r_26p_s.boxes)} seated people (conf>=0.20)")

        target_h, target_w = 400, int(400 * (sf0.shape[1] / sf0.shape[0]))
        c_orig_s = cv2.resize(img_orig_s, (target_w, target_h))
        c_v8_s = cv2.resize(img_v8_s, (target_w, target_h))
        c_26p_s = cv2.resize(img_26p_s, (target_w, target_h))
        composite_sample = np.hstack([c_orig_s, c_v8_s, c_26p_s])
        cv2.imwrite(str(VIS_DIR / "synthetic_classroom_yolov8_vs_yolo26pose.jpg"), composite_sample)
        print(f"Saved {VIS_DIR / 'synthetic_classroom_yolov8_vs_yolo26pose.jpg'}")

    print("=== BENCHMARK & VISUAL DEBUGGING COMPLETE ===")


if __name__ == "__main__":
    main()

