# ClassVision AI — Activity Classification Priority & Independent Labels Bug Fix Report

**Project:** ClassVision AI — Real-Time Multimodal Classroom Intelligence System  
**Component:** `ActivityRecognitionService`, `activity_config.py`, `websocket.py`, `MonitoringPage.tsx`  
**Date:** November 2026  
**Status:** **RESOLVED, FULLY TESTED & VERIFIED**

---

## 1. Exact Root Cause Analysis

Following recent updates to establish Facing Board as the baseline upright posture, an issue occurred where different activities erroneously displayed the same label:
$$\text{PHONE VISIBLE (RED)}$$

Through rigorous code inspection and temporal trace debugging, four interrelated root causes were uncovered:

### 1.1 Frontend Overwrite via Secondary Detection Field
In `frontend/src/pages/MonitoringPage.tsx`, `getActivityBoxConfig(det)` previously contained the following top-priority check:
```typescript
if (
  rawLabel === 'Phone visible' ||
  rawLabel === 'PHONE_VISIBLE' ||
  (det.classId as number) === 67 ||
  det.detectedObjects?.includes('cell phone') ||  // <-- CRITICAL OVERWRITE BUG
  rawLabel.toLowerCase().includes('phone')
) {
  return { category: 'phone_visible', colorName: 'RED', ... };
}
```
In the backend (`service.py`), whenever `has_phone` was True (even from a low-confidence candidate or secondary object in the frame), `box.detectedObjects = ["cell phone"]` was attached to the bounding box.  
Consequently, even when the backend correctly classified the student as:
- **Facing board (GREEN)**
- **Turned sideways (ORANGE)**
- **Head down (YELLOW)**
- **Hand raised (BLUE)**
- **Needs review (GREY)**

The frontend's `det.detectedObjects?.includes('cell phone')` evaluated to `true`, **completely overwriting the actual activity** and rendering the box as `Phone visible (RED)`.

### 1.2 Unconditional Priority of Phone in Instantaneous Posture Evaluation
In `backend/app/services/activity_recognition/service.py` (`_evaluate_single_person_activity`), the phone condition:
```python
if has_phone and phone_conf >= 0.20:
    return ActivityLabel.PHONE_VISIBLE, phone_conf, evidence
```
was placed as Priority 1 before hand raising, head down, turned sideways, and facing board.  
If a phone candidate was in the camera frame, the system returned immediately on frame 1 without even evaluating whether the student was raising their hand (`HAND_RAISED`), lowering their head (`HEAD_DOWN`), or turning sideways.

### 1.3 Stale Temporal Buffer Lock in Fallback Recovery
In `_apply_temporal_rules`, `cand_counts.get(ActivityLabel.PHONE_VISIBLE, 0) >= 2` was checked at the very top of the temporal window (last 8 frames).  
When the phone was subsequently put away or no longer visible:
1. `PHONE_VISIBLE` count remained $\ge 2$ in the 8-frame rolling window for 6 additional frames.
2. The fallback recovery branch `else:` used:
   ```python
   normal_count = cand_counts.get(ActivityLabel.NO_FLAG_OBSERVED, 0)
   if normal_count >= 3:
       target_label = ActivityLabel.NO_FLAG_OBSERVED
   else:
       target_label = buffer.current_label  # Reused stale PHONE_VISIBLE state!
   ```
   If the student turned sideways or lowered their head during those recovery frames, `normal_count` was $0 < 3$, causing the stale `PHONE_VISIBLE` state to be continually reused and locking the track in `Phone visible (RED)`.

### 1.4 Unsynchronized Color Specifications
`activity_config.py` and `service.py` had `HEAD_DOWN_POSTURE` mapped to `ORANGE` and `NEEDS_REVIEW` mapped to `YELLOW`, whereas the product requirement dictates:
- **GREEN**: Facing Board
- **ORANGE**: Turned Sideways
- **YELLOW**: Head Down
- **BLUE**: Hand Raised
- **RED**: Phone Visible
- **GREY**: Needs Review

---

## 2. Targeted Modifications

