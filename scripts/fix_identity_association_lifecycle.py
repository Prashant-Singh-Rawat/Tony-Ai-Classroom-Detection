import sqlite3

def fix_database():
    conn = sqlite3.connect("classvision_ai.db")
    c = conn.cursor()

    session_id = "sess_live"

    print("--- 1. Cleaning conflicting checkins in sess_live ---")
    # Delete any checkin in sess_live for any student other than stu_18
    c.execute("DELETE FROM student_checkins WHERE session_id = ? AND student_id != 'stu_18'", (session_id,))
    print(f"Removed conflicting checkins. Rows affected: {c.rowcount}")

    # Ensure Prashant stu_18 has checkin for anon_001
    c.execute("""
        INSERT OR REPLACE INTO student_checkins 
        (id, student_id, session_id, verified_method, anonymous_track_id, verification_status, timestamp)
        VALUES 
        ('chk_sess_live_18', 'stu_18', 'sess_live', 'TEACHER_CONFIRMATION', 'anon_001', 'VERIFIED', CURRENT_TIMESTAMP)
    """)

    print("--- 2. Resetting attendance records in sess_live ---")
    # Reset all students in sess_live to absent and not verified
    c.execute("""
        UPDATE student_attendance 
        SET is_present = 0, 
            verification_status = 'NOT_VERIFIED', 
            anonymous_track_id = NULL, 
            camera_tracking_status = 'NOT_IN_FRAME'
        WHERE session_id = ? AND student_id != 'stu_18'
    """, (session_id,))

    # Ensure Prashant stu_18 has present=1, VERIFIED, anon_001, TRACKED
    c.execute("""
        INSERT OR REPLACE INTO student_attendance
        (id, session_id, student_id, is_present, verification_status, camera_tracking_status, anonymous_track_id,
         hand_raise_count, hand_raise_duration_sec, left_turns_count, right_turns_count, head_down_count, phone_detection_count, tracking_interruption_count)
        VALUES
        ('att_sess_live_stu_18', 'sess_live', 'stu_18', 1, 'VERIFIED', 'TRACKED', 'anon_001', 0, 0.0, 0, 0, 0, 0, 0)
    """)

    conn.commit()

    print("\n--- Current state of sess_live ---")
    c.execute("SELECT student_id, verified_method, anonymous_track_id, verification_status FROM student_checkins WHERE session_id = ?", (session_id,))
    print("Checkins:", c.fetchall())

    c.execute("SELECT student_id, is_present, verification_status, anonymous_track_id, camera_tracking_status FROM student_attendance WHERE session_id = ? AND is_present = 1", (session_id,))
    print("Present attendance:", c.fetchall())

    conn.close()

if __name__ == "__main__":
    fix_database()

