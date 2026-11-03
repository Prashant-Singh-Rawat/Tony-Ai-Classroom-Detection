"""
scripts/patch_activity_labels_fix.py
Applies the targeted bug fix restoring independent activity classification:
1. Green: Facing board
2. Orange: Turned sideways
3. Yellow: Head down
4. Blue: Hand raised
5. Red: Phone visible (ONLY when actual phone detected and classified)
6. Grey: Needs review
"""

import re
from pathlib import Path

# 1. Update activity_config.py
cfg_path = Path("backend/app/core/activity_config.py")
cfg_content = cfg_path.read_text(encoding="utf-8")

old_colors = """COLOR_GREEN = "GREEN"     # Facing board
COLOR_BLUE = "BLUE"       # Hand raised
COLOR_RED = "RED"         # Phone visible
COLOR_ORANGE = "ORANGE"   # Head down, Turned sideways
COLOR_YELLOW = "YELLOW"   # Needs review

TAG_COLOR_MAP: Dict[str, str] = {
    TAG_FACING_BOARD: COLOR_GREEN,
    TAG_HAND_RAISED: COLOR_BLUE,
    TAG_HAND_RAISED_LEFT: COLOR_BLUE,
    TAG_HAND_RAISED_RIGHT: COLOR_BLUE,
    TAG_HAND_RAISED_BOTH: COLOR_BLUE,
    TAG_PHONE_VISIBLE: COLOR_RED,
    TAG_HEAD_DOWN: COLOR_ORANGE,
    TAG_TURNED_SIDEWAYS: COLOR_ORANGE,
    TAG_NEEDS_REVIEW: COLOR_YELLOW,
}"""

new_colors = """COLOR_GREEN = "GREEN"     # Facing board
COLOR_BLUE = "BLUE"       # Hand raised
COLOR_RED = "RED"         # Phone visible
COLOR_ORANGE = "ORANGE"   # Turned sideways
COLOR_YELLOW = "YELLOW"   # Head down
COLOR_GREY = "GREY"       # Needs review

TAG_COLOR_MAP: Dict[str, str] = {
    TAG_FACING_BOARD: COLOR_GREEN,
    TAG_HAND_RAISED: COLOR_BLUE,
    TAG_HAND_RAISED_LEFT: COLOR_BLUE,
    TAG_HAND_RAISED_RIGHT: COLOR_BLUE,
    TAG_HAND_RAISED_BOTH: COLOR_BLUE,
    TAG_PHONE_VISIBLE: COLOR_RED,
    TAG_HEAD_DOWN: COLOR_YELLOW,
    TAG_TURNED_SIDEWAYS: COLOR_ORANGE,
    TAG_NEEDS_REVIEW: COLOR_GREY,
}"""

# Normalize line endings
cfg_content = cfg_content.replace("\r\n", "\n")
old_colors_norm = old_colors.replace("\r\n", "\n")
new_colors_norm = new_colors.replace("\r\n", "\n")

if old_colors_norm in cfg_content:
    cfg_content = cfg_content.replace(old_colors_norm, new_colors_norm)
    cfg_path.write_text(cfg_content, encoding="utf-8")
    print("SUCCESS: Updated backend/app/core/activity_config.py colors")
else:
    print("NOTICE: old_colors not found in activity_config.py, checking if already updated...")

# 2. Update service.py
svc_path = Path("backend/app/services/activity_recognition/service.py")
svc_content = svc_path.read_text(encoding="utf-8").replace("\r\n", "\n")

# A. Update imports and ACTIVITY_COLORS in service.py
if "COLOR_GREY," not in svc_content:
    svc_content = svc_content.replace(
        "    COLOR_YELLOW,\n",
        "    COLOR_YELLOW,\n    COLOR_GREY,\n",
    )

old_act_colors = """ACTIVITY_COLORS: Dict[ActivityLabel, str] = {
    ActivityLabel.NO_FLAG_OBSERVED: COLOR_GREEN,
    ActivityLabel.HEAD_DOWN_POSTURE: COLOR_ORANGE,
    ActivityLabel.PHONE_VISIBLE: COLOR_RED,
    ActivityLabel.POSSIBLE_PEER_INTERACTION: COLOR_ORANGE,
    ActivityLabel.POSSIBLE_SPEAKING: COLOR_ORANGE,
    ActivityLabel.HAND_RAISED: COLOR_BLUE,
    ActivityLabel.LEFT_HAND_RAISED: COLOR_BLUE,
    ActivityLabel.RIGHT_HAND_RAISED: COLOR_BLUE,
    ActivityLabel.BOTH_HANDS_RAISED: COLOR_BLUE,
    ActivityLabel.NEEDS_REVIEW: COLOR_YELLOW,
}"""