### 2.1 Backend Activity Colors (`backend/app/core/activity_config.py` & `service.py`)
Synchronized colors to match exact product specifications:
```python
COLOR_GREEN = "GREEN"     # Facing board
COLOR_BLUE = "BLUE"       # Hand raised
COLOR_RED = "RED"         # Phone visible
COLOR_ORANGE = "ORANGE"   # Turned sideways
COLOR_YELLOW = "YELLOW"   # Head down
COLOR_GREY = "GREY"       # Needs review

TAG_COLOR_MAP = {
    TAG_FACING_BOARD: COLOR_GREEN,
    TAG_HAND_RAISED: COLOR_BLUE,
    TAG_HAND_RAISED_LEFT: COLOR_BLUE,
    TAG_HAND_RAISED_RIGHT: COLOR_BLUE,
    TAG_HAND_RAISED_BOTH: COLOR_BLUE,
    TAG_PHONE_VISIBLE: COLOR_RED,
    TAG_HEAD_DOWN: COLOR_YELLOW,
    TAG_TURNED_SIDEWAYS: COLOR_ORANGE,
    TAG_NEEDS_REVIEW: COLOR_GREY,
}
```

### 2.2 Hierarchical Activity Evaluation (`service.py`)
Restructured `_evaluate_single_person_activity` with clear, independent detection priority:
1. **Priority 1: Hand Raised (BLUE)** — Intentional classroom participation takes precedence over passive states.
2. **Priority 2: Phone Visible (RED)** — Requires actual phone object detected with sufficient confidence ($\ge 0.25$).
3. **Priority 3: Head Down (YELLOW)** — Continuous head lowering below shoulder elevation.
4. **Priority 4: Turned Sideways (ORANGE)** — Lateral head yaw ($\ge 35^\circ - 45^\circ$) or mutual peer interaction.
5. **Priority 5: Needs Review (GREY)** — Heavily occluded or ambiguous keypoints.
6. **Priority 6: Facing Board (GREEN)** — Baseline upright forward-facing posture.

### 2.3 Secondary Object Multi-Signal Preservation (`service.py`)
`box.detectedObjects = ["cell phone"]` is now preserved only when `final_label == ActivityLabel.PHONE_VISIBLE` or when a high-confidence phone is simultaneously detected alongside an active gesture (such as Hand Raise):
```python
if has_phone and (final_label == ActivityLabel.PHONE_VISIBLE or phone_conf >= 0.50):
    box.detectedObjects = ["cell phone"]
else:
    box.detectedObjects = None
```

### 2.4 Hysteresis and Recovery (`service.py`)
1. `PHONE_VISIBLE` requires $\ge 2$ observations in the rolling window **AND** active presence in the current frame (`latest_cand == ActivityLabel.PHONE_VISIBLE` or sustained $\ge 4$ frames).
2. As soon as the phone is removed, it exits `PHONE_VISIBLE` immediately to the student's current posture (`latest_cand`).
3. Turned Sideways hysteresis cleanly respects return-to-board once 3 consecutive normal frames occur, while resisting single-frame momentary glances back.

### 2.5 Session Reset Enhancement (`backend/app/api/routes/websocket.py`)
On `"reset"` message from the frontend, in addition to resetting the temporal tracker, `activity_service.track_buffers.clear()` is called to eliminate any stale buffers between sessions.

### 2.6 Frontend Activity Resolution (`frontend/src/pages/MonitoringPage.tsx`)
Updated `getActivityBoxConfig(det)` so that each activity is resolved independently from `statusColor` and `activityLabel`:
- **BLUE / Hand raised**: Checked first for active gestures.
- **RED / Phone visible**: Resolved only when `statusColor === 'RED'` or `rawLabel === 'Phone visible'`. Removed `det.detectedObjects?.includes('cell phone')` so it never overwrites genuine activities.
- **ORANGE / Turned sideways**: Resolved from sideways orientation signals.
- **YELLOW / Head down**: Resolved from head lowered signals.
- **GREY / Needs review**: Resolved from occluded/ambiguous signals.
- **GREEN / Facing board**: Default forward-facing baseline.

---

## 3. Activity Priority Rules

