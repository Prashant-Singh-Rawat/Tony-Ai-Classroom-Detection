# ClassVision AI — Classroom Mobile Phone & Object Detection Report

**Module:** Real-Time Classroom Suspicious Activity & Device Detection  
**Models:** YOLOv8n / YOLO11n Multi-Class Object Detection + YOLOv8n-pose / YOLO11n-pose Keypoints  
**Target Classes:**
- Cell Phone (`COCO Class 67`)
- Laptop (`COCO Class 63`)
- Book (`COCO Class 73`)

---

## 1. Problem Definition & Gap Analysis

In prior versions of ClassVision AI, users testing phone usage in front of the camera noticed that no phone bounding box appeared and no phone alert was logged.

### Why Pose Models Cannot Detect Phones
Human pose estimation networks (`yolov8n-pose`, `yolo11n-pose`, `yolo26n-pose`) are single-class networks trained exclusively on the `person` class with 17 anatomical keypoints. They do not have heads or classes for non-human objects. Expecting a pose model to detect a phone is architecturally impossible.

---

## 2. Solution Architecture

We implemented a dual-stream modular vision architecture:
1. **Primary Human Stream:** Detects person bounding boxes, anatomical keypoints, head orientation, and hand elevation.
2. **Classroom Object Stream:** Runs lightweight YOLO object detection targeting classes `[67, 63, 73]`.
3. **Spatial-Temporal Association:** Correlates objects with active person tracks over time.

```
                    ┌───────────────────────────────┐
                    │     Decoded Camera Frame      │
                    └───────────────┬───────────────┘
                                    │
            ┌───────────────────────┴───────────────────────┐
            ▼                                               ▼
┌───────────────────────┐                       ┌───────────────────────┐
│ Person Pose Estimation│                       │ Classroom Object Det  │
│  (Keypoints + BBox)   │                       │  (Classes 67, 63, 73) │
└───────────┬───────────┘                       └───────────┬───────────┘
            │                                               │
            ▼                                               ▼
┌───────────────────────┐                       ┌───────────────────────┐
│ ByteTrack & NMS Filter│                       │ DetectedObjectBox List│
│   (Active Tracks)     │                       │ (Conf, Coordinates)   │
└───────────┬───────────┘                       └───────────┬───────────┘
            │                                               │
            └───────────────────────┬───────────────────────┘
                                    ▼
                    ┌───────────────────────────────┐
                    │ Spatial Containment Filter    │
                    │ (20% Expanded Person Box)     │
                    └───────────────┬───────────────┘
                                    │
                                    ▼
                    ┌───────────────────────────────┐
                    │ Temporal Confirmation FSM     │
                    │   Frame 1: Review (Orange)    │
                    │   Frame 2+: Phone Detected    │
                    │             (Red)             │
                    │   Absence: Decay & Clear      │
                    └───────────────┬───────────────┘
                                    │
                                    ▼
                    ┌───────────────────────────────┐
                    │ WebSocket & Canvas Rendering  │
                    │  Red Glowing Box + Icon       │
                    └───────────────────────────────┘
```

---

## 3. Spatial Containment & Temporal Confirmation Logic

### 3.1 Spatial Containment Check
An object is spatially associated with a person if the object centroid falls within the person's bounding box expanded by 20% on all four sides:
$$\text{Padding}_x = 0.20 \times W_{\text{person}}, \quad \text{Padding}_y = 0.20 \times H_{\text{person}}$$
$$\text{Expanded Box} = [X_{\min} - \text{Padding}_x, Y_{\min} - \text{Padding}_y, X_{\max} + \text{Padding}_x, Y_{\max} + \text{Padding}_y]$$

### 3.2 Two-Frame Temporal Confirmation FSM
To prevent false-positive alarms from hand movements, pen caps, or glare:
- **Frame 1:** Object observed.
  - Track `phone_consecutive_frames = 1`
  - Object Label: `POSSIBLE PHONE — REVIEW REQUIRED`
  - Color: `ORANGE`
  - Track Activity: `POSSIBLE_PHONE_REVIEW`
- **Frame 2+:** Object persists.
  - Track `phone_consecutive_frames >= 2`
  - If Confidence $\ge 0.30$:
    - Object Label: `PHONE DETECTED`
    - Color: `RED`
    - Track Activity: `PHONE_VISIBLE`
    - Track Status Color: `RED`
- **Absence / Decay:**
  - When the phone is put away, `phone_consecutive_frames` decrements by 1 per frame.
  - At 0, the person returns to `NO_FLAG_OBSERVED` with status color `GREEN`.

---

## 4. Frontend Canvas & Activity Integration

1. **Canvas Bounding Boxes (`MonitoringPage.tsx`):**
   - Renders a dedicated canvas box for each detected object.
   - Phones with confirmed status are outlined in glowing red (`border-red-500 bg-red-500/20 shadow-red-500/40`) with a `Smartphone` icon.
   - Unconfirmed phones are outlined in amber (`border-amber-500 bg-amber-500/15`).
   - Laptops and books are outlined in subtle blue (`border-blue-400 bg-blue-500/10`).
2. **Activity Feed Alerts:**
   - When a phone is confirmed, an alert is dispatched to the classroom activity feed:
     `"Alert: Mobile phone visible for Prashant (Roll 18)"`
3. **Exam Monitoring Parity:**
   - The same object detection pipeline runs across both live webcam monitoring and uploaded video processing.

---

## 5. Automated Unit & Integration Tests

The test suite in `tests/api/test_phone_and_object_detection.py` verified:
1. `test_classroom_object_detection_schema`: Validated coordinates, labels, and colors.
2. `test_phone_temporal_confirmation_lifecycle`: Validated the complete Frame 1 $\to$ Frame 2 $\to$ Decay $\to$ Reset lifecycle.
3. `test_suppress_duplicate_detections_nms`: Validated that overlapping duplicate person boxes (IoU $> 0.60$) are cleanly suppressed before tracking.

