import os, json, urllib.request

video_path = r"data\test_assets\sample_lecture.mp4"
print("Uploading video:", video_path, "Size:", os.path.getsize(video_path))

boundary = "----ClassVisionBoundaryX99"
with open(video_path, "rb") as f:
    video_bytes = f.read()

body = (
    f"--{boundary}\r\n"
    f"Content-Disposition: form-data; name=\"file\"; filename=\"sample_lecture.mp4\"\r\n"
    f"Content-Type: video/mp4\r\n\r\n"
).encode("utf-8") + video_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")

req = urllib.request.Request(
    "http://127.0.0.1:8000/api/lecture-notes/upload",
    data=body,
    headers={"Content-Type": f"multipart/form-data; boundary={boundary}"}
)

res = urllib.request.urlopen(req, timeout=30)
data = json.loads(res.read().decode())
print("Upload Response:", json.dumps(data, indent=2))
job_id = data.get("job_id") or data.get("jobId")
print("Job ID created:", job_id)

