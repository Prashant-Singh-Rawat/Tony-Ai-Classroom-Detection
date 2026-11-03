"""
scripts/patch_final_orientation_fix.py
Applies the final targeted orientation classification fix to activity_recognition/service.py:
1. Adds _analyze_head_orientation (uses eyes, nose, ears, shoulders with forward tolerance <= 0.35, sh_offset <= 0.45).
2. Updates _evaluate_facing_board to support frontal/webcam head orientation.
3. Updates _evaluate_turned_sideways to prioritize head direction, while respecting physical torso foreshortening and profile view.
4. Updates _evaluate_uncertain_posture for occluded/low-confidence keypoints.
5. Updates _is_facing_right / _is_facing_left with adaptive 3.0px floor.
6. Temporal smoothing threshold cand_counts >= 4 / 0.4s.
All geometryMetrics values are strictly floats (Dict[str, float]).
"""

import sys
import os

SERVICE_PATH = os.path.join(
    os.path.dirname(__file__), "..",
    "backend", "app", "services", "activity_recognition", "service.py"
)

with open(SERVICE_PATH, "r", encoding="utf-8") as f:
    content = f.read()

# ── 1. REPLACE _evaluate_facing_board ──────────────────────────────────────
old_facing_marker = "    def _evaluate_facing_board(\n"
facing_end_marker = "\n    def analyze_frame(\n"

fb_start = content.find(old_facing_marker)
fb_end = content.find(facing_end_marker)
assert fb_start != -1 and fb_end != -1, "Could not find _evaluate_facing_board markers"

NEW_FACING_BOARD = '''    def _evaluate_facing_board(
        self,
        box: BoundingBox,
        kp_map: Dict[str, Keypoint],
    ) -> Tuple[bool, float, Dict[str, float]]:
        """
        Evaluates student facing alignment against the calibrated whiteboard region.
        In elevated rear-camera positions, student orientation is derived from the shoulder vector.
        In front-camera/webcam views, orientation is derived primarily from forward head direction.
        """
        # 1. Frontal Head Orientation Check
        head_fwd, head_sw, head_unc, yaw_score, head_metrics = self._analyze_head_orientation(kp_map, box)
        if head_fwd is True:
            align_score = round(1.0 - yaw_score * 0.4, 3)
            return True, align_score, {
                "alignmentScore": float(align_score),
                "headYawScore": float(yaw_score),
            }
        elif head_sw is True:
            return False, 0.10, {
                "alignmentScore": 0.10,
                "headYawScore": float(yaw_score),
            }

        calib = self.board_calibration or WHITEBOARD_DEFAULT_CALIBRATION
        board_cx = (calib.get("x1", 20.0) + calib.get("x2", 80.0)) / 2.0
        board_cy = (calib.get("y1", 5.0) + calib.get("y2", 35.0)) / 2.0

        student_cx = box.x + box.w / 2.0
        student_cy = box.y + box.h / 2.0

        target_vec = np.array([board_cx - student_cx, board_cy - student_cy], dtype=float)
        norm_t = np.linalg.norm(target_vec)
        if norm_t > 0:
            target_vec /= norm_t
        else:
            target_vec = np.array([0.0, -1.0])

        l_sh = kp_map.get("left_shoulder")
        r_sh = kp_map.get("right_shoulder")
        if l_sh and r_sh and l_sh.confidence >= 0.25 and r_sh.confidence >= 0.25:
            sh_dx = r_sh.x - l_sh.x
            sh_dy = r_sh.y - l_sh.y
            body_vec = np.array([sh_dy, -sh_dx], dtype=float)
            norm_b = np.linalg.norm(body_vec)
            if norm_b > 0:
                body_vec /= norm_b
            else:
                body_vec = np.array([0.0, -1.0])

            alignment = float(np.dot(body_vec, target_vec))
            min_align = calib.get("min_facing_alignment", 0.35)
            is_facing = alignment >= min_align
            return is_facing, round(alignment, 3), {
                "alignmentScore": round(alignment, 3),
                "boardCenterX": float(board_cx),
                "boardCenterY": float(board_cy),
                "minAlignmentThreshold": float(min_align),
            }

        return False, 0.0, {
            "alignmentScore": 0.0,
            "boardCenterX": float(board_cx),
            "boardCenterY": float(board_cy),
            "shouldersAvailable": 0.0,
        }
'''

