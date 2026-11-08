import numpy as np
import cv2
from ultralytics import YOLO

# Create a test synthetic image of a desk with a phone-like rectangular object or load an image
img = np.zeros((480, 640, 3), dtype=np.uint8)
# Draw background
img[:] = [200, 200, 200]

m = YOLO("yolov8n.pt")
print("Classes filter test:")
res = m(img, classes=[0, 67, 63, 73], conf=0.15, verbose=False)
print("Finished inference on test canvas, boxes detected:", len(res[0].boxes))