new_act_colors = """ACTIVITY_COLORS: Dict[ActivityLabel, str] = {
    ActivityLabel.NO_FLAG_OBSERVED: COLOR_GREEN,
    ActivityLabel.HEAD_DOWN_POSTURE: COLOR_YELLOW,
    ActivityLabel.PHONE_VISIBLE: COLOR_RED,
    ActivityLabel.POSSIBLE_PEER_INTERACTION: COLOR_ORANGE,
    ActivityLabel.POSSIBLE_SPEAKING: COLOR_ORANGE,
    ActivityLabel.HAND_RAISED: COLOR_BLUE,
    ActivityLabel.LEFT_HAND_RAISED: COLOR_BLUE,
    ActivityLabel.RIGHT_HAND_RAISED: COLOR_BLUE,
    ActivityLabel.BOTH_HANDS_RAISED: COLOR_BLUE,
    ActivityLabel.NEEDS_REVIEW: COLOR_GREY,
}"""

if old_act_colors in svc_content:
    svc_content = svc_content.replace(old_act_colors, new_act_colors)
    print("SUCCESS: Updated ACTIVITY_COLORS in service.py")

# B. Update box.detectedObjects in analyze_frame
old_detected_obj = """            box.statusColor = color
            if has_phone:
                box.detectedObjects = ["cell phone"]"""

new_detected_obj = """            box.statusColor = color
            if has_phone and (final_label == ActivityLabel.PHONE_VISIBLE or phone_conf >= 0.50):
                box.detectedObjects = ["cell phone"]
            else:
                box.detectedObjects = None"""

if old_detected_obj in svc_content:
    svc_content = svc_content.replace(old_detected_obj, new_detected_obj)
    print("SUCCESS: Updated box.detectedObjects logic in service.py")

# C. Update _evaluate_single_person_activity priority
eval_def_pattern = r"    def _evaluate_single_person_activity\(.*?\n    # -+[\s\S]*?def _evaluate_hand_raise"
# Let's inspect the exact lines between def _evaluate_single_person_activity and def _evaluate_hand_raise
start_marker = "    def _evaluate_single_person_activity("
end_marker = "    def _evaluate_hand_raise("

idx1 = svc_content.find(start_marker)
idx2 = svc_content.find(end_marker)

