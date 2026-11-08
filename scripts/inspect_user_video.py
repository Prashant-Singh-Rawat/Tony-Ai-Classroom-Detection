import cv2
from ultralytics import YOLO

video_path = r'C:\Users\prash\.gemini\antigravity\brain\e7cd6bf8-c77c-49e9-a89f-4909ad773aa7\.user_uploaded\media_1793674683502_96f77d5d.mp4'
cap = cv2.VideoCapture(video_path)
total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
fps = cap.get(cv2.CAP_PROP_FPS)
width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
print(f"Video: {total_frames} frames, {fps} fps, {width}x{height}")

m = YOLO("yolov8n.pt")
sample_indices = [0, 30, 60, 90, 120, 150, 180, 210, 240, 270, 300]
for idx in sample_indices:
    if idx >= total_frames:
        break
    cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
    ret, frame = cap.read()
    if not ret:
        continue
    res = m(frame, conf=0.15, verbose=False)
    dets = [(int(b.cls[0]), m.names[int(b.cls[0])], round(float(b.conf[0]), 2)) for b in res[0].boxes]
    print(f"Frame {idx}: {dets}")
cap.release()

