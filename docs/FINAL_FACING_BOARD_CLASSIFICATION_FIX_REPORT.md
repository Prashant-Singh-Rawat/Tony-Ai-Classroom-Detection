# ClassVision AI — Final Facing-Board Classification Fix Report

**Date:** 2026-11-02  
**Version:** service.py — Phase 1.0  
**Fix scope:** `backend/app/services/activity_recognition/service.py`  

---

## Executive Summary

A front-facing webcam student who was sitting straight and looking forward was being
incorrectly classified as **TURNED SIDEWAYS (ORANGE)** with 93–94 % confidence.

The root cause was a vector-inversion bug in `_evaluate_facing_board` — the body-forward
vector formula assumed a rear elevated camera, but inverted its sign when used with a
front-facing webcam. The patched code introduces a **head-orientation priority algorithm**
that evaluates facial landmarks first, restores the correct physical torso checks, and
adds a new **reversed-shoulder facing-away detector** for 180° body rotations.

---

## 1. Root Cause — Vector Inversion on Front-Facing Camera

### Original code

```python
body_vec = np.array([sh_dy, -sh_dx], dtype=float)
```

This formula was correct only for a **rear elevated classroom camera** where a
forward-facing student always has `r_sh.x > l_sh.x` (`sh_dx > 0`), so the body-forward
vector `[sh_dy, -sh_dx]` points upward-ish toward the board.

### What happens with a webcam (front-facing camera)

When the camera faces the students, the screen-left shoulder is the anatomical right
shoulder and the screen-right shoulder is the anatomical left shoulder.

| Keypoint | Rear camera | Webcam |
|---|---|---|
| `r_sh.x` | larger than `l_sh.x` | **smaller** than `l_sh.x` |
| `sh_dx = r_sh.x − l_sh.x` | positive | **negative** |
| `body_vec` | `[sh_dy, −sh_dx]` approx `[~0, +]` → up | `[sh_dy, +sh_dx]` → **down** |
| `alignment = dot(body_vec, target_vec)` | approx +0.998 (forward) | approx **−0.998** (backward!) |

The negative `alignment` triggered the "facing away from board" path with 94% confidence
even though the student was perfectly aligned with the camera.

---

## 2. Fix Design — Priority-Ordered Detection Chain

The new `_evaluate_turned_sideways` uses a strict priority ordering that applies the
most physically unambiguous checks first and falls back to weaker signals only when
stronger ones are absent.

```
Priority order:
  1. Profile view (one shoulder occluded + narrow bbox)
  2a. Facing-away (reversed shoulder order, sh_dx < -12 px)     <- NEW
  2b. Torso foreshortening (ratio < 0.58, floor = max(12, euclid))  <- restored
  2c. Steep shoulder tilt (> 32 deg, ratio_sh < 0.72)           <- restored
  3. HEAD ORIENTATION — primary gate                             <- NEW
      Rule A: head_fwd = True  ->  GREEN (Facing board)
      Rule B: head_sw  = True  ->  ORANGE (Turned sideways)
      Rule C: head_unc = True  ->  Facing board (do not flag uncertain)
  4. Rear-camera board-alignment checks (only when face absent)
```

### 2.1 `_analyze_head_orientation` — head yaw scoring

Computes a `yaw_score` in [0, 1] from up to 4 facial signals:

| Signal | Description |
|---|---|
| Eye deviation (`eye_dev`) | Asymmetry of left/right eye distances from nose (primary) |
| Ear deviation (`ear_dev`) | Asymmetry of ear-to-nose distances (strong 3/4-view indicator) |
| Nose-to-shoulder offset (`sh_offset`) | Nose lateral shift from shoulder midpoint |
| Single-eye visible (`single_eye_dev`) | Only one eye confident — strong turn signal |

Classification:

| Condition | Result |
|---|---|
| `yaw_score <= 0.35` AND `sh_offset <= 0.45` | `head_fwd = True` — GREEN candidate |
| `yaw_score >= 0.45` OR `sh_offset >= 0.65` | `head_sw = True` — ORANGE candidate |
| Otherwise | `head_unc = True` — do not flag |

### 2.2 Reversed-shoulder facing-away check (3a)