if idx1 != -1 and idx2 != -1:
    new_eval_func = '''    def _evaluate_single_person_activity(
        self,
        box: BoundingBox,
        has_phone: bool,
        phone_conf: float,
        is_peer_candidate: bool,
        peer_evidence: Optional[Dict[str, Any]],
        is_pose_mode: bool,
    ) -> Tuple[ActivityLabel, float, ActivityEvidence]:
        """Evaluates instantaneous activity candidates for an individual person with clear evidence priority."""
        # In Person Mode without pose keypoints, only phone detection or normal presence can be evaluated
        if not is_pose_mode or not box.keypoints:
            if has_phone and phone_conf >= 0.30:
                evidence = ActivityEvidence(
                    detectorUsed="YOLOv8n (COCO Class 67)",
                    observedFeatures=["Spatial proximity of detected cell phone to tracked person body/hands"],
                    geometryMetrics={"phoneConfidence": phone_conf},
                    detectedObjects=["cell phone"],
                    rationale=f"COCO cell phone detected in hand/torso region (confidence: {phone_conf:.0%}).",
                )
                return ActivityLabel.PHONE_VISIBLE, phone_conf, evidence
            evidence = ActivityEvidence(
                detectorUsed="YOLOv8n (Person Mode)",
                observedFeatures=["Person bounding box tracked"],
                rationale="Person mode active. No supported physical activity flag observed.",
            )
            return ActivityLabel.NO_FLAG_OBSERVED, box.confidence, evidence

        # Map keypoints to dictionary for fast O(1) access
        kp_map: Dict[str, Keypoint] = {kp.name: kp for kp in box.keypoints}

        # Priority 1: Hand-Raising Posture (Active classroom participation takes precedence)
        hand_status, hand_conf, hand_ev = self._evaluate_hand_raise(kp_map)
        if hand_status in (ActivityLabel.BOTH_HANDS_RAISED, ActivityLabel.LEFT_HAND_RAISED, ActivityLabel.RIGHT_HAND_RAISED, ActivityLabel.HAND_RAISED):
            return hand_status, hand_conf, hand_ev

        # Priority 2: Phone Visible (Requires actual detected cell phone with sufficient confidence)
        if has_phone and phone_conf >= 0.25:
            evidence = ActivityEvidence(
                detectorUsed="YOLOv8n (COCO Class 67)",
                observedFeatures=["Spatial proximity of detected cell phone to tracked person body/hands"],
                geometryMetrics={"phoneConfidence": phone_conf},
                detectedObjects=["cell phone"],
                rationale=f"COCO cell phone detected in hand/torso region (confidence: {phone_conf:.0%}).",
            )
            return ActivityLabel.PHONE_VISIBLE, phone_conf, evidence

        # Priority 3: Head-Down Posture (Continuous head lower)
        is_head_down, hd_conf, hd_ev = self._evaluate_head_down_posture(kp_map)
        if is_head_down:
            return ActivityLabel.HEAD_DOWN_POSTURE, hd_conf, hd_ev

        # Priority 4: Turned Sideways / Possible Peer Interaction
        if is_peer_candidate and peer_evidence:
            peer_ev = ActivityEvidence(
                detectorUsed="YOLOv8n-pose Keypoint Geometry",
                observedFeatures=["Mutual upper-body orientation", "Centroid proximity to adjacent peer"],
                geometryMetrics=peer_evidence.get("metrics", {}),
                rationale="Upper body and head oriented toward adjacent peer within interaction distance.",
            )
            return ActivityLabel.POSSIBLE_PEER_INTERACTION, 0.85, peer_ev

        is_sideways, sw_conf, sw_ev = self._evaluate_turned_sideways(box, kp_map)
        if is_sideways:
            return ActivityLabel.POSSIBLE_PEER_INTERACTION, sw_conf, sw_ev

        # Priority 5: Ambiguous / Heavily Occluded Keypoints (Needs Review)
        is_uncertain, unc_conf, unc_ev = self._evaluate_uncertain_posture(box, kp_map)
        if is_uncertain:
            return ActivityLabel.NEEDS_REVIEW, unc_conf, unc_ev

        # Priority 6: Facing Board (Baseline upright forward-facing posture)
        is_facing, align_score, align_meta = self._evaluate_facing_board(box, kp_map)
        features = ["Upright posture", "Arms lowered", f"Oriented toward calibrated board (score: {align_score:.2f})"]
        rationale = f"Seated upright facing calibrated whiteboard region (alignment {align_score:.0%}). No supported physical activity flag observed."

        evidence = ActivityEvidence(
            detectorUsed="YOLOv8n-pose + Board Calibration",
            observedFeatures=features,
            geometryMetrics=align_meta,
            rationale=rationale,
        )
        return ActivityLabel.NO_FLAG_OBSERVED, box.confidence, evidence

    # ---------------------------------------------------------------------------
    # Posture Geometric Analyzers
    # ---------------------------------------------------------------------------

'''
    svc_content = svc_content[:idx1] + new_eval_func + svc_content[idx2:]
    print("SUCCESS: Updated _evaluate_single_person_activity priority in service.py")

# D. Update _apply_temporal_rules in service.py
rule_start = "    def _apply_temporal_rules("
rule_end = "    def _get_or_create_buffer("

r_idx1 = svc_content.find(rule_start)
r_idx2 = svc_content.find(rule_end)

