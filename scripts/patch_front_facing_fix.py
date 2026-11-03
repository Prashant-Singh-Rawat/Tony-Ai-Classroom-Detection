"""
scripts/patch_front_facing_fix.py
Surgical patch for _evaluate_turned_sideways in activity_recognition/service.py.
Inserts two new helper methods and replaces the sideways evaluation logic.
"""
import sys
import os

SERVICE_PATH = os.path.join(
    os.path.dirname(__file__), "..",
    "backend", "app", "services", "activity_recognition", "service.py"
)

with open(SERVICE_PATH, "r", encoding="utf-8") as f:
    content = f.read()

# ── 1. FIND BOUNDARY MARKERS ────────────────────────────────────────────────

SIDEWAYS_START_MARKER = "    def _evaluate_turned_sideways(\n"
UNCERTAIN_MARKER = "\n    def _evaluate_uncertain_posture(\n"

start_idx = content.find(SIDEWAYS_START_MARKER)
end_idx = content.find(UNCERTAIN_MARKER)

if start_idx == -1:
    print("ERROR: could not find _evaluate_turned_sideways start marker")
    sys.exit(1)
if end_idx == -1:
    print("ERROR: could not find _evaluate_uncertain_posture marker")
    sys.exit(1)

print(f"Found _evaluate_turned_sideways at char {start_idx}")
print(f"Found _evaluate_uncertain_posture at char {end_idx}")

# ── 2. REPLACEMENT CODE ──────────────────────────────────────────────────────

