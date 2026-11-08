import cv2
from ultralytics import YOLO

img_path = r'C:\Users\prash\.gemini\antigravity\brain\e7cd6bf8-c77c-49e9-a89f-4909ad773aa7\.user_uploaded\media_1793639304172_de6789c5.png'
img = cv2.imread(img_path)
print("Image shape:", img.shape)

for model_name in ["yolov8n.pt", "yolo11n.pt"]:
    m = YOLO(model_name)
    res = m(img, conf=0.15, verbose=False)
    print(f"\n--- Model {model_name} ---")
    for b in res[0].boxes:
        cls_id = int(b.cls[0].item())
        conf = float(b.conf[0].item())
        xyxy = [round(x, 1) for x in b.xyxy[0].tolist()]
        print(f"Class: {cls_id} ({m.names[cls_id]}), Conf: {conf:.3f}, BBox: {xyxy}")

