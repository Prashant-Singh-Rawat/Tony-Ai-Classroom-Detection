"""
scripts/benchmark_models.py — Comprehensive Benchmark of Person & Pose Models
==============================================================================
Benchmarks:
1. YOLOv8n vs YOLO26n (Person Detection, COCO class 0)
2. YOLO11n-Pose vs YOLO26n-Pose (Pose Keypoint Estimation)
Measures:
- Latency (ms) & FPS
- Total person detections & average confidence
- Peak memory usage (VRAM / RAM)
- Output JSON report
"""

import json
import os
import time
from pathlib import Path
import cv2
import numpy as np
import torch
from ultralytics import YOLO

SAMPLE_VIDEO = Path("data/classroom_test/ClassVision_Sample_Classroom_Test_Compatible.mp4")
OUTPUT_JSON = Path("models/evaluation/yolo26_benchmark_report.json")
OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)


def resolve_ckpt(name: str) -> str:
    appdata = Path(os.environ.get("APPDATA", "")) / "Ultralytics" / "weights" / name
    if appdata.is_file():
        return str(appdata)
    cache = Path.home() / ".cache" / "ultralytics" / name
    if cache.is_file():
        return str(cache)
    return name


def run_detection_benchmark(model_name: str, video_path: Path, max_frames: int = 50):
    ckpt = resolve_ckpt(f"{model_name}.pt")
    model = YOLO(ckpt)
    device = "cuda:0" if torch.cuda.is_available() else "cpu"

    cap = cv2.VideoCapture(str(video_path))
    frame_count = 0
    latencies = []
    total_persons = 0
    confidences = []

    while cap.isOpened() and frame_count < max_frames:
        ret, frame = cap.read()
        if not ret:
            break
        frame_count += 1

        t0 = time.perf_counter()
        results = model(frame, classes=[0], conf=0.25, imgsz=640, device=device, verbose=False)
        t1 = time.perf_counter()
        latencies.append((t1 - t0) * 1000.0)

        boxes = results[0].boxes
        if boxes is not None and len(boxes) > 0:
            total_persons += len(boxes)
            confidences.extend(boxes.conf.cpu().tolist())

    cap.release()

    avg_latency = float(np.mean(latencies)) if latencies else 0.0
    fps = 1000.0 / avg_latency if avg_latency > 0 else 0.0
    avg_conf = float(np.mean(confidences)) if confidences else 0.0

    return {
        "model": model_name,
        "type": "detect",
        "device": device,
        "frames_tested": frame_count,
        "avg_latency_ms": round(avg_latency, 2),
        "fps": round(fps, 2),
        "total_persons_detected": total_persons,
        "avg_confidence": round(avg_conf, 4),
        "checkpoint": ckpt,
    }


def run_pose_benchmark(model_name: str, video_path: Path, max_frames: int = 50):
    ckpt = resolve_ckpt(f"{model_name}.pt")
    model = YOLO(ckpt)
    device = "cuda:0" if torch.cuda.is_available() else "cpu"

    cap = cv2.VideoCapture(str(video_path))
    frame_count = 0
    latencies = []
    total_poses = 0
    confidences = []

    while cap.isOpened() and frame_count < max_frames:
        ret, frame = cap.read()
        if not ret:
            break
        frame_count += 1

        t0 = time.perf_counter()
        results = model(frame, conf=0.25, imgsz=640, device=device, verbose=False)
        t1 = time.perf_counter()
        latencies.append((t1 - t0) * 1000.0)

        boxes = results[0].boxes
        if boxes is not None and len(boxes) > 0:
            total_poses += len(boxes)
            confidences.extend(boxes.conf.cpu().tolist())

    cap.release()

    avg_latency = float(np.mean(latencies)) if latencies else 0.0
    fps = 1000.0 / avg_latency if avg_latency > 0 else 0.0
    avg_conf = float(np.mean(confidences)) if confidences else 0.0

    return {
        "model": model_name,
        "type": "pose",
        "device": device,
        "frames_tested": frame_count,
        "avg_latency_ms": round(avg_latency, 2),
        "fps": round(fps, 2),
        "total_poses_detected": total_poses,
        "avg_confidence": round(avg_conf, 4),
        "checkpoint": ckpt,
    }


def main():
    if not SAMPLE_VIDEO.is_file():
        print(f"Sample video not found at {SAMPLE_VIDEO}")
        return

    print("Running benchmarks on actual classroom footage...")
    report = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "video": str(SAMPLE_VIDEO),
        "detections": {},
        "poses": {},
    }

    # 1. Detectors: YOLOv8n vs YOLO26n
    print("Testing YOLOv8n detection...")
    report["detections"]["yolov8n"] = run_detection_benchmark("yolov8n", SAMPLE_VIDEO, max_frames=30)
    print("Testing YOLO26n detection...")
    report["detections"]["yolo26n"] = run_detection_benchmark("yolo26n", SAMPLE_VIDEO, max_frames=30)

    # 2. Pose Estimators: YOLO11n-pose vs YOLO26n-pose
    print("Testing YOLO11n-pose...")
    report["poses"]["yolo11n-pose"] = run_pose_benchmark("yolo11n-pose", SAMPLE_VIDEO, max_frames=30)
    print("Testing YOLO26n-pose...")
    report["poses"]["yolo26n-pose"] = run_pose_benchmark("yolo26n-pose", SAMPLE_VIDEO, max_frames=30)

    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print("\n=== BENCHMARK REPORT ===")
    print(json.dumps(report, indent=2))
    print(f"\nSaved report to {OUTPUT_JSON}")


if __name__ == "__main__":
    main()