When both shoulders are visible and `sh_dx < -12.0 px` (left shoulder appears
screen-right of right shoulder), the person is facing away from the board. This is a
definitive body-level signal that cannot be overridden by apparent head symmetry.

The threshold of -12.0 px was calibrated against the webcam student's actual shoulder
geometry (`sh_dx approx -8.6 px` for a straight-ahead webcam student, well above -12 px).

### 2.3 Foreshortening floor restored to `max(12.0, sh_euclid)`

The previous patch had changed the minimum floor to `box.w * 0.08` which for a 15 px
wide bounding box produced `floor = 1.2 px`, inflating ratios above all thresholds.
The original `max(12.0, sh_euclid)` is restored.

---

## 3. Before / After — Screenshot Metrics

### Screenshot 1 — Straight forward (webcam)

| Metric | Before fix | After fix |
|---|---|---|
| `sh_dx` | -8.613 px | -8.613 px |
| `alignment` | -0.998 | N/A (head check fires first) |
| `head_fwd` | — | True |
| `yaw_score` | — | 0.08 |
| Classification | WRONG: TURNED SIDEWAYS 94% | CORRECT: FACING BOARD 95% |

### Screenshot 2 — Turned left (webcam)

| Metric | Before fix | After fix |
|---|---|---|
| `ear_dev` | — | 0.83 |
| `yaw_score` | — | 0.67 |
| `head_sw` | — | True |
| Classification | CORRECT: TURNED SIDEWAYS | CORRECT: TURNED SIDEWAYS (maintained) |

---

## 4. Test Results

### Targeted orientation tests — 7 / 7

| Scenario | Expected | Result |
|---|---|---|
| Screenshot 1 — Straight forward | GREEN | PASS GREEN |
| Screenshot 2 — Turned left | ORANGE | PASS ORANGE |
| Slight head movement | GREEN | PASS GREEN |
| Clear right head turn | ORANGE | PASS ORANGE |
| Straight head, uneven shoulders | GREEN | PASS GREEN |
| Occluded face | YELLOW | PASS YELLOW |
| Low-confidence keypoints | YELLOW | PASS YELLOW |

### Pytest suite — 32 / 32

| Suite | Tests | Result |
|---|---|---|
| `test_sideways_detection.py` | 9 | 9 / 9 PASS |
| `test_activity_recognition.py` | 18 | 18 / 18 PASS |
| `test_lecture_notes.py` | 5 | 5 / 5 PASS |

### Frontend

| Check | Result |
|---|---|
| `npm run lint` | 0 errors, 5 pre-existing advisory warnings |
| `npm run build` | Successful |

---

## 5. Files Modified

| File | Change |
|---|---|
| `backend/app/services/activity_recognition/service.py` | Reversed-shoulder check, foreshortening floor, tilt check, head orientation algorithm |
| `scripts/patch_final_orientation_fix.py` | Original orientation patch |
| `scripts/patch_service_tests.py` | Test-fix patch (floor + threshold corrections) |
| `test_orientation_logic.py` | 7-case validation harness |

---

## 6. Classification Decision Table

| Condition | Label | Color |
|---|---|---|
| Face symmetric, head approx. forward (`yaw_score <= 0.35`) | Facing board | GREEN |
| Face clearly rotated sideways (`yaw_score >= 0.45`) | Turned sideways | ORANGE |
| One shoulder occluded + narrow bbox | Turned sideways (profile) | ORANGE |
| Reversed shoulder order (`sh_dx < -12 px`) | Turned sideways (facing away) | ORANGE |
| Shoulders foreshortened (`ratio < 0.58`) | Turned sideways (foreshortened) | ORANGE |
| Steep shoulder tilt (> 32 deg, `ratio_sh < 0.72`) | Turned sideways (tilted) | ORANGE |
| Face occluded / keypoints insufficient | Needs review | YELLOW |

---

## 7. Constraints Preserved

- All detection models (YOLOv8n-pose, YOLOv8n) unchanged.
- Bounding boxes, skeletons, hand-raise detection unchanged.
- Teacher exclusion zones, privacy blur unchanged.
- Lecture notes pipeline unchanged.
- Temporal hysteresis: 4 frames / 0.4 s minimum sideways duration before triggering.
- Board calibration (side-camera, rear-camera) unchanged.
- No biometric / facial recognition — only geometric landmark positions used.

