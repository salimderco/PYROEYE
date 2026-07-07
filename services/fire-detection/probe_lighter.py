"""Live probe: read cam1, run the model, and for every candidate print the model's
label + confidence + the flame-colour ratio + what the detector FINALLY classifies
it as (after reclassification). Used to verify a lighter becomes 'fire' and to tune
FIRE_RECLASS_COLOR_RATIO / thresholds."""
import os
# MediaMTX cam1 is TCP-only; force OpenCV's ffmpeg reader to use TCP (else no frames).
os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "rtsp_transport;tcp")
import time, cv2
from config import settings
from fire_detector import FireDetector

URL = "rtsp://127.0.0.1:8554/cam1"
det = FireDetector(settings.model)
cap = cv2.VideoCapture(URL, cv2.CAP_FFMPEG)
print(f"probing 30s — hold the lighter up now "
      f"(reclass>={settings.model.reclass_color_ratio}, fire/smoke thr="
      f"{settings.model.fire_confidence}/{settings.model.smoke_confidence})", flush=True)

end = time.time() + 30
best = {"conf": 0.0, "color": 0.0, "final": "-"}
fired = 0
t0 = time.time(); last = 0
while time.time() < end:
    ok, frame = cap.read()
    if not ok or frame is None:
        time.sleep(0.05); continue
    # raw model candidates (low conf) + color, to SEE everything
    r = det.model.predict(frame, device="cpu", imgsz=settings.model.imgsz,
                          conf=0.10, classes=list(det._label.keys()), verbose=False)[0]
    line = []
    for b in r.boxes:
        cls = int(b.cls[0]); conf = float(b.conf[0])
        x1, y1, x2, y2 = (int(v) for v in b.xyxy[0].tolist())
        color = det._fire_color_ratio(frame, [max(0, x1), max(0, y1), x2, y2])
        mlab = det._label.get(cls, "?")
        final = "fire" if (color >= settings.model.reclass_color_ratio) else mlab
        line.append(f"{mlab}->{final} c={conf:.2f} col={color:.2f}")
        if conf > best["conf"]:
            best = {"conf": conf, "color": round(color, 2), "final": final}
    # what the real pipeline returns (with thresholds+motion):
    out = det.detect(frame)
    if out:
        fired += 1
    if time.time() - last >= 2 and line:
        print(f"  t+{int(time.time()-t0)}s: " + " | ".join(line[:3]), flush=True)
        last = time.time()
cap.release()
print(f"\nBEST candidate: conf={best['conf']:.2f} colour={best['color']:.2f} -> classified '{best['final']}'")
print(f"frames where pipeline accepted a detection: {fired}")
