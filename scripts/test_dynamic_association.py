import asyncio
import base64
import json
import requests
import websockets

def test_dynamic_track_association():
    base_url = "http://127.0.0.1:8000"
    session_id = "sess_live"

    print("--- 1. Associate stu_4 with anon_001 ---")
    r = requests.post(
        f"{base_url}/api/dataset/track/associate",
        json={
            "session_id": session_id,
            "student_id_or_roll": "4",
            "anonymous_track_id": "anon_001",
            "verified_method": "TEACHER_CONFIRMATION"
        }
    )
    assert r.status_code == 200, f"Failed associate: {r.status_code} {r.text}"
    print("Associate response:", r.json())

    # Verify roster reflects this
    r_att = requests.get(f"{base_url}/api/dataset/attendance/{session_id}")
    roster = {rec["student_id"]: rec for rec in r_att.json()["roster"]}
    stu = roster.get("stu_4")
    assert stu is not None
    assert stu["is_present"] == True
    assert stu["verification_status"] == "VERIFIED"
    assert stu["anonymous_track_id"] == "anon_001"
    print("stu_4 in roster:", stu["name"], stu["verification_status"], stu["anonymous_track_id"])

    print("\n--- 2. Verify WebSocket sends stu_4 verified on anon_001 ---")
    async def run_ws():
        uri = "ws://127.0.0.1:8000/api/ws/detections"
        with open("bus.jpg", "rb") as f:
            img_b64 = base64.b64encode(f.read()).decode("utf-8")

        async with websockets.connect(uri) as ws:
            await ws.recv() # init msg
            await ws.send(json.dumps({
                "type": "frame",
                "frame": "data:image/jpeg;base64," + img_b64,
                "sessionId": session_id,
                "detectPose": True
            }))
            det_msg = json.loads(await ws.recv())
            det_map = {d["id"]: d for d in det_msg["detections"]}
            
            d1 = det_map["anon_001"]
            d2 = det_map["anon_002"]

            print("anon_001:", d1["studentName"], d1["verificationStatus"], d1["isPresent"])
            print("anon_002:", d2["studentName"], d2["verificationStatus"], d2["isPresent"])

            assert d1["verificationStatus"] == "VERIFIED"
            assert d1["studentName"] == stu["name"]
            assert d1["isPresent"] == True

            assert d2["verificationStatus"] == "VERIFIED"
            assert d2["studentName"] == "Prashant"
            assert d2["isPresent"] == True

    asyncio.run(run_ws())

    print("\n--- 3. Clean up: reset stu_4 ---")
    r_reset = requests.post(
        f"{base_url}/api/dataset/attendance/update",
        json={
            "session_id": session_id,
            "student_id": "stu_4",
            "is_present": False,
            "verification_status": "NOT_VERIFIED",
            "anonymous_track_id": None
        }
    )
    assert r_reset.status_code == 200

    # Also delete checkin record for stu_4 to completely restore state
    import sqlite3
    conn = sqlite3.connect("classvision_ai.db")
    c = conn.cursor()
    c.execute("DELETE FROM student_checkins WHERE student_id = 'stu_4' AND session_id = 'sess_live'")
    conn.commit()
    conn.close()

    print("Cleanup completed successfully. Dynamic association test passed!")

if __name__ == "__main__":
    test_dynamic_track_association()
