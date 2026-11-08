import sqlite3
import os

conn = sqlite3.connect("classvision_ai.db")
c = conn.cursor()

# Check templates
c.execute("SELECT id, student_id, angle, model_name, embedding_dim, is_active FROM face_template_records WHERE is_active=1")
rows = c.fetchall()
print(f"Total active templates: {len(rows)}")

dim_counts = {}
for r in rows:
    dim = r[4]
    dim_counts[dim] = dim_counts.get(dim, 0) + 1
print(f"Dimension distribution of active templates: {dim_counts}")

# Deactivate any lingering 128-d template
c.execute("UPDATE face_template_records SET is_active=0 WHERE embedding_dim=128 AND is_active=1")
conn.commit()

c.execute("SELECT COUNT(*) FROM face_template_records WHERE is_active=1 AND embedding_dim=512")
count_512 = c.fetchone()[0]
print(f"Active 512-d ArcFace templates: {count_512}")

# Check consented students
c.execute("SELECT COUNT(*) FROM student_biometric_consents WHERE consent_status='GRANTED'")
consents_count = c.fetchone()[0]
print(f"Students with GRANTED biometric consent: {consents_count}")

# Check student photos on disk
data_photos = list(os.listdir("data/student_photos")) if os.path.exists("data/student_photos") else []
print(f"Student photo folders in data/student_photos: {len(data_photos)}")
if data_photos:
    print(f"Sample folder: {data_photos[0]}, files: {os.listdir(os.path.join('data/student_photos', data_photos[0]))}")

conn.close()

