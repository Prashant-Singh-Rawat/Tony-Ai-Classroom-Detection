import asyncio
import base64
import json
import requests
import websockets

def test_full_e2e_verification_flow():
    base_url = "http://127.0.0.1:8000"

    print("--- 1. Testing GET /api/dataset/attendance/sess_live ---")
    r = requests.get(f"{base_url}/api/dataset/attendance/sess_live")
    assert r.status_code == 200, f"Failed GET attendance: {r.status_code}"
    att_data = r.json()

    print(f"Total students: {att_data['total_students']}")
    print(f"Present count: {att_data['present_count']}")
    print(f"Verified count: {att_data['verified_count']}")

    assert att_data["total_students"] == 49, f"Expected 49 students, got {att_data['total_students']}"
    assert att_data["present_count"] == 1, f"Expected 1 present student, got {att_data['present_count']}"
    assert att_data["verified_count"] == 1, f"Expected 1 verified student, got {att_data['verified_count']}"

    roster = {rec["student_id"]: rec for rec in att_data["roster"]}
    prashant_rec = roster.get("stu_18")
    assert prashant_rec is not None, "Prashant record stu_18 not found in roster"
    print("Prashant record:", prashant_rec)
    assert prashant_rec["is_present"] == True, f"Prashant should be present, got {prashant_rec['is_present']}"
    assert prashant_rec["verification_status"] == "VERIFIED", f"Prashant should be VERIFIED, got {prashant_rec['verification_status']}"
    assert prashant_rec["anonymous_track_id"] == "anon_002", f"Prashant should be linked to anon_002, got {prashant_rec['anonymous_track_id']}"

    stu19_rec = roster.get("stu_19")
    assert stu19_rec is not None, "Student 19 record not found"
    assert stu19_rec["is_present"] == False, f"stu_19 should NOT be present, got {stu19_rec['is_present']}"

    print("\n--- 2. Testing WebSocket Frame & Detection Verification ---")
    async def run_ws():
        uri = "ws://127.0.0.1:8000/api/ws/detections"
        with open("bus.jpg", "rb") as f:
            img_b64 = base64.b64encode(f.read()).decode("utf-8")

        async with websockets.connect(uri) as ws:
            init_msg = json.loads(await ws.recv())
            assert init_msg["type"] in ("detections", "status")

            # Send live frame
            await ws.send(json.dumps({
                "type": "frame",
                "frame": "data:image/jpeg;base64," + img_b64,
                "sessionId": "sess_live",
                "detectPose": True
            }))

            det_msg = json.loads(await ws.recv())
            assert det_msg["type"] == "detections"
            assert det_msg["status"] == "REAL_PROCESSING"

            detections = det_msg["detections"]
            print(f"Received {len(detections)} detections from WebSocket")

            det_map = {d["id"]: d for d in detections}
            anon_002 = det_map.get("anon_002")
            assert anon_002 is not None, "anon_002 not found in detections"
            print("anon_002 detection:", {
                "id": anon_002["id"],
                "studentName": anon_002["studentName"],
                "rollNo": anon_002["rollNo"],
                "verificationStatus": anon_002["verificationStatus"],
                "isPresent": anon_002["isPresent"],
                "statusColor": anon_002["statusColor"],
            })

            assert anon_002["studentName"] == "Prashant"
            assert anon_002["rollNo"] == "18"
            assert anon_002["verificationStatus"] == "VERIFIED"
            assert anon_002["isPresent"] == True
            assert anon_002["statusColor"] == "GREEN"

            # Check unverified track anon_001
            anon_001 = det_map.get("anon_001")
            if anon_001:
                print("anon_001 detection:", {
                    "id": anon_001["id"],
                    "studentName": anon_001["studentName"],
                    "verificationStatus": anon_001["verificationStatus"],
                    "isPresent": anon_001["isPresent"],
                })
                assert anon_001["verificationStatus"] == "NOT_IDENTIFIED"
                assert anon_001["isPresent"] == False

    asyncio.run(run_ws())
    print("\nALL VERIFICATIONS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    test_full_e2e_verification_flow()
