import cv2
import glob
from backend.app.services.student_registration_service import check_photo_quality
from backend.app.services.face.face_detection_service import face_detection_service

paths = glob.glob('data/student_photos/*/frontal.jpg')[:8]
for p in paths:
    img = cv2.imread(p)
    if img is not None:
        q = check_photo_quality(img)
        faces = face_detection_service.detect_faces(img, min_score=0.25)
        conf_str = f"{faces[0].confidence:.2f}" if faces else "0.00"
        print(f"{p}: Haar={q['feedback_label']} (det={q['face_detected']}) | Neural: {len(faces)} face(s), conf={conf_str}")
