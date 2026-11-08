import sys
import torch

print("Python:", sys.version)
print("PyTorch:", torch.__version__)
print("CUDA Available:", torch.cuda.is_available())
if torch.cuda.is_available():
    print("Device Name:", torch.cuda.get_device_name(0))
    print("Device Count:", torch.cuda.device_count())
    print("VRAM (GB):", torch.cuda.get_device_properties(0).total_memory / (1024**3))

mods = ['fastapi', 'uvicorn', 'ultralytics', 'cv2', 'websockets', 'sqlalchemy', 'pydantic', 'onnxruntime', 'PIL']
for mod in mods:
    try:
        m = __import__(mod)
        print(f"  {mod}: AVAILABLE ({getattr(m, '__version__', 'ok')})")
    except ImportError as e:
        print(f"  {mod}: MISSING ({e})")

