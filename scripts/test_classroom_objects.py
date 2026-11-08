import cv2
from ultralytics import YOLO

cap = cv2.VideoCapture("data/classroom_test/depositphotos_stock_classroom.mp4")
total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
fps = cap.get(cv2.CAP_PROP_FPS)
print(f"depositphotos_stock_classroom: {total_frames} frames, {fps} fps")

m = YOLO("yolov8n.pt")
for idx in [0, 50, 100, 150, 200]:
    cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
    ret, frame = cap.read()
    if not ret:
        break
    res = m(frame, conf=0.15, verbose=False)
    classes = [m.names[int(b.cls[0])] for b in res[0].boxes]
    print(f"Frame {idx}: {classes}")
cap.release()

