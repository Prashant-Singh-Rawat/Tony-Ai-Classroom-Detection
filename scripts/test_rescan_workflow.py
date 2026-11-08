import base64
import json
import urllib.request
import sqlite3

def run_rescan_test():
    print("=== TESTING PHOTO RESCAN & TEMPLATE UPDATE WORKFLOW ===")
    
    # 1. Load actual frontal photo for stu_18
    with open("data/student_photos/stu_18/frontal.jpg", "rb") as f:
        img_bytes = f.read()
    b64_img = f"data:image/jpeg;base64,{base64.b64encode(img_bytes).decode('ascii')}"

    # 2. Test POST /api/dataset/student/rescan-photos
    print("\n1. Testing POST /api/dataset/student/rescan-photos ...")
    req_data = {
        "student_id": "stu_18",
        "photo_base64": b64_img,
        "operator": "TEACHER_RESCAN",
        "notes": "Testing rescan without name 'time' is not defined error",
    }
    req = urllib.request.Request(
        "http://127.0.0.1:8000/api/dataset/student/rescan-photos",
        data=json.dumps(req_data).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            print("  Response 200 OK:")
            print("  Status:", data.get("status"))
            print("  Message:", data.get("message"))
            print("  Updated photos:", data.get("updated_photos"))
    except urllib.error.HTTPError as e:
        print(f"  HTTPError {e.code}: {e.read().decode('utf-8')}")
        return False
    except Exception as e:
        print(f"  Exception: {e}")
        return False

    # 3. Test POST /api/face/rescan
    print("\n2. Testing POST /api/face/rescan ...")
    face_req_data = {
        "student_id": "stu_18",
        "photo_frontal_base64": b64_img,
        "photo_base64": b64_img,
        "authorized_by": "INSTRUCTOR",
        "reason": "Routine reference update live verification",
    }
    req2 = urllib.request.Request(
        "http://127.0.0.1:8000/api/face/rescan",
        data=json.dumps(face_req_data).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(req2) as resp:
            data2 = json.loads(resp.read().decode("utf-8"))
            print("  Response 200 OK:")
            print("  Status:", data2.get("status"))
            print("  Message:", data2.get("message"))
            print("  Similarity:", data2.get("comparative_similarity"))
            print("  Data:", data2.get("data"))
    except urllib.error.HTTPError as e:
        print(f"  HTTPError {e.code}: {e.read().decode('utf-8')}")
        return False
    except Exception as e:
        print(f"  Exception: {e}")
        return False

    # 4. Verify Database Records
    print("\n3. Verifying Database Integrity in classvision_ai.db ...")
    conn = sqlite3.connect("classvision_ai.db")
    c = conn.cursor()

    # Student integrity
    c.execute("SELECT id, name, roll_no, photo_url FROM students WHERE id='stu_18'")
    row = c.fetchone()
    print(f"  Student: id={row[0]}, name={row[1]}, roll_no={row[2]}, photo_url={row[3]}")
    assert row[0] == "stu_18"
    assert row[2] == "18"

    # Photo History
    c.execute("SELECT id, student_id, photo_type, version, file_path FROM student_photo_history WHERE student_id='stu_18' ORDER BY version DESC LIMIT 3")
    photo_hist = c.fetchall()
    print(f"  Recent Photo History ({len(photo_hist)} records):")
    for ph in photo_hist:
        print(f"    id={ph[0]}, type={ph[1]}, v={ph[3]}, path={ph[4]}")

    # Face Templates
    c.execute("SELECT id, student_id, version, is_active, quality_score FROM face_template_records WHERE student_id='stu_18' ORDER BY version DESC LIMIT 3")
    templates = c.fetchall()
    print(f"  Recent Face Templates ({len(templates)} records):")
    for t in templates:
        print(f"    id={t[0]}, v={t[2]}, is_active={bool(t[3])}, quality={t[4]}")

    # Active template count for stu_18
    c.execute("SELECT count(*) FROM face_template_records WHERE student_id='stu_18' AND is_active=1")
    active_cnt = c.fetchone()[0]
    print(f"  Active frontal templates for stu_18: {active_cnt} (must be 1)")
    assert active_cnt == 1

    # Face Rescan History
    c.execute("SELECT id, student_id, angle, similarity_with_previous, approved_by, reason FROM face_rescan_history WHERE student_id='stu_18' ORDER BY id DESC LIMIT 2")
    rescan_hist = c.fetchall()
    print(f"  Recent Rescan History ({len(rescan_hist)} records):")
    for rh in rescan_hist:
        print(f"    id={rh[0]}, angle={rh[2]}, sim={rh[3]}, approved_by={rh[4]}, reason={rh[5]}")

    # Face Audit Events
    c.execute("SELECT id, student_id, action, operator FROM face_audit_events WHERE student_id='stu_18' ORDER BY id DESC LIMIT 2")
    audit_evts = c.fetchall()
    print(f"  Recent Audit Events ({len(audit_evts)} records):")
    for ae in audit_evts:
        print(f"    id={ae[0]}, action={ae[2]}, operator={ae[3]}")

    conn.close()

    print("\nSUCCESS: All rescan operations and database records verified cleanly with zero errors!")
    return True

if __name__ == "__main__":
    run_rescan_test()

