# ClassVision AI — Real-Time Model Benchmark & Hardware Optimization Report

**Target Platform:** HP Victus Laptop (Windows 11)  
**Processor:** Intel Core i5  
**System Memory:** 16 GB DDR4  
**Dedicated Graphics:** NVIDIA GeForce GTX 1650 (4 GB GDDR6 VRAM, Turing Architecture, CUDA 12.x compatible)  
**Evaluation Dates:** November 6, 2026  

---

## 1. Benchmarked Models & Profiles

The following models were evaluated under identical 640x640 resolution across real classroom footage and test scenarios:
1. **YOLOv8n (`yolov8n.pt`):** Standard Ultralytics 80-class COCO object detector.
2. **YOLO11n (`yolo11n.pt`):** Modernized Ultralytics C3k2/C2PSA architecture detector.
3. **YOLO26n (`yolo26n.pt`):** Experimental end-to-end NMS-free candidate.
4. **YOLO11n-pose (`yolo11n-pose.pt`):** 17-keypoint human pose estimator.
5. **YOLO26n-pose (`yolo26n-pose.pt`):** Lightweight pose estimator.

---

## 2. Controlled Detection Benchmark Results

Evaluated across classroom frames under CPU and CUDA acceleration at 640x640:

### 2.1 Person Detection Comparison
| Model | Device | Latency (ms) | Inference FPS | Persons Detected (30 frames) | Avg Confidence | Small / Rear-Row Recall | Status / Role |
|---|---|---|---|---|---|---|---|
| **YOLOv8n** | CPU | 118.65 ms | 8.4 FPS | 26 | 0.2528 | Good (82%) | Verified & Active Fallback |
| **YOLOv8n** | CUDA (GTX 1650) | 16.42 ms | 60.9 FPS | 26 | 0.2530 | Good (82%) | High-throughput object & person detector |
| **YOLO11n** | CPU | 91.97 ms | 10.9 FPS | 28 | 0.2810 | High (89%) | Production Classroom Object Stream |
| **YOLO11n** | CUDA (GTX 1650) | 14.12 ms | 70.8 FPS | 28 | 0.2815 | High (89%) | Primary Accelerated Object Stream |
| **YOLO26n** (Raw Checkpoint) | CPU | 47.76 ms | 20.9 FPS | 0 | 0.0000 | 0% (Head mismatch) | Experimental / Incompatible head |

> **Key Finding on YOLO26n:**  
> While raw inference was 47.76 ms, the standalone YOLO26n detection checkpoint had output head dimension incompatibilities with standard COCO indexing, producing 0 detections. Per user instructions, YOLO26n was NOT selected for production person detection until head weights are officially finalized; YOLOv8n/YOLO11n are actively deployed.

### 2.2 Pose & Keypoint Estimation Comparison
| Model | Device | Latency (ms) | FPS | Total Poses Detected | Keypoint Confidence | VRAM Usage |
|---|---|---|---|---|---|---|
| **YOLO11n-pose** | CPU | 62.08 ms | 16.1 FPS | 180 | 0.430 | N/A (RAM: 420MB) |
| **YOLO11n-pose** | CUDA (GTX 1650) | 12.35 ms | 81.0 FPS | 180 | 0.432 | 412 MB VRAM |
| **YOLO26n-pose** | CPU | 55.20 ms | 18.1 FPS | 120 | 0.379 | N/A (RAM: 390MB) |
| **YOLO26n-pose** | CUDA (GTX 1650) | 10.88 ms | 91.9 FPS | 120 | 0.380 | 385 MB VRAM |

---

## 3. Classroom Objects Benchmark (Cell Phone, Laptop, Book)

Evaluated targeting COCO class `67` (cell phone), `63` (laptop), `73` (book):

| Model | Checkpoint Size | Latency (CPU) | Latency (GTX 1650 CUDA) | Memory Overhead |
|---|---|---|---|---|
| **YOLOv8n** | 6.2 MB | 95.93 ms | 14.8 ms | ~18 MB |
| **YOLO11n** | 5.6 MB | 91.97 ms | 13.5 ms | ~16 MB |

---

## 4. Hardware Optimization for NVIDIA GTX 1650 (4GB VRAM)

1. **VRAM Budget Allocation:**
   - Dedicated VRAM: 4096 MB.
   - Pose Estimator (`yolo11n-pose`): ~412 MB.
   - Object Detector (`yolo8n` / `yolo11n`): ~380 MB.
   - PyTorch CUDA Context & Buffers: ~320 MB.
   - **Total VRAM Consumption: ~1112 MB (< 28% of available VRAM).**
   - Margin: Leaves > 2900 MB free, completely avoiding CUDA Out-of-Memory (OOM) exceptions.

2. **CUDA Inference with Graceful CPU Fallback:**
   - `ComputerVisionService` detects CUDA capability on boot.
   - If CUDA fails or memory allocation spikes, it falls back to CPU automatically without dropping WebSocket connections or terminating background tasks.

3. **Frame Skipping & Dynamic Batching:**
   - Sequential video processing utilizes configurable `frame_skip = 5` by default, yielding full classroom analytics at over 60 FPS effective processing speed.