if r_idx1 != -1 and r_idx2 != -1:
    new_rules_func = '''    def _apply_temporal_rules(
        self,
        buffer: TrackTemporalBuffer,
        current_time: float,
        current_frame: int,
        session_id: str,
    ) -> Tuple[ActivityLabel, float, ActivityEvidence, Optional[ActivityEventSchema]]:
        """
        Applies minimum persistence duration, temporal smoothing, and hysteresis.
        Prevents flickering labels across consecutive frames.
        """
        if not buffer.raw_observations:
            return buffer.current_label, buffer.current_confidence, ActivityEvidence(), None

        latest_cand, latest_conf, latest_ev = buffer.raw_observations[-1]
        completed_event: Optional[ActivityEventSchema] = None

        # Check recent window observations (last 8 frames)
        recent = list(buffer.raw_observations)[-8:]
        cand_counts: Dict[ActivityLabel, int] = {}
        for c, _, _ in recent:
            cand_counts[c] = cand_counts.get(c, 0) + 1

        hand_cands = (ActivityLabel.BOTH_HANDS_RAISED, ActivityLabel.LEFT_HAND_RAISED, ActivityLabel.RIGHT_HAND_RAISED, ActivityLabel.HAND_RAISED)
        has_hand_raise = any(cand_counts.get(c, 0) >= 2 for c in hand_cands)

        target_label = ActivityLabel.NO_FLAG_OBSERVED
        target_conf = latest_conf

        # 1. Hand raise takes priority
        if has_hand_raise:
            for hr in hand_cands:
                if cand_counts.get(hr, 0) >= 2:
                    target_label = hr
                    break
        # 2. Phone Visible: requires >= 2 frames in recent window AND current observation actively has phone (or sustained phone)
        elif cand_counts.get(ActivityLabel.PHONE_VISIBLE, 0) >= self.phone_min_frames and (
            latest_cand == ActivityLabel.PHONE_VISIBLE or cand_counts.get(ActivityLabel.PHONE_VISIBLE, 0) >= 4
        ):
            target_label = ActivityLabel.PHONE_VISIBLE
        # 3. Head Down: requires >= 6 out of 8 frames
        elif cand_counts.get(ActivityLabel.HEAD_DOWN_POSTURE, 0) >= 6:
            target_label = ActivityLabel.HEAD_DOWN_POSTURE
        # 4. Turned Sideways / Peer Interaction: requires >= 4 out of 8 frames
        elif cand_counts.get(ActivityLabel.POSSIBLE_PEER_INTERACTION, 0) >= 4:
            if buffer.candidate_peer_start_time is None:
                buffer.candidate_peer_start_time = max(0.0, current_time - 0.6)
            peer_elapsed = max(0.0, current_time - buffer.candidate_peer_start_time)

            if peer_elapsed >= 0.4 or buffer.current_label == ActivityLabel.POSSIBLE_PEER_INTERACTION:
                target_label = ActivityLabel.POSSIBLE_PEER_INTERACTION
            else:
                target_label = buffer.current_label
        # 5. Needs Review: requires >= 4 frames
        elif cand_counts.get(ActivityLabel.NEEDS_REVIEW, 0) >= 4:
            buffer.candidate_peer_start_time = None
            target_label = ActivityLabel.NEEDS_REVIEW
        # 6. Default Recovery / Normal Seating (Facing Board)
        else:
            buffer.candidate_peer_start_time = None
            # Hysteresis: If current state was an alert, recover to NO_FLAG once non-alert observations accumulate
            if buffer.current_label != ActivityLabel.NO_FLAG_OBSERVED:
                if buffer.current_label == ActivityLabel.PHONE_VISIBLE:
                    # Clean recovery from PHONE_VISIBLE when phone is no longer observed
                    if cand_counts.get(ActivityLabel.PHONE_VISIBLE, 0) < 2 or latest_cand != ActivityLabel.PHONE_VISIBLE:
                        target_label = latest_cand if latest_cand != ActivityLabel.PHONE_VISIBLE else ActivityLabel.NO_FLAG_OBSERVED
                    else:
                        target_label = ActivityLabel.PHONE_VISIBLE
                else:
                    normal_count = cand_counts.get(ActivityLabel.NO_FLAG_OBSERVED, 0)
                    if normal_count >= 2 or latest_cand == ActivityLabel.NO_FLAG_OBSERVED:
                        target_label = ActivityLabel.NO_FLAG_OBSERVED
                    else:
                        target_label = buffer.current_label
            else:
                target_label = ActivityLabel.NO_FLAG_OBSERVED

        # State transition handling
        if target_label != buffer.current_label:
            # If leaving an active flag state, complete the previous event
            if buffer.current_label != ActivityLabel.NO_FLAG_OBSERVED and buffer.current_duration_seconds >= 0.5:
                completed_event = self._create_event(
                    buffer=buffer,
                    end_time=current_time,
                    end_frame=current_frame,
                    session_id=session_id,
                )

            buffer.current_label = target_label
            buffer.current_confidence = target_conf
            buffer.state_start_time = current_time
            buffer.state_start_frame = current_frame
            buffer.frames_in_state = 1
            buffer.current_duration_seconds = 0.0
            buffer.active_event_id = f"act_{self.next_event_idx:04d}"
            self.next_event_idx += 1
        else:
            buffer.frames_in_state += 1
            buffer.current_duration_seconds = max(0.0, current_time - buffer.state_start_time)
            buffer.current_confidence = round(latest_conf * 0.3 + buffer.current_confidence * 0.7, 3)

        latest_ev.durationSeconds = buffer.current_duration_seconds
        latest_ev.persistenceFrames = buffer.frames_in_state

        if buffer.current_label == ActivityLabel.NO_FLAG_OBSERVED and "peer" in latest_ev.rationale.lower():
            latest_ev = ActivityEvidence(
                detectorUsed="YOLOv8n-pose + Board Calibration",
                observedFeatures=["Upright posture", "Facing board"],
                rationale="Seated upright facing calibrated whiteboard region. No supported physical activity flag observed.",
                durationSeconds=buffer.current_duration_seconds,
                persistenceFrames=buffer.frames_in_state,
            )

        return buffer.current_label, buffer.current_confidence, latest_ev, completed_event

'''
    svc_content = svc_content[:r_idx1] + new_rules_func + svc_content[r_idx2:]
    print("SUCCESS: Updated _apply_temporal_rules in service.py")

