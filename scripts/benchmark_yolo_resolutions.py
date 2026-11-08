import os
import sys
import time
import json
import cv2
import numpy as np

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, REPO_ROOT)

import torch
from ultralytics import YOLO

device = "cuda:0" if torch.cuda.is_available() else "cpu"
print(f"Benchmarking YOLO on: {device}")

# Test image with multiple classroom people
img_path = "data/classroom_heads_dataset/images/ClassVision_Sample_Classroom_Test_Compatible_frame_00000.jpg"
if not os.path.exists(img_path):
    img_path = "data/student_photos/stu_18/frontal.jpg"

img = cv2.imread(img_path)

models_to_test = [
    ("yolo26n-pose", "yolo26n-pose.pt"),
    ("yolo11n-pose", "yolo11n-pose.pt"),
    ("yolo26n", "yolo26n.pt"),
    ("yolov8n", "yolov8n.pt"),
]

resolutions = [640, 512, 416]
results = {}

for name, pt in models_to_test:
    if not os.path.exists(pt) and not os.path.exists(os.path.join("models", pt)):
        print(f"Skipping {pt} (not found)")
        continue
    ckpt = pt if os.path.exists(pt) else os.path.join("models", pt)
    print(f"\n--- Loading {name} ({ckpt}) on {device} ---")
    model = YOLO(ckpt)
    
    # Warmup
    _ = model(img, imgsz=640, device=device, verbose=False)
    
    results[name] = {}
    for res in resolutions:
        times = []
        person_counts = []
        for _ in range(15):
            t0 = time.perf_counter()
            r = model(img, imgsz=res, conf=0.30, device=device, verbose=False)
            dt = (time.perf_counter() - t0) * 1000
            times.append(dt)
            # count person boxes
            boxes = r[0].boxes
            p_cnt = len(boxes) if boxes is not None else 0
            person_counts.append(p_cnt)
            
        avg_ms = np.mean(times[2:]) # discard first 2 warmups
        p95_ms = np.percentile(times[2:], 95)
        median_ms = np.median(times[2:])
        avg_persons = round(float(np.mean(person_counts)), 1)
        fps = 1000.0 / avg_ms
        
        results[name][res] = {
            "avg_ms": round(float(avg_ms), 2),
            "median_ms": round(float(median_ms), 2),
            "p95_ms": round(float(p95_ms), 2),
            "fps": round(float(fps), 1),
            "avg_persons_detected": avg_persons
        }
        print(f"  imgsz={res}: {avg_ms:.2f} ms (median: {median_ms:.2f} ms, p95: {p95_ms:.2f} ms) -> {fps:.1f} FPS | Persons: {avg_persons}")

with open("benchmark_yolo_resolutions.json", "w") as f:
    json.dump({"device": device, "results": results}, f, indent=2)
print("\nSaved benchmark results to benchmark_yolo_resolutions.json")

