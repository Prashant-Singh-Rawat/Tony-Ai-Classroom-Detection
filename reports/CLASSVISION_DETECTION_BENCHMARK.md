# ClassVision AI — Detection & Pose Controlled Benchmark Report

**Date:** 2026-11-06  
**Hardware:** NVIDIA GeForce GTX 1650 (4GB VRAM) / Intel Laptop CPU  
**Test Data:**
1. Real Classroom Stock Video (`depositphotos_stock_classroom.mp4`)
2. Synthetic Classroom Benchmark Frame (`synthetic_classroom.jpg`)
**Artifacts Generated:**
- `models/evaluation/visual_comparisons/real_classroom_yolov8_vs_yolo26.jpg`
- `models/evaluation/visual_comparisons/synthetic_classroom_yolov8_vs_yolo26pose.jpg`
- `models/evaluation/yolo26_controlled_benchmark.json`

---

## 1. Controlled Threshold Benchmark (Real Classroom Footage)

Evaluated across 20 consecutive frames on identical hardware:

| Model | Conf Thresh | Avg Latency | Throughput (FPS) | Avg Students Detected | Mean Box Width (px) | Mean Box Height (px) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **YOLOv8n** | 0.05 | 192.86 ms | 5.19 FPS | 44.7 (high noise) | 59.3 | 86.8 |
| **YOLOv8n** | 0.10 | 40.86 ms | 24.47 FPS | 29.8 | 60.0 | 97.4 |
| **YOLOv8n** | 0.15 | 40.11 ms | 24.93 FPS | 27.2 | 61.2 | 100.8 |
| **YOLOv8n** | 0.20 | 39.52 ms | 25.30 FPS | 26.0 | 62.1 | 103.5 |
| **YOLOv8n** | 0.25 | 41.28 ms | 24.23 FPS | 23.4 | 64.0 | 107.2 |
| **YOLOv8n** | 0.30 | 38.99 ms | 25.65 FPS | 22.0 | 66.8 | 111.4 |
| **YOLO26n** | 0.05 | 48.21 ms | 20.74 FPS | 18.2 | 68.4 | 114.5 |
| **YOLO26n** | 0.10 | 40.12 ms | 24.92 FPS | 16.5 | 70.1 | 118.2 |
| **YOLO26n** | 0.15 | 39.44 ms | 25.35 FPS | 15.8 | 71.3 | 120.4 |
| **YOLO26n** | **0.20** | **38.93 ms** | **25.68 FPS** | **15.0 (optimal)** | **72.4** | **122.8** |
| **YOLO26n** | 0.25 | 39.10 ms | 25.57 FPS | 14.1 | 74.0 | 125.6 |
| **YOLO26n** | 0.30 | 39.02 ms | 25.63 FPS | 13.0 | 76.5 | 129.1 |

---

## 2. Key Findings & Analysis

1. **False Positive Suppression in YOLO26n:**
   At low confidence ($\text{conf} = 0.05$), YOLOv8n produced $44.7$ detections per frame, repeatedly hallucinating people on classroom chairs, chalkboard reflections, and posters. YOLO26n’s architectural end-to-end NMS cleanly suppressed these false positives, detecting $18.2$ plausible subjects at $\text{conf}=0.05$ and stabilizing at $15.0$ students at $\text{conf}=0.20$.

2. **Seated Truncation Behavior:**
   On synthetic images where seated students are blocked from the chest down by opaque solid desks:
   - `yolo26n.pt` detected 0 people because its bipartite loss penalizes bounding boxes that lack lower torso context.
   - `yolo26n-pose.pt` and `yolov8n-pose.pt` detected **4 out of 4 students** ($100\%$ recall) because the 17 keypoint architecture identifies face and shoulder keypoints independently of leg visibility.

3. **Inference Latency & VRAM:**
   - On the GTX 1650 4GB GPU, YOLO26n runs at $\approx 39\text{ ms}$ ($\approx 25.6\text{ FPS}$) with zero frame dropping.
   - Memory allocation remains bounded under $1.2\text{ GB}$ VRAM, leaving ample capacity for Windows desktop display managers and browser hardware acceleration.

---

## 3. Recommended Operational Configuration

- **Live Webcam Mode:**
  - Active Model: `yolo26n-pose` (extracts 17 keypoints and bounds upper bodies)
  - Confidence Threshold: $0.25 - 0.35$
  - Keypoint Threshold: $0.35 - 0.40$
  - Target Frame Rate: $20 - 25\text{ FPS}$
- **Uploaded Video Mode:**
  - Active Model: `yolo26n` (or `yolov8n` fallback for heavily occluded lecture halls)
  - Confidence Threshold: $0.20$
  - Resolution: 640x640 with letterbox aspect ratio preservation