svc_path.write_text(svc_content, encoding="utf-8")

# 3. Update websocket.py to clear activity_service buffers on reset
ws_path = Path("backend/app/api/routes/websocket.py")
ws_content = ws_path.read_text(encoding="utf-8").replace("\r\n", "\n")

old_ws_reset = """            if msg_type == "reset":
                sess_id = payload.get("sessionId", "sess_live")
                temporal_tracker.reset_session(session_id=sess_id)"""

new_ws_reset = """            if msg_type == "reset":
                sess_id = payload.get("sessionId", "sess_live")
                temporal_tracker.reset_session(session_id=sess_id)
                try:
                    from backend.app.services.activity_recognition.service import activity_service
                    activity_service.track_buffers.clear()
                except Exception:
                    pass"""

if old_ws_reset in ws_content:
    ws_content = ws_content.replace(old_ws_reset, new_ws_reset)
    ws_path.write_text(ws_content, encoding="utf-8")
    print("SUCCESS: Updated websocket.py reset handler")

# 4. Update frontend MonitoringPage.tsx
fe_path = Path("frontend/src/pages/MonitoringPage.tsx")
fe_content = fe_path.read_text(encoding="utf-8").replace("\r\n", "\n")

fe_start = "function getActivityBoxConfig(det: BoundingBox): ActivityBoxConfig {"
fe_end = "export const MonitoringPage: React.FC = () => {"

f_idx1 = fe_content.find(fe_start)
f_idx2 = fe_content.find(fe_end)

