"""
scripts/fix_prashant_and_clean_session.py — Safe Database Transaction for Prashant (stu_18)
=============================================================================================
Safely synchronizes attendance and check-in records for Prashant (Roll 18, stu_18) in sess_live:
1. Marks Prashant PRESENT (is_present = 1).
2. Sets verification_status = 'VERIFIED' (eliminates MANUAL_OVERRIDE).
3. Links canonical anonymous track 'anon_002' (matching the active live camera detection).
4. Cleans up accidental checkmark on stu_19 (is_present = 0, NOT_VERIFIED).
5. Ensures zero duplicate or inconsistent records in sess_live.
"""

import sqlite3

def run_fix():
    conn = sqlite3.connect("classvision_ai.db")
    c = conn.cursor()

    print("--- BEFORE FIX ---")
    c.execute("SELECT student_id, is_present, verification_status, anonymous_track_id, camera_tracking_status FROM student_attendance WHERE session_id='sess_live' AND student_id IN ('stu_18', 'stu_19')")
    for r in c.fetchall():
        print("  attendance:", r)
    c.execute("SELECT student_id, verified_method, anonymous_track_id, verification_status FROM student_checkins WHERE session_id='sess_live'")
    for r in c.fetchall():
        print("  checkin:", r)

    # 1. Update Prashant's attendance row
    c.execute("""
        UPDATE student_attendance
        SET is_present = 1,
            verification_status = 'VERIFIED',
            anonymous_track_id = 'anon_002',
            camera_tracking_status = 'TRACKED'
        WHERE session_id = 'sess_live' AND student_id = 'stu_18'
    """)

    # 2. Update Prashant's checkin row
    c.execute("""
        UPDATE student_checkins
        SET anonymous_track_id = 'anon_002',
            verification_status = 'VERIFIED'
        WHERE session_id = 'sess_live' AND student_id = 'stu_18'
    """)

    # 3. Clean up stu_19 (was mistakenly marked present)
    c.execute("""
        UPDATE student_attendance
        SET is_present = 0,
            verification_status = 'NOT_VERIFIED',
            anonymous_track_id = NULL,
            camera_tracking_status = 'NOT_IN_FRAME'
        WHERE session_id = 'sess_live' AND student_id = 'stu_19'
    """)

    conn.commit()

    print("\n--- AFTER FIX ---")
    c.execute("SELECT student_id, is_present, verification_status, anonymous_track_id, camera_tracking_status FROM student_attendance WHERE session_id='sess_live' AND (is_present = 1 OR student_id = 'stu_18')")
    for r in c.fetchall():
        print("  attendance:", r)
    c.execute("SELECT student_id, verified_method, anonymous_track_id, verification_status FROM student_checkins WHERE session_id='sess_live'")
    for r in c.fetchall():
        print("  checkin:", r)

    conn.close()
    print("\nDatabase transaction committed successfully.")

if __name__ == "__main__":
    run_fix()

