from ultralytics import YOLO

m = YOLO("yolov8n.pt")
print("YOLOv8n names for 0, 63, 67, 73:")
print("0:", m.names.get(0))
print("63:", m.names.get(63))
print("67:", m.names.get(67))
print("73:", m.names.get(73))

m11 = YOLO("yolo11n.pt")
print("\nYOLO11n names for 0, 63, 67, 73:")
print("0:", m11.names.get(0))
print("63:", m11.names.get(63))
print("67:", m11.names.get(67))
print("73:", m11.names.get(73))