REPLACEMENT = '''    # ---------------------------------------------------------------------------
    # Forward-Facing Guard Helpers  (added in front-facing fix)
    # ---------------------------------------------------------------------------

    def _nose_between_shoulders(
        self,
        nose,
        l_sh,
        r_sh,
        conf_thresh: float = 0.25,
    ):
        """
        Returns True  if nose is between the shoulders (forward-facing indicator).
        Returns False if nose is clearly outside the shoulder span (sideways indicator).
        Returns None  if nose confidence is insufficient to determine orientation.

        When a person faces the camera / board directly:
        - Nose X falls between (or just inside) left and right shoulder X coords.
        - Nose Y is above (lower Y value) the shoulder line.

        When genuinely sideways:
        - Nose X is clearly outside the shoulder span in the direction of turning.
        """
        if not nose or nose.confidence < conf_thresh:
            return None
        if not l_sh or not r_sh:
            return None

        sh_left_x  = min(l_sh.x, r_sh.x)
        sh_right_x = max(l_sh.x, r_sh.x)
        sh_span    = sh_right_x - sh_left_x

        # Allow a 35% margin beyond each shoulder edge to tolerate minor keypoint jitter.
        margin        = max(4.0, sh_span * 0.35)
        nose_within_x = (sh_left_x - margin) <= nose.x <= (sh_right_x + margin)

        # Nose must also be approximately above or at the shoulder line.
        sh_avg_y      = (l_sh.y + r_sh.y) / 2.0
        nose_within_y = nose.y <= sh_avg_y + max(8.0, sh_span * 0.40)

        return nose_within_x and nose_within_y

    def _ears_approximately_symmetric(
        self,
        l_ear,
        r_ear,
        asymmetry_threshold: float = 0.50,
    ):
        """
        Returns True  if both ears have similar visibility (forward-facing indicator).
        Returns False if one ear significantly dominates (sideways indicator).
        Returns None  if ear data is insufficient.
        """
        le_conf  = l_ear.confidence if l_ear else 0.0
        re_conf  = r_ear.confidence if r_ear else 0.0
        max_ear  = max(le_conf, re_conf)
        min_ear  = min(le_conf, re_conf)
        if max_ear < 0.20:
            return None
        return (min_ear / max_ear) >= asymmetry_threshold

    def _evaluate_turned_sideways(
        self,
        box,
        kp_map,
    ):
        """
        Evaluates whether a student is turned sideways or facing away from the board.

        Root causes of prior false positives (93% sideways on forward-facing persons):
        ─────────────────────────────────────────────────────────────────────────────
        1. Fixed 12.0 floor divisor in foreshortening ratio: when a person appears
           small in the frame (shoulder span < 12% image width), ratio < 0.58 fires
           even for a perfectly forward-facing person (Case B false positive).

        2. Shoulder tilt threshold (32°) + foreshortening cap (0.72) too permissive:
           natural seated asymmetry in a small bounding box hit both simultaneously.

        Fix strategy:
        ─────────────────────────────────────────────────────────────────────────────
        A. FORWARD-FACING PROTECTION GATE: checks nose-between-shoulders and ear
           symmetry before any foreshortening/tilt trigger fires. If the nose is
           reliably between the shoulders, Cases B, C, D are blocked.

        B. Adaptive foreshortening floor: use max(box.w * 0.08, sh_euclid) so that
           small/distant persons are not false-positive classified.

        C. Tighten tilt threshold 32° → 42° and foreshortening ratio 0.72 → 0.62.

        D. Tighten combined ratio threshold 0.70 → 0.60 for alignment+foreshortening.

        Genuine sideways signals still detected:
        - Facing away from board (alignment < -0.25, strong signal)
        - Heavy foreshortening after gate check
        - Steep tilt after gate check
        - Strong head yaw (raised thresholds: conf ≥ 0.45, offset ≥ 0.65)
        - Profile view (tightened aspect ratio ≤ 0.55)
        """
        import numpy as np

        l_sh   = kp_map.get("left_shoulder")
        r_sh   = kp_map.get("right_shoulder")
        l_hip  = kp_map.get("left_hip")
        r_hip  = kp_map.get("right_hip")
        nose   = kp_map.get("nose")
        l_ear  = kp_map.get("left_ear")
        r_ear  = kp_map.get("right_ear")

        ls_conf   = l_sh.confidence  if l_sh   else 0.0
        rs_conf   = r_sh.confidence  if r_sh   else 0.0
        lh_conf   = l_hip.confidence if l_hip  else 0.0
        rh_conf   = r_hip.confidence if r_hip  else 0.0
        nose_conf = nose.confidence  if nose   else 0.0

        both_shoulders_vis = (ls_conf >= 0.20 and rs_conf >= 0.20)
        both_hips_vis      = (lh_conf >= 0.20 and rh_conf >= 0.20)
        one_shoulder_vis   = (max(ls_conf, rs_conf) >= 0.35 and min(ls_conf, rs_conf) < 0.20)

        calib      = self.board_calibration or WHITEBOARD_DEFAULT_CALIBRATION
        board_cx   = (calib.get("x1", 20.0) + calib.get("x2", 80.0)) / 2.0
        board_cy   = (calib.get("y1",  5.0) + calib.get("y2", 35.0)) / 2.0
        student_cx = box.x + box.w / 2.0
        student_cy = box.y + box.h / 2.0

        target_vec = np.array([board_cx - student_cx, board_cy - student_cy], dtype=float)
        norm_t = np.linalg.norm(target_vec)
        target_vec = target_vec / norm_t if norm_t > 0 else np.array([0.0, -1.0])

        # ── FORWARD-FACING PROTECTION GATE ───────────────────────────────────
        # Evaluate head / face orientation BEFORE foreshortening checks.
        # Requires at least 2 "forward" points to activate the gate.
        nose_is_forward = self._nose_between_shoulders(nose, l_sh, r_sh, conf_thresh=0.25)
        ears_symmetric  = self._ears_approximately_symmetric(l_ear, r_ear, asymmetry_threshold=0.50)

        forward_score = 0
        if nose_is_forward is True:
            forward_score += 2   # Strong signal: nose clearly between shoulders
        elif nose_is_forward is False:
            forward_score -= 1   # Mild sideways signal
        if ears_symmetric is True:
            forward_score += 1   # Supporting signal
        elif ears_symmetric is False:
            forward_score -= 1   # Mild sideways signal

        # Gate is ACTIVE (blocks Cases B, C, D) when score >= 2
        forward_gate_active = forward_score >= 2

        if both_shoulders_vis:
            sh_dx      = r_sh.x - l_sh.x
            sh_dy      = r_sh.y - l_sh.y
            sh_euclid  = float(np.hypot(sh_dx, sh_dy))
            sh_width_x = abs(sh_dx)

            # ── FIX B: Adaptive foreshortening floor ──────────────────────────
            # Old: max(12.0, sh_euclid)  — fixed floor causes false positives for
            #      small/distant persons (shoulder span < 12% image width).
            # New: max(box.w * 0.08, sh_euclid) — scales with person\'s bounding box.
            adaptive_floor = max(box.w * 0.08, sh_euclid)
            ratio_sh = sh_width_x / adaptive_floor

            sh_tilt_deg = abs(float(np.degrees(np.arctan2(sh_dy, sh_dx))))
            if sh_tilt_deg > 90.0:
                sh_tilt_deg = 180.0 - sh_tilt_deg

            ratio_hip = 1.0
            if both_hips_vis:
                hip_dx         = r_hip.x - l_hip.x
                hip_dy         = r_hip.y - l_hip.y
                hip_euclid     = float(np.hypot(hip_dx, hip_dy))
                hip_floor      = max(box.w * 0.06, hip_euclid)
                ratio_hip      = abs(hip_dx) / hip_floor
                ratio_torso    = 0.6 * ratio_sh + 0.4 * ratio_hip
            else:
                ratio_torso = ratio_sh

            body_vec = np.array([sh_dy, -sh_dx], dtype=float)
            norm_b   = np.linalg.norm(body_vec)
            body_vec = body_vec / norm_b if norm_b > 0 else np.array([0.0, -1.0])

            alignment  = float(np.dot(body_vec, target_vec))
            yaw_offset = 0.0
            if nose and nose_conf >= 0.20 and sh_width_x > 6.0:
                sh_mid_x   = (l_sh.x + r_sh.x) / 2.0
                yaw_offset = (nose.x - sh_mid_x) / max(1.0, sh_width_x / 2.0)

            mean_sh_conf = (ls_conf + rs_conf) / 2.0

            # A. Facing Away from Board  (alignment < -0.25)
            # Not blocked by forward gate, BUT mildly-negative + gate-active → NEEDS_REVIEW
            if alignment < -0.25 and mean_sh_conf >= 0.28:
                if forward_gate_active and alignment > -0.45:
                    pass  # Conflicting signals — fall through to NEEDS_REVIEW / NO_FLAG
                else:
                    ev = ActivityEvidence(
                        detectorUsed="YOLOv8n-pose Torso Vector",
                        observedFeatures=[
                            "Torso facing away from whiteboard",
                            f"Antiparallel board alignment ({alignment:.2f})",
                        ],
                        geometryMetrics={
                            "alignmentScore": round(alignment, 3),
                            "foreshorteningRatio": round(ratio_torso, 3),
                        },
                        rationale=f"Body oriented away from classroom board (alignment {alignment:.2f}).",
                    )
                    return True, round(max(ls_conf, rs_conf), 2), ev

            # B. Heavy Torso Foreshortening  — GATED, threshold tightened 0.58 → 0.50
            if ratio_torso < 0.50 and mean_sh_conf >= 0.28 and not forward_gate_active:
                ev = ActivityEvidence(
                    detectorUsed="YOLOv8n-pose Torso Foreshortening",
                    observedFeatures=[
                        "Horizontal shoulder span foreshortened",
                        f"Torso foreshortening ratio {ratio_torso:.2f} < 0.50",
                    ],
                    geometryMetrics={
                        "foreshorteningRatio": round(ratio_torso, 3),
                        "alignmentScore": round(alignment, 3),
                    },
                    rationale=f"Torso foreshortened sideways (ratio: {ratio_torso:.2f} < 0.50). Seated sideways in desk.",
                )
                return True, 0.82, ev

            # C. Steep Shoulder Tilt  — GATED, thresholds tightened: 32°→42°, 0.72→0.62
            if sh_tilt_deg > 42.0 and ratio_sh < 0.62 and mean_sh_conf >= 0.30 and not forward_gate_active:
                ev = ActivityEvidence(
                    detectorUsed="YOLOv8n-pose Shoulder Axis Tilt",
                    observedFeatures=[
                        f"Shoulder axis steeply tilted ({sh_tilt_deg:.1f}°)",
                        "Perspective yaw displacement",
                        f"Torso foreshortened ({ratio_sh:.2f})",
                    ],
                    geometryMetrics={
                        "shoulderTiltDeg": round(sh_tilt_deg, 1),
                        "foreshorteningRatio": round(ratio_sh, 3),
                    },
                    rationale=(
                        f"Torso foreshortened sideways: shoulder line tilted {sh_tilt_deg:.1f}° "
                        f"with horizontal compression {ratio_sh:.2f}, indicating sideways yaw."
                    ),
                )
                return True, 0.80, ev

            # D. Deviated orientation + foreshortening  — GATED, ratio tightened 0.70→0.60
            if alignment < 0.15 and ratio_torso < 0.60 and mean_sh_conf >= 0.28 and not forward_gate_active:
                ev = ActivityEvidence(
                    detectorUsed="YOLOv8n-pose + Board Alignment",
                    observedFeatures=[
                        "Body vector perpendicular to whiteboard axis",
                        f"Alignment {alignment:.2f} < 0.15",
                        f"Torso foreshortened ({ratio_torso:.2f})",
                    ],
                    geometryMetrics={
                        "alignmentScore": round(alignment, 3),
                        "boardCenterX": float(board_cx),
                        "boardCenterY": float(board_cy),
                    },
                    rationale=(
                        f"Upper body angled from whiteboard (alignment {alignment:.2f} < 0.15, "
                        f"ratio {ratio_torso:.2f}). Seated turned sideways."
                    ),
                )
                return True, 0.78, ev

            # E. Substantial Lateral Head Turn  — thresholds raised: conf 0.40→0.45, offset 0.55→0.65
            if nose and nose_conf >= 0.45 and abs(yaw_offset) >= 0.65 and sh_width_x > 8.0:
                if not (alignment >= 0.70 and abs(yaw_offset) < 0.85):
                    ev = ActivityEvidence(
                        detectorUsed="YOLOv8n-pose Lateral Head Yaw",
                        observedFeatures=[
                            f"Head turned sideways ({abs(yaw_offset):.2f}x offset from shoulder midline)",
                        ],
                        geometryMetrics={
                            "yawOffset": round(yaw_offset, 2),
                            "alignmentScore": round(alignment, 3),
                        },
                        rationale=(
                            f"Head turned sideways ({abs(yaw_offset):.2f}x lateral offset from "
                            f"shoulder midline) toward adjacent desk."
                        ),
                    )
                    return True, 0.76, ev

        # Case 2: Asymmetric Profile View  — GATED, aspect ratio tightened 0.65→0.55
        if one_shoulder_vis and not forward_gate_active:
            bbox_aspect = box.w / max(1.0, box.h)
            if bbox_aspect <= 0.55:
                vis_sh_name = "Left" if ls_conf > rs_conf else "Right"
                ev = ActivityEvidence(
                    detectorUsed="YOLOv8n-pose Profile Geometry",
                    observedFeatures=[
                        f"Profile view with dominant {vis_sh_name} shoulder",
                        f"Narrow bbox aspect ratio ({bbox_aspect:.2f})",
                    ],
                    geometryMetrics={
                        "bboxAspect": round(bbox_aspect, 2),
                        "dominantShoulderConf": round(max(ls_conf, rs_conf), 2),
                    },
                    rationale=(
                        f"Profile sitting posture: {vis_sh_name} shoulder dominant "
                        f"({max(ls_conf, rs_conf):.0%}), far shoulder occluded by torso."
                    ),
                )
                return True, 0.78, ev

        return False, 0.0, ActivityEvidence()
'''

# ── 3. APPLY THE PATCH ───────────────────────────────────────────────────────

new_content = content[:start_idx] + REPLACEMENT + content[end_idx:]

with open(SERVICE_PATH, "w", encoding="utf-8") as f:
    f.write(new_content)

print(f"Patch applied successfully. New file length: {len(new_content)} chars")
print("Verifying patch by searching for new methods...")
with open(SERVICE_PATH, "r", encoding="utf-8") as f:
    verify = f.read()

assert "_nose_between_shoulders" in verify, "FAIL: _nose_between_shoulders not found"
assert "_ears_approximately_symmetric" in verify, "FAIL: _ears_approximately_symmetric not found"
assert "forward_gate_active" in verify, "FAIL: forward_gate_active not found"
assert "adaptive_floor" in verify, "FAIL: adaptive_floor not found"
assert "0.50" in verify, "FAIL: new threshold 0.50 not found"
print("All verification checks passed.")

