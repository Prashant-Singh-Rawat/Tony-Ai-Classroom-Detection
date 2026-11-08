import os
import sqlite3

def check_system():
    conn = sqlite3.connect('classvision_ai.db')
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = [r[0] for r in cursor.fetchall()]
    print('=== Database Tables ===')
    for t in sorted(tables):
        cursor.execute(f"SELECT count(*) FROM {t};")
        cnt = cursor.fetchone()[0]
        print(f"  {t}: {cnt} rows")

    print('\n=== AI Model Files ===')
    if os.path.exists('models'):
        for root, dirs, files in os.walk('models'):
            for f in files:
                if f.endswith(('.pt', '.onnx', '.bin', '.json')):
                    p = os.path.join(root, f)
                    sz = os.path.getsize(p) / (1024 * 1024)
                    print(f"  {p} ({sz:.2f} MB)")

    print('\n=== Student Photos Directory ===')
    if os.path.exists('data/student_photos'):
        dirs = [d for d in os.listdir('data/student_photos') if os.path.isdir(os.path.join('data/student_photos', d))]
        print(f"  Total student photo folders: {len(dirs)}")

if __name__ == '__main__':
    check_system()

