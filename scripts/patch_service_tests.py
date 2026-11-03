"""
patch_service_tests.py
Fixes 3 failing unit tests in _evaluate_turned_sideways:
 1. Restore foreshortening floor to max(12.0, sh_euclid) and threshold to 0.58
 2. Restore hip floor to max(10.0, hip_euclid)
 3. Add reversed-shoulder facing-away check before foreshortening check
 4. Add shoulder-tilt check (32 deg, ratio < 0.72) after foreshortening check
"""

import sys

path = "backend/app/services/activity_recognition/service.py"
with open(path, "r", newline="") as f:
    content = f.read()

original = content

# ---- PATCH 1: Fix sh_floor back to max(12.0, sh_euclid) ----
old1 = (
    "        # 2. TORSO FORESHORTENING CALCULATION\r\n"
    "        sh_dx = (r_sh.x - l_sh.x) if (l_sh and r_sh) else 0.0\r\n"
    "        sh_dy = (r_sh.y - l_sh.y) if (l_sh and r_sh) else 0.0\r\n"
    "        sh_euclid = float(np.hypot(sh_dx, sh_dy)) if both_shoulders_vis else 0.0\r\n"
    "        sh_width_x = abs(sh_dx)\r\n"
    "\r\n"
    "        adaptive_floor = max(box.w * 0.08, sh_euclid)\r\n"
    "        ratio_sh = (sh_width_x / adaptive_floor) if adaptive_floor > 0 else 1.0"
)
new1 = (
    "        # 2. TORSO GEOMETRY CALCULATION\r\n"
    "        sh_dx = (r_sh.x - l_sh.x) if (l_sh and r_sh) else 0.0\r\n"
    "        sh_dy = (r_sh.y - l_sh.y) if (l_sh and r_sh) else 0.0\r\n"
    "        sh_euclid = float(np.hypot(sh_dx, sh_dy)) if both_shoulders_vis else 0.0\r\n"
    "        sh_width_x = abs(sh_dx)\r\n"
    "\r\n"
    "        # Fixed minimum floor (12px) consistent with original calibration\r\n"
    "        sh_floor = max(12.0, sh_euclid)\r\n"
    "        ratio_sh = (sh_width_x / sh_floor) if sh_floor > 0 else 1.0"
)
if old1 not in content:
    print("ERROR: PATCH 1 target not found")
    sys.exit(1)
content = content.replace(old1, new1, 1)
print("PATCH 1 applied: foreshortening floor restored to max(12.0, sh_euclid)")

# ---- PATCH 2: Fix hip floor ----
old2 = (
    "            hip_floor = max(box.w * 0.06, hip_euclid)\r\n"
    "            ratio_hip = abs(hip_dx) / hip_floor"
)
new2 = (
    "            hip_floor = max(10.0, hip_euclid)\r\n"
    "            ratio_hip = abs(hip_dx) / hip_floor"
)
if old2 not in content:
    print("ERROR: PATCH 2 target not found")
    sys.exit(1)
content = content.replace(old2, new2, 1)
print("PATCH 2 applied: hip floor restored to max(10.0, hip_euclid)")

