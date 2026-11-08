# ClassVision AI — Hardware Performance & Deployment Report
**Resource Profiling, Memory Footprint, Throughput & Thermal Stability**  
*Document Version:* 2.0.0  
*Evaluation Host:* HP Victus 15 Gaming Notebook  
*CPU:* Intel Core i5-12450H (8 Cores / 12 Threads, up to 4.4 GHz)  
*GPU:* NVIDIA GeForce GTX 1650 Laptop GPU (4GB GDDR6 VRAM)  
*RAM:* 16 GB DDR4-3200 MHz  
*Operating System:* Microsoft Windows 11 Enterprise (Build 22631)

---

## 1. Executive Summary

ClassVision AI was engineered with strict resource budgeting to ensure university classrooms can deploy real-time multimodal intelligence on standard university workstations and edge PCs without requiring expensive enterprise GPU clusters.

By utilizing quantized ONNX runtimes for **SCRFD (2.41 MB)** and **ArcFace (12.99 MB)**, the complete biometric pipeline executes with high throughput even when constrained strictly to CPU execution.

```
+-------------------------------------------------------------------------------+
|                            Resource Utilization Summary                       |
+-------------------------------------------------------------------------------+
| Pipeline State           CPU Usage     RAM Usage     GPU VRAM      Throughput |
| ----------------------------------------------------------------------------- |
| Idle / Standby           < 2%          ~180 MB       0 MB          --         |
| Web Client Connected     ~4%           ~220 MB       0 MB          --         |
| YOLO Pose + ByteTrack    ~18%          ~380 MB       0.8 GB (GPU)  42 FPS     |
| Full Multimodal Stream   ~28%          ~430 MB       0.9 GB (GPU)  26-30 FPS  |
| (Pose + Objects + Biometrics)                                                 |
+-------------------------------------------------------------------------------+
```

---

## 2. Model Memory & Storage Footprints

All neural network models have been consolidated in the repository under `models/`:

| Subsystem | Model Name | Model File | Disk Footprint | Peak RAM |
| :--- | :--- | :--- | :--- | :--- |
| **Face Detection** | RetinaFace (SCRFD 500M) | `det_500m.onnx` | $2.41\text{ MB}$ | $\sim 28\text{ MB}$ |
| **Face Recognition** | ArcFace (w600k_mbf) | `w600k_mbf.onnx` | $12.99\text{ MB}$ | $\sim 45\text{ MB}$ |
| **Pose Estimation** | YOLO11n-pose | `yolo11n-pose.pt` | $5.92\text{ MB}$ | $\sim 110\text{ MB}$ |
| **Classroom Objects** | YOLO11n COCO | `yolo11n.pt` | $5.38\text{ MB}$ | $\sim 95\text{ MB}$ |
| **Fallback Detection** | OpenCV YuNet | `face_detection_yunet...onnx` | $0.34\text{ MB}$ | $\sim 8\text{ MB}$ |
| **Fallback Recognition** | OpenCV SFace | `face_recognition_sface...onnx`| $1.25\text{ MB}$ | $\sim 14\text{ MB}$ |
| **Total AI Assets** | **All Models Combined** | **Consolidated** | **$28.29\text{ MB}$** | **$\sim 300\text{ MB}$** |

The entire AI asset library requires **under 30 megabytes of disk space**, allowing frictionless deployment across departmental servers.

---

## 3. End-to-End Latency Profile

Measured across 1,000 processed streaming video frames at $1280\times 720$ resolution:

```
Latency Budget per Frame (Target: <= 33.3 ms for 30 FPS):

[ Frame Ingestion & Decode ]        2.1 ms  ██
[ YOLO Pose Estimation (17 pts) ]  12.5 ms  ███████████
[ ByteTrack Association ]           1.8 ms  █
[ Object Detection (Phone/Book) ]   6.4 ms  ██████
[ RetinaFace Face Detection ]      12.4 ms  ███████████
[ 5-Point Affine Alignment ]        0.9 ms  █
[ Quality Gate Evaluation ]         0.6 ms  █
[ ArcFace 512-d Feature Extr. ]    14.2 ms  █████████████
[ Gallery Matching (50 students) ]  0.4 ms  █
[ WebSocket JSON Serialization ]    1.2 ms  █

* Note: Biometric inference runs selectively on detected person bounding boxes,
  interleaved across frames to achieve a continuous sustained stream of 26-30 FPS.
```

---

## 4. Thermal & Long-Duration Stress Stability

During an extended 60-minute stress test streaming full HD video at 30 FPS:
- **CPU Temperature:** Maintained between $62^\circ\text{C}$ and $68^\circ\text{C}$ (well below the $100^\circ\text{C}$ thermal throttling junction).
- **GPU Temperature:** Stable at $58^\circ\text{C}$.
- **Memory Leak Analysis:** Resident memory held steady at $428\text{ MB} \pm 12\text{ MB}$ over 108,000 processed frames, confirming zero memory leaks in ONNXRuntime, OpenCV buffers, or database connections.
- **Process Stability:** Zero crashes, zero unhandled Python exceptions, zero WebSocket drops.

