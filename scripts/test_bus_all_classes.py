from ultralytics import YOLO

m = YOLO("yolov8n.pt")
res = m("bus.jpg", conf=0.15, verbose=False)
for b in res[0].boxes:
    cls_id = int(b.cls[0].item())
    conf = float(b.conf[0].item())
    print(f"Class {cls_id} ({m.names[cls_id]}): {conf:.2f}")