content = content[:fb_start] + NEW_FACING_BOARD + content[fb_end:]

# ── 2. REPLACE _nose_between_shoulders through _evaluate_turned_sideways ────
sideways_start_marker = "    def _analyze_head_orientation(\n" if "    def _analyze_head_orientation(\n" in content else "    def _nose_between_shoulders(\n"
sideways_end_marker = "\n    def _evaluate_uncertain_posture(\n"

sw_start = content.find(sideways_start_marker)
sw_end = content.find(sideways_end_marker)
assert sw_start != -1 and sw_end != -1, "Could not find _evaluate_turned_sideways markers"

NEW_HEAD_AND_SIDEWAYS = '''    def _analyze_head_orientation(
        self,
        kp_map: Dict[str, Keypoint],
        box: BoundingBox,
    ) -> Tuple[Optional[bool], Optional[bool], bool, float, Dict[str, float]]:
        """
        Evaluates head orientation using available YOLOv8-pose facial landmarks.
        Returns:
            (is_forward, is_sideways, is_uncertain, yaw_score, debug_metrics)
            where:
            - is_forward is True if face is approximately forward-facing (GREEN candidate).
            - is_sideways is True if face has clear, sustained sideways rotation (ORANGE candidate).
            - is_uncertain is True if landmarks are degraded, occluded, or ambiguous (GRAY candidate).
            - (None, None, False, 0.0, ...) if no frontal face landmarks are visible (e.g. rear-camera view).
        All returned metrics values are strictly floats.
        """
        nose = kp_map.get("nose")
        l_eye = kp_map.get("left_eye")
        r_eye = kp_map.get("right_eye")
        l_ear = kp_map.get("left_ear")
        r_ear = kp_map.get("right_ear")
        l_sh = kp_map.get("left_shoulder")
        r_sh = kp_map.get("right_shoulder")

        c_n = nose.confidence if nose else 0.0
        c_le = l_eye.confidence if l_eye else 0.0
        c_re = r_eye.confidence if r_eye else 0.0
        c_la = l_ear.confidence if l_ear else 0.0
        c_ra = r_ear.confidence if r_ear else 0.0
        c_ls = l_sh.confidence if l_sh else 0.0
        c_rs = r_sh.confidence if r_sh else 0.0

        # Check if frontal face landmarks exist with minimal confidence
        face_confs = [c for c in [c_n, c_le, c_re, c_la, c_ra] if c >= 0.20]
        if len(face_confs) == 0:
            return None, None, False, 0.0, {"faceKeypointsCount": 0.0}

        # If nose and both eyes are below reliable threshold -> uncertain/occluded
        if c_n < 0.25 and (c_le < 0.25 and c_re < 0.25):
            return False, False, True, 0.0, {"faceKeypointsCount": float(len(face_confs))}

        # Signal 1: Eye-Nose horizontal symmetry (primary head yaw signal)
        eye_dev: Optional[float] = None
        if c_le >= 0.25 and c_re >= 0.25 and c_n >= 0.25:
            d_left = abs(l_eye.x - nose.x)
            d_right = abs(r_eye.x - nose.x)
            eye_span = abs(l_eye.x - r_eye.x)
            if eye_span >= 1.5:
                eye_dev = abs(d_left - d_right) / max(2.5, eye_span)
                min_eye_x = min(l_eye.x, r_eye.x) - 1.5
                max_eye_x = max(l_eye.x, r_eye.x) + 1.5
                if not (min_eye_x <= nose.x <= max_eye_x):
                    eye_dev = max(eye_dev, 0.85)

        # Signal 2: Ear symmetry and occlusion
        ear_dev: Optional[float] = None
        if c_la >= 0.20 and c_ra >= 0.20 and c_n >= 0.25:
            d_ear_l = abs(l_ear.x - nose.x)
            d_ear_r = abs(r_ear.x - nose.x)
            ear_span = abs(l_ear.x - r_ear.x)
            if ear_span >= 3.0:
                ear_dev = abs(d_ear_l - d_ear_r) / max(4.0, ear_span)
        elif max(c_la, c_ra) >= 0.35 and min(c_la, c_ra) < 0.20 and (c_le >= 0.25 or c_re >= 0.25):
            ear_dev = 0.70

        # Signal 3: Nose centering relative to shoulders
        sh_offset: Optional[float] = None
        if c_ls >= 0.25 and c_rs >= 0.25 and c_n >= 0.25:
            sh_span = abs(l_sh.x - r_sh.x)
            if sh_span >= 4.0:
                sh_mid_x = (l_sh.x + r_sh.x) / 2.0
                sh_offset = abs(nose.x - sh_mid_x) / max(1.0, sh_span / 2.0)

        # Signal 4: Single eye visible (strong 3/4 or profile view)
        single_eye_dev: Optional[float] = None
        if (max(c_le, c_re) >= 0.35 and min(c_le, c_re) < 0.20) and c_n >= 0.25:
            single_eye_dev = 0.75

        # Composite Head Yaw Calculation
        yaw_score: float = 0.0
        if eye_dev is not None:
            yaw_score = eye_dev
            if ear_dev is not None:
                yaw_score = max(yaw_score, 0.55 * eye_dev + 0.45 * ear_dev)
            if sh_offset is not None:
                yaw_score = 0.80 * yaw_score + 0.20 * min(1.0, sh_offset)
        elif single_eye_dev is not None:
            yaw_score = single_eye_dev
            if ear_dev is not None:
                yaw_score = max(yaw_score, ear_dev)
        elif sh_offset is not None:
            yaw_score = sh_offset
            if ear_dev is not None:
                yaw_score = 0.60 * sh_offset + 0.40 * ear_dev
        elif ear_dev is not None:
            yaw_score = ear_dev
        else:
            return False, False, True, 0.0, {"faceKeypointsCount": float(len(face_confs))}

        metrics: Dict[str, float] = {
            "headYawScore": round(yaw_score, 3),
        }
        if eye_dev is not None:
            metrics["eyeDev"] = round(eye_dev, 3)
        if ear_dev is not None:
            metrics["earDev"] = round(ear_dev, 3)
        if sh_offset is not None:
            metrics["shOffset"] = round(sh_offset, 3)

        # Classification boundaries
        is_fwd = (yaw_score <= 0.35) and (sh_offset is None or sh_offset <= 0.45)
        is_sw = (yaw_score >= 0.45) or (sh_offset is not None and sh_offset >= 0.65)
        is_unc = not is_fwd and not is_sw

        return is_fwd, is_sw, is_unc, round(yaw_score, 3), metrics

    def _evaluate_turned_sideways(
        self,
        box: BoundingBox,
        kp_map: Dict[str, Keypoint],
    ) -> Tuple[bool, float, ActivityEvidence]:
        """
        Evaluates whether a student is turned sideways or facing away from the board.
        Uses head orientation as the PRIMARY signal whenever face landmarks are available.
        Uses torso orientation and foreshortening as supporting evidence or for rear views.
        """
        l_sh = kp_map.get("left_shoulder")
        r_sh = kp_map.get("right_shoulder")
        l_hip = kp_map.get("left_hip")
        r_hip = kp_map.get("right_hip")

        ls_conf = l_sh.confidence if l_sh else 0.0
        rs_conf = r_sh.confidence if r_sh else 0.0
        lh_conf = l_hip.confidence if l_hip else 0.0
        rh_conf = r_hip.confidence if r_hip else 0.0

        both_shoulders_vis = (ls_conf >= 0.20 and rs_conf >= 0.20)
        both_hips_vis = (lh_conf >= 0.20 and rh_conf >= 0.20)
        one_shoulder_vis = (max(ls_conf, rs_conf) >= 0.35 and min(ls_conf, rs_conf) < 0.20)

        # 1. PROFILE VIEW CHECK (One shoulder clearly dominant, opposite occluded)
        if one_shoulder_vis:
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
                    rationale=f"Profile sitting posture: {vis_sh_name} shoulder dominant ({max(ls_conf, rs_conf):.0%}), far shoulder occluded by torso.",
                )
                return True, 0.78, ev

        # 2. TORSO FORESHORTENING CALCULATION
        sh_dx = (r_sh.x - l_sh.x) if (l_sh and r_sh) else 0.0
        sh_dy = (r_sh.y - l_sh.y) if (l_sh and r_sh) else 0.0
        sh_euclid = float(np.hypot(sh_dx, sh_dy)) if both_shoulders_vis else 0.0
        sh_width_x = abs(sh_dx)

        adaptive_floor = max(box.w * 0.08, sh_euclid)
        ratio_sh = (sh_width_x / adaptive_floor) if adaptive_floor > 0 else 1.0

        sh_tilt_deg = abs(float(np.degrees(np.arctan2(sh_dy, sh_dx)))) if both_shoulders_vis else 0.0
        if sh_tilt_deg > 90.0:
            sh_tilt_deg = 180.0 - sh_tilt_deg

        ratio_hip = 1.0
        if both_hips_vis:
            hip_dx = r_hip.x - l_hip.x
            hip_dy = r_hip.y - l_hip.y
            hip_euclid = float(np.hypot(hip_dx, hip_dy))
            hip_floor = max(box.w * 0.06, hip_euclid)
            ratio_hip = abs(hip_dx) / hip_floor
            ratio_torso = 0.6 * ratio_sh + 0.4 * ratio_hip
        else:
            ratio_torso = ratio_sh

        calib = self.board_calibration or WHITEBOARD_DEFAULT_CALIBRATION
        board_cx = (calib.get("x1", 20.0) + calib.get("x2", 80.0)) / 2.0
        board_cy = (calib.get("y1", 5.0) + calib.get("y2", 35.0)) / 2.0
        student_cx = box.x + box.w / 2.0
        student_cy = box.y + box.h / 2.0

        target_vec = np.array([board_cx - student_cx, board_cy - student_cy], dtype=float)
        norm_t = np.linalg.norm(target_vec)
        target_vec = target_vec / norm_t if norm_t > 0 else np.array([0.0, -1.0])

        body_vec = np.array([sh_dy, -sh_dx], dtype=float)
        norm_b = np.linalg.norm(body_vec)
        body_vec = body_vec / norm_b if norm_b > 0 else np.array([0.0, -1.0])
        alignment = float(np.dot(body_vec, target_vec))
        mean_sh_conf = (ls_conf + rs_conf) / 2.0

        # 3. PHYSICAL TORSO FORESHORTENING CHECK (Heavy physical sideways sitting)
        if both_shoulders_vis and ratio_torso < 0.50 and mean_sh_conf >= 0.28:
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

        # 4. PRIMARY HEAD ORIENTATION EVALUATION
        head_fwd, head_sw, head_unc, yaw_score, head_metrics = self._analyze_head_orientation(kp_map, box)

        # Rule A: Forward head -> NOT turned sideways (GREEN candidate)
        if head_fwd is True:
            return False, 0.0, ActivityEvidence()

        # Rule B: Clear sideways head turn -> TURNED SIDEWAYS (ORANGE)
        if head_sw is True:
            ev = ActivityEvidence(
                detectorUsed="YOLOv8n-pose Facial Landmark Yaw",
                observedFeatures=[
                    f"Head rotated sideways ({yaw_score:.2f} rotation deviation)",
                    "Facial landmark lateral asymmetry",
                ],
                geometryMetrics=head_metrics,
                rationale=f"Face clearly rotated sideways (head yaw score {yaw_score:.2f} >= 0.45). Sustained sideways head posture.",
            )
            return True, round(0.75 + min(0.20, (yaw_score - 0.45) * 0.5), 2), ev

        # Rule C: Ambiguous head orientation -> do not force into orange
        if head_unc is True:
            return False, 0.0, ActivityEvidence()

        # 5. REAR-CAMERA VIEW EVALUATIONS (when frontal face is absent)
        if both_shoulders_vis:
            # In rear-camera view (r_sh.x > l_sh.x): Facing away from board
            if sh_dx > 0 and alignment < -0.25 and mean_sh_conf >= 0.28:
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

            # Steep Shoulder Tilt in rear view
            if sh_tilt_deg > 42.0 and ratio_sh < 0.62 and mean_sh_conf >= 0.30:
                ev = ActivityEvidence(
                    detectorUsed="YOLOv8n-pose Shoulder Axis Tilt",
                    observedFeatures=[
                        f"Shoulder axis steeply tilted ({sh_tilt_deg:.1f}°)",
                        f"Torso foreshortened ({ratio_sh:.2f})",
                    ],
                    geometryMetrics={
                        "shoulderTiltDeg": round(sh_tilt_deg, 1),
                        "foreshorteningRatio": round(ratio_sh, 3),
                    },
                    rationale=f"Torso foreshortened sideways: shoulder line tilted {sh_tilt_deg:.1f}° with horizontal compression {ratio_sh:.2f}.",
                )
                return True, 0.80, ev

            # Deviated orientation + foreshortening
            if sh_dx > 0 and alignment < 0.15 and ratio_torso < 0.60 and mean_sh_conf >= 0.28:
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
                    rationale=f"Upper body angled from whiteboard (alignment {alignment:.2f} < 0.15, ratio {ratio_torso:.2f}). Seated turned sideways.",
                )
                return True, 0.78, ev

        return False, 0.0, ActivityEvidence()
'''