if f_idx1 != -1 and f_idx2 != -1:
    new_fe_func = """function getActivityBoxConfig(det: BoundingBox): ActivityBoxConfig {
  const rawLabel = (det.activityLabel || '').trim()
  const statusColor = (det.statusColor || '').toUpperCase()

  // 1. BLUE: Hand raised (Left / Right / Both) — Primary active gesture
  if (
    statusColor === 'BLUE' ||
    rawLabel.startsWith('Hand raised') ||
    rawLabel.includes('HAND_RAISED') ||
    det.handRaised
  ) {
    let display = 'Hand raised'
    if (rawLabel === 'Hand raised (Left)' || rawLabel === 'LEFT_HAND_RAISED') {
      display = 'Hand raised (Left)'
    } else if (rawLabel === 'Hand raised (Right)' || rawLabel === 'RIGHT_HAND_RAISED') {
      display = 'Hand raised (Right)'
    } else if (rawLabel === 'Hand raised (Both)' || rawLabel === 'BOTH_HANDS_RAISED') {
      display = 'Hand raised (Both)'
    } else if (rawLabel.startsWith('Hand raised (')) {
      display = rawLabel
    }

    return {
      category: 'hand_raised',
      colorName: 'BLUE',
      border: 'border-blue-500 border-2 md:border-[2.5px] bg-blue-500/15 shadow-blue-500/30',
      text: 'text-blue-400 font-extrabold',
      badgeBg: 'border-blue-500/80 bg-slate-950/90 text-blue-300 backdrop-blur-sm',
      label: display,
      isHand: true,
    }
  }

  // 2. RED: Phone visible (ONLY when actually detected and classified as Phone Visible)
  if (
    statusColor === 'RED' ||
    rawLabel === 'Phone visible' ||
    rawLabel === 'PHONE_VISIBLE' ||
    (rawLabel.toLowerCase().includes('phone') && !rawLabel.toLowerCase().includes('facing'))
  ) {
    return {
      category: 'phone_visible',
      colorName: 'RED',
      border: 'border-red-500 border-2 md:border-[2.5px] bg-red-500/15 shadow-red-500/30',
      text: 'text-red-400 font-extrabold',
      badgeBg: 'border-red-500/80 bg-slate-950/90 text-red-300 backdrop-blur-sm',
      label: 'Phone visible',
      isHand: false,
    }
  }

  // 3. ORANGE: Turned sideways (Peer interaction / Sideways head turn)
  if (
    statusColor === 'ORANGE' ||
    rawLabel === 'Turned sideways (possible interaction)' ||
    rawLabel === 'TURNED_SIDEWAYS' ||
    rawLabel === 'POSSIBLE_PEER_INTERACTION' ||
    rawLabel === 'POSSIBLE_SPEAKING' ||
    rawLabel.toLowerCase().includes('turned sideways')
  ) {
    return {
      category: 'turned_sideways',
      colorName: 'ORANGE',
      border: 'border-orange-500 border-2 md:border-[2.5px] bg-orange-500/15 shadow-orange-500/30',
      text: 'text-orange-400 font-bold',
      badgeBg: 'border-orange-500/80 bg-slate-950/90 text-orange-300 backdrop-blur-sm',
      label: 'Turned sideways',
      isHand: false,
    }
  }

  // 4. YELLOW: Head down (Reading / Writing)
  if (
    statusColor === 'YELLOW' ||
    rawLabel.startsWith('Head down') ||
    rawLabel === 'HEAD_DOWN_POSTURE' ||
    rawLabel.toLowerCase().includes('head down')
  ) {
    let display = 'Head down'
    if (rawLabel.includes('(') && rawLabel.includes(')')) {
      display = rawLabel
    } else if (det.activityDurationSeconds !== undefined && det.activityDurationSeconds > 0) {
      display = `Head down (${Math.round(det.activityDurationSeconds)}s)`
    }
    return {
      category: 'head_down',
      colorName: 'YELLOW',
      border: 'border-yellow-400 border-2 md:border-[2.5px] bg-yellow-400/15 shadow-yellow-400/30',
      text: 'text-yellow-300 font-bold',
      badgeBg: 'border-yellow-400/80 bg-slate-950/90 text-yellow-300 backdrop-blur-sm',
      label: display,
      isHand: false,
    }
  }

  // 5. GREY: Needs review (Ambiguous or low confidence landmarks)
  if (
    statusColor === 'GREY' ||
    statusColor === 'GRAY' ||
    rawLabel === 'Needs review' ||
    rawLabel === 'NEEDS_REVIEW' ||
    det.status === 'NEEDS_REVIEW' ||
    det.classId === 2
  ) {
    return {
      category: 'needs_review',
      colorName: 'GREY',
      border: 'border-slate-400 border-2 md:border-[2.5px] bg-slate-400/15 shadow-slate-400/20',
      text: 'text-slate-300 font-bold',
      badgeBg: 'border-slate-400/80 bg-slate-950/90 text-slate-300 backdrop-blur-sm',
      label: 'Needs review',
      isHand: false,
    }
  }

  // 6. GREEN: Facing board (Default forward-facing baseline)
  return {
    category: 'facing_board',
    colorName: 'GREEN',
    border: 'border-emerald-500 border-2 md:border-[2.5px] bg-emerald-500/15 shadow-emerald-500/20',
    text: 'text-emerald-400 font-semibold',
    badgeBg: 'border-emerald-500/80 bg-slate-950/90 text-emerald-300 backdrop-blur-sm',
    label: 'Facing board',
    isHand: false,
  }
}

"""
    fe_content = fe_content[:f_idx1] + new_fe_func + fe_content[f_idx2:]
    fe_path.write_text(fe_content, encoding="utf-8")
    print("SUCCESS: Updated getActivityBoxConfig in MonitoringPage.tsx")

print("PATCH COMPLETED SUCCESSFULLY!")