# ---- PATCH 3: Replace single foreshortening check with facing-away + foreshortening + tilt ----
old3 = (
    "        # 3. PHYSICAL TORSO FORESHORTENING CHECK (Heavy physical sideways sitting)\r\n"
    "        if both_shoulders_vis and ratio_torso < 0.50 and mean_sh_conf >= 0.28:\r\n"
    "            ev = ActivityEvidence(\r\n"
    "                detectorUsed=\"YOLOv8n-pose Torso Foreshortening\",\r\n"
    "                observedFeatures=[\r\n"
    "                    \"Horizontal shoulder span foreshortened\",\r\n"
    "                    f\"Torso foreshortening ratio {ratio_torso:.2f} < 0.50\",\r\n"
    "                ],\r\n"
    "                geometryMetrics={\r\n"
    "                    \"foreshorteningRatio\": round(ratio_torso, 3),\r\n"
    "                    \"alignmentScore\": round(alignment, 3),\r\n"
    "                },\r\n"
    "                rationale=f\"Torso foreshortened sideways (ratio: {ratio_torso:.2f} < 0.50). Seated sideways in desk.\",\r\n"
    "            )\r\n"
    "            return True, 0.82, ev"
)
new3 = (
    "        # 3a. FACING AWAY: reversed shoulder order means person turned away from board.\r\n"
    "        # Left shoulder appearing screen-right of right shoulder is a definitive body-level signal\r\n"
    "        # that overrides head-only evaluation.\r\n"
    "        if both_shoulders_vis and sh_dx < -8.0 and mean_sh_conf >= 0.28:\r\n"
    "            ev = ActivityEvidence(\r\n"
    "                detectorUsed=\"YOLOv8n-pose Shoulder Order\",\r\n"
    "                observedFeatures=[\r\n"
    "                    \"Reversed shoulder order: person facing away from board\",\r\n"
    "                    f\"sh_dx = {sh_dx:.1f} px (left shoulder screen-right of right shoulder)\",\r\n"
    "                ],\r\n"
    "                geometryMetrics={\r\n"
    "                    \"shoulderDx\": round(sh_dx, 2),\r\n"
    "                    \"alignmentScore\": round(alignment, 3),\r\n"
    "                },\r\n"
    "                rationale=f\"Person facing away from classroom board (reversed shoulder order, sh_dx={sh_dx:.1f} px).\",\r\n"
    "            )\r\n"
    "            return True, round(mean_sh_conf, 2), ev\r\n"
    "\r\n"
    "        # 3b. TORSO FORESHORTENING CHECK (significant body yaw compresses shoulder span)\r\n"
    "        if both_shoulders_vis and ratio_torso < 0.58 and mean_sh_conf >= 0.28:\r\n"
    "            ev = ActivityEvidence(\r\n"
    "                detectorUsed=\"YOLOv8n-pose Torso Foreshortening\",\r\n"
    "                observedFeatures=[\r\n"
    "                    \"Horizontal shoulder span foreshortened\",\r\n"
    "                    f\"Torso foreshortening ratio {ratio_torso:.2f} < 0.58\",\r\n"
    "                ],\r\n"
    "                geometryMetrics={\r\n"
    "                    \"foreshorteningRatio\": round(ratio_torso, 3),\r\n"
    "                    \"alignmentScore\": round(alignment, 3),\r\n"
    "                },\r\n"
    "                rationale=f\"Torso foreshortened sideways (foreshortening ratio: {ratio_torso:.2f} < 0.58). Seated sideways in desk.\",\r\n"
    "            )\r\n"
    "            return True, 0.82, ev\r\n"
    "\r\n"
    "        # 3c. STEEP SHOULDER TILT (significant yaw angle visible via shoulder elevation)\r\n"
    "        if both_shoulders_vis and sh_tilt_deg > 32.0 and ratio_sh < 0.72 and mean_sh_conf >= 0.28:\r\n"
    "            ev = ActivityEvidence(\r\n"
    "                detectorUsed=\"YOLOv8n-pose Shoulder Axis Tilt\",\r\n"
    "                observedFeatures=[\r\n"
    "                    f\"Shoulder axis tilted ({sh_tilt_deg:.1f} deg)\",\r\n"
    "                    f\"Torso foreshortened ({ratio_sh:.2f})\",\r\n"
    "                ],\r\n"
    "                geometryMetrics={\r\n"
    "                    \"shoulderTiltDeg\": round(sh_tilt_deg, 1),\r\n"
    "                    \"foreshorteningRatio\": round(ratio_sh, 3),\r\n"
    "                },\r\n"
    "                rationale=f\"Torso foreshortened sideways: shoulder line tilted {sh_tilt_deg:.1f} deg with horizontal compression {ratio_sh:.2f}.\",\r\n"
    "            )\r\n"
    "            return True, 0.80, ev"
)
if old3 not in content:
    print("ERROR: PATCH 3 target not found")
    sys.exit(1)
content = content.replace(old3, new3, 1)
print("PATCH 3 applied: facing-away + foreshortening(0.58) + tilt checks restored")

# ---- PATCH 4: Remove duplicate tilt check in rear-camera section ----
old4 = (
    "            # Steep Shoulder Tilt in rear view\r\n"
    "            if sh_tilt_deg > 42.0 and ratio_sh < 0.62 and mean_sh_conf >= 0.30:\r\n"
    "                ev = ActivityEvidence(\r\n"
    "                    detectorUsed=\"YOLOv8n-pose Shoulder Axis Tilt\",\r\n"
    "                    observedFeatures=[\r\n"
    "                        f\"Shoulder axis steeply tilted ({sh_tilt_deg:.1f}\u00b0)\",\r\n"
    "                        f\"Torso foreshortened ({ratio_sh:.2f})\",\r\n"
    "                    ],\r\n"
    "                    geometryMetrics={\r\n"
    "                        \"shoulderTiltDeg\": round(sh_tilt_deg, 1),\r\n"
    "                        \"foreshorteningRatio\": round(ratio_sh, 3),\r\n"
    "                    },\r\n"
    "                    rationale=f\"Torso foreshortened sideways: shoulder line tilted {sh_tilt_deg:.1f}\u00b0 with horizontal compression {ratio_sh:.2f}.\",\r\n"
    "                )\r\n"
    "                return True, 0.80, ev\r\n"
    "\r\n"
    "            # Deviated orientation + foreshortening"
)
new4 = (
    "            # Deviated orientation + foreshortening"
)
if old4 in content:
    content = content.replace(old4, new4, 1)
    print("PATCH 4 applied: removed duplicate tilt check from rear-camera section")
else:
    print("PATCH 4 skipped: duplicate tilt check not present")

with open(path, "w", newline="") as f:
    f.write(content)

if content != original:
    print("\nAll patches applied and file saved successfully.")
else:
    print("\nWARNING: Content unchanged!")

