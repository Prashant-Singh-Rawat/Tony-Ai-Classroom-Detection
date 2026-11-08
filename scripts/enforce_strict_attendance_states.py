import sqlite3

def clean_database():
    conn = sqlite3.connect('classvision_ai.db')
    c = conn.cursor()
    
    # 1. Clear volatile anonymous_track_id pointers from student_attendance for sess_live
    c.execute("""
        UPDATE student_attendance 
        SET anonymous_track_id = NULL, camera_tracking_status = 'NOT_IN_FRAME'
        WHERE session_id = 'sess_live'
    """)
    print(f"Cleared lingering anonymous_track_id from student_attendance: {c.rowcount} rows updated")

    # 2. Reset is_present to 0 and verification_status to NOT_VERIFIED for any record not explicitly verified via QR/Teacher in this session
    # For clean testing, set all sess_live attendance to absent/unverified
    c.execute("""
        UPDATE student_attendance
        SET is_present = 0, verification_status = 'NOT_VERIFIED'
        WHERE session_id = 'sess_live'
    """)
    print(f"Reset unverified attendance in sess_live: {c.rowcount} rows reset")

    # 3. Clear student_checkins for sess_live to start fresh for testing
    c.execute("""
        DELETE FROM student_checkins
        WHERE session_id = 'sess_live'
    """)
    print(f"Cleared old checkins for sess_live: {c.rowcount} rows deleted")

    conn.commit()
    conn.close()
    print("Database cleaned successfully for strict attendance validation.")

if __name__ == '__main__':
    clean_database()