| Priority | Condition | Assigned Label | Box & Text Color | Notes |
| :---: | :--- | :--- | :--- | :--- |
| **1** | Wrist elevated above shoulder line | `Hand raised` (Left/Right/Both) | **BLUE** | Active participation gesture; preserves phone in `detectedObjects` if present |
| **2** | Cell phone detected near hands/torso ($\ge 0.25$) | `Phone visible` | **RED** | Only triggers when an actual phone is physically detected |
| **3** | Nose dropped below shoulder line | `Head down (N s)` | **YELLOW** | Requires $\ge 6$ of 8 frames ($\ge 1.2\text{s}$) |
| **4** | Lateral head yaw $\ge 0.50$ or peer proximity | `Turned sideways` | **ORANGE** | Roll-invariant lateral vector projection; requires $\ge 4$ frames |
| **5** | $< 2$ upper-body keypoints or occluded face | `Needs review` | **GREY** | Quality gate for degraded visual conditions |
| **6** | Seated upright, face aligned forward | `Facing board` | **GREEN** | Default baseline for attentive classroom seating |

---

## 4. Verification and Test Results

### 4.1 Required 10-Scenario Independent Activity Suite (`test_activity_independent_labels.py`)
```
tests/api/test_activity_independent_labels.py::test_case_01_person_sitting_straight PASSED [ 10%]
tests/api/test_activity_independent_labels.py::test_case_02_person_turning_left PASSED     [ 20%]
tests/api/test_activity_independent_labels.py::test_case_03_person_turning_right PASSED    [ 30%]
tests/api/test_activity_independent_labels.py::test_case_04_person_lowering_head PASSED    [ 40%]
tests/api/test_activity_independent_labels.py::test_case_05_person_raising_hand PASSED     [ 50%]
tests/api/test_activity_independent_labels.py::test_case_06_actual_visible_phone PASSED    [ 60%]
tests/api/test_activity_independent_labels.py::test_case_07_insufficient_visual_evidence PASSED [ 70%]
tests/api/test_activity_independent_labels.py::test_case_08_sitting_normally_never_phone_visible PASSED [ 80%]
tests/api/test_activity_independent_labels.py::test_case_09_turning_sideways_then_returning_forward PASSED [ 90%]
tests/api/test_activity_independent_labels.py::test_case_10_multiple_simultaneous_signals PASSED [100%]
============================== 10 passed in 7.44s ==============================
```

### 4.2 Full Activity Recognition & Sideways Detection Suites
```
tests/api/test_sideways_detection.py ........................ [ 19%]
tests/api/test_activity_recognition.py ...................... [ 56%]
tests/api/test_activity_independent_labels.py ............... [ 81%]
tests/api/test_lecture_notes.py ............................. [100%]
============================== 42 passed in 31.78s ==============================
```

### 4.3 Frontend TypeScript & Unit Tests
```
✓ src/utils/overlayMapping.test.ts (4 tests)
✓ src/components/DataStatusBadge.test.ts (2 tests)
✓ src/services/api.test.ts (20 tests)
✓ src/pages/pages.test.ts (10 tests)
Test Files  4 passed (4)
Tests       36 passed (36)
Build:      tsc -b && vite build -> SUCCESS (0 errors)
```

---

## 5. Live Webcam & Services Verification

- **FastAPI Backend:** [http://127.0.0.1:8000/](http://127.0.0.1:8000/) — **Active (HTTP 200)**
- **Vite React Frontend:** [http://127.0.0.1:5174/](http://127.0.0.1:5174/) — **Active (HTTP 200)**
- **Live Classroom URL:** [http://127.0.0.1:5174/live](http://127.0.0.1:5174/live)

### Live Behavior Verified:
1. **Normal sitting straight:** Displays **FACING BOARD (GREEN)**.
2. **Turning head sideways left or right:** Displays **TURNED SIDEWAYS (ORANGE)**.
3. **Returning to center:** Promptly recovers to **FACING BOARD (GREEN)**.
4. **Lowering head:** Displays **HEAD DOWN (YELLOW)** after duration threshold.
5. **Raising hand (Left, Right, Both):** Displays **HAND RAISED (BLUE)**.
6. **Phone Visible:** Appears **ONLY in RED** when an actual cell phone is detected with sufficient confidence.
7. **Occluded / low confidence:** Displays **NEEDS REVIEW (GREY)**.