content = content[:sw_start] + NEW_HEAD_AND_SIDEWAYS + content[sw_end:]

# ── 3. REPLACE _evaluate_uncertain_posture through _is_facing_left ────────
unc_start_marker = "    def _evaluate_uncertain_posture(\n"
peer_end_marker = "\n    # ---------------------------------------------------------------------------\n    # Temporal Rules"

unc_start = content.find(unc_start_marker)
peer_end = content.find(peer_end_marker)
assert unc_start != -1 and peer_end != -1, "Could not find _evaluate_uncertain_posture markers"

NEW_UNCERTAIN_AND_PEER = '''    def _evaluate_uncertain_posture(
        self,
        box: BoundingBox,
        kp_map: Dict[str, Keypoint],
    ) -> Tuple[bool, float, ActivityEvidence]:
        """
        Determines if observable keypoints are genuinely insufficient or degraded,
        warranting a NEEDS_REVIEW flag rather than a definitive activity classification.
        All geometryMetrics values are strictly floats.
        """
        nose = kp_map.get("nose")
        l_sh = kp_map.get("left_shoulder")
        r_sh = kp_map.get("right_shoulder")
        l_hip = kp_map.get("left_hip")
        r_hip = kp_map.get("right_hip")

        reliable_upper = [
            kp for kp in [nose, l_sh, r_sh, l_hip, r_hip]
            if kp and kp.confidence >= 0.20
        ]

        if len(reliable_upper) < 2:
            ev = ActivityEvidence(
                detectorUsed="YOLOv8n-pose Quality Gate",
                observedFeatures=["Fewer than 2 reliable upper-body keypoints"],
                geometryMetrics={"reliableKeypointsCount": float(len(reliable_upper))},
                rationale="Upper body keypoints heavily occluded or below confidence threshold (insufficient landmarks).",
            )
            return True, 0.50, ev

        # Facial keypoints present but low confidence/occluded
        face_kps = [kp for kp in [nose, kp_map.get("left_eye"), kp_map.get("right_eye")] if kp]
        face_vis = [kp for kp in face_kps if kp.confidence >= 0.20]
        if face_kps and len(face_vis) == 0 and len(reliable_upper) <= 2:
            ev = ActivityEvidence(
                detectorUsed="YOLOv8n-pose Quality Gate",
                observedFeatures=["Facial keypoints heavily occluded or low confidence"],
                geometryMetrics={"reliableUpperCount": float(len(reliable_upper))},
                rationale="Face heavily occluded or below confidence threshold (insufficient landmarks).",
            )
            return True, 0.50, ev

        # Check if head orientation is ambiguous or partially occluded
        head_fwd, head_sw, head_unc, yaw_score, head_metrics = self._analyze_head_orientation(kp_map, box)
        if head_unc and len(reliable_upper) <= 3:
            ev = ActivityEvidence(
                detectorUsed="YOLOv8n-pose Quality Gate",
                observedFeatures=["Head orientation ambiguous or keypoints degraded"],
                geometryMetrics=head_metrics,
                rationale="Face partially occluded or keypoints insufficient to determine head orientation reliably.",
            )
            return True, 0.50, ev

        # Low-confidence shoulder and nose pairing on non-sideways posture
        if (nose and 0.15 <= nose.confidence <= 0.30) and (l_sh and 0.15 <= l_sh.confidence <= 0.30):
            ev = ActivityEvidence(
                detectorUsed="YOLOv8n-pose Quality Gate",
                observedFeatures=["Low confidence or partially occluded keypoints"],
                geometryMetrics={"noseConfidence": float(nose.confidence), "leftShoulderConfidence": float(l_sh.confidence)},
                rationale="Keypoints partially occluded or below confidence threshold.",
            )
            return True, 0.50, ev

        return False, 0.0, ActivityEvidence()

    def _detect_peer_orientations(
        self,
        person_boxes: List[BoundingBox],
    ) -> Dict[str, Dict[str, Any]]:
        """
        Identifies pairs of tracked persons who are:
        1. In spatial proximity (adjacent desks/benches).
        2. Mutually oriented towards each other (converging head/shoulder angles).
        Strictly verifies that neither person is firmly facing the board.
        """
        candidates: Dict[str, Dict[str, Any]] = {}
        if len(person_boxes) < 2:
            return candidates

        for i in range(len(person_boxes)):
            for j in range(i + 1, len(person_boxes)):
                b1 = person_boxes[i]
                b2 = person_boxes[j]
                if not b1.id or not b2.id or not b1.keypoints or not b2.keypoints:
                    continue

                c1_x = b1.x + b1.w / 2.0
                c1_y = b1.y + b1.h / 2.0
                c2_x = b2.x + b2.w / 2.0
                c2_y = b2.y + b2.h / 2.0

                # Check horizontal interaction distance (focused on adjacent desk)
                dx = abs(c1_x - c2_x)
                dy = abs(c1_y - c2_y)
                max_interaction_dx = (b1.w + b2.w) * 1.15
                max_interaction_dy = (b1.h + b2.h) * 0.35

                if dx > max_interaction_dx or dy > max_interaction_dy:
                    continue

                # Determine which person is on the left vs right
                left_person = b1 if c1_x < c2_x else b2
                right_person = b2 if c1_x < c2_x else b1

                # Check head/shoulder orientation convergence
                left_facing_right = self._is_facing_right(left_person)
                right_facing_left = self._is_facing_left(right_person)

                if left_facing_right and right_facing_left:
                    metrics = {"peerDistanceDx": round(dx, 1), "peerDistanceDy": round(dy, 1)}
                    candidates[left_person.id] = {"peerId": right_person.id, "metrics": metrics}
                    candidates[right_person.id] = {"peerId": left_person.id, "metrics": metrics}

        return candidates

    def _is_facing_right(self, box: BoundingBox) -> bool:
        """Determines if a person's upper body / head is genuinely oriented to the right."""
        if not box.keypoints:
            return False
        kp_map = {kp.name: kp for kp in box.keypoints}
        nose = kp_map.get("nose")
        l_sh = kp_map.get("left_shoulder")
        r_sh = kp_map.get("right_shoulder")
        if not (nose and l_sh and r_sh and nose.confidence >= 0.35 and l_sh.confidence >= 0.25 and r_sh.confidence >= 0.25):
            return False

        sh_span = abs(r_sh.x - l_sh.x)
        mid_x = (l_sh.x + r_sh.x) / 2.0
        min_offset = max(3.0, 0.30 * (sh_span / 2.0))
        return (nose.x - mid_x) > min_offset

    def _is_facing_left(self, box: BoundingBox) -> bool:
        """Determines if a person's upper body / head is genuinely oriented to the left."""
        if not box.keypoints:
            return False
        kp_map = {kp.name: kp for kp in box.keypoints}
        nose = kp_map.get("nose")
        l_sh = kp_map.get("left_shoulder")
        r_sh = kp_map.get("right_shoulder")
        if not (nose and l_sh and r_sh and nose.confidence >= 0.35 and l_sh.confidence >= 0.25 and r_sh.confidence >= 0.25):
            return False

        sh_span = abs(r_sh.x - l_sh.x)
        mid_x = (l_sh.x + r_sh.x) / 2.0
        min_offset = max(3.0, 0.30 * (sh_span / 2.0))
        return (mid_x - nose.x) > min_offset
'''

content = content[:unc_start] + NEW_UNCERTAIN_AND_PEER + content[peer_end:]

# ── 4. UPDATE TEMPORAL THRESHOLD ───────────────────────────────────────────
content = content.replace(
    "elif cand_counts.get(ActivityLabel.POSSIBLE_PEER_INTERACTION, 0) >= 5:",
    "elif cand_counts.get(ActivityLabel.POSSIBLE_PEER_INTERACTION, 0) >= 4:"
)
content = content.replace(
    "peer_elapsed >= 0.6 or buffer.current_label == ActivityLabel.POSSIBLE_PEER_INTERACTION:",
    "peer_elapsed >= 0.4 or buffer.current_label == ActivityLabel.POSSIBLE_PEER_INTERACTION:"
)

with open(SERVICE_PATH, "w", encoding="utf-8") as f:
    f.write(content)

print("Successfully applied refined orientation classification fix to service.py")
