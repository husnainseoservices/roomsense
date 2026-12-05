"""Watch a camera for smoking and raise a dashboard alert. No face recognition.

  set SMARTROOM_API_KEY=your-key
  python detect.py --source http://CAMERA-IP:81/stream --weights smoking.pt --room lab1 --show

--weights must be a YOLO model you trained or obtained that detects cigarettes.
"""
import argparse, json, os, time, urllib.request
from datetime import datetime
from pathlib import Path
from confirm import Confirmer

ap = argparse.ArgumentParser()
ap.add_argument("--source", required=True, help="stream URL, video file, or 0 for webcam")
ap.add_argument("--weights", required=True)
ap.add_argument("--classes", default="cigarette,smoking", help="class names in your model that count")
ap.add_argument("--conf", type=float, default=0.5)
ap.add_argument("--room", default="lab1")
ap.add_argument("--url", default="http://127.0.0.1:8000")
ap.add_argument("--show", action="store_true", help="show video with boxes")
ap.add_argument("--save", action="store_true", help="keep a snapshot of each event (needs consent)")
args = ap.parse_args()
if not Path(args.weights).is_file():
    ap.error("weights file not found")

import cv2
from ultralytics import YOLO

model = YOLO(args.weights)
wanted = {c.strip().lower() for c in args.classes.split(",")}
if not wanted & {n.lower() for n in model.names.values()}:
    ap.error(f"model has none of {wanted}; its classes are {list(model.names.values())}")
video = cv2.VideoCapture(int(args.source) if args.source.isdigit() else args.source)
if not video.isOpened():
    raise SystemExit("Cannot open the video source")
confirmer = Confirmer()

while True:
    ok, frame = video.read()
    if not ok:
        break
    result = model(frame, conf=args.conf, verbose=False)[0]
    found = [float(b.conf) for b in result.boxes if model.names[int(b.cls)].lower() in wanted]
    if confirmer.update(found, time.monotonic()) and found:
        body = json.dumps({"room_id": args.room, "confidence": max(found)}).encode()
        req = urllib.request.Request(args.url + "/api/events/smoking", data=body, headers={
            "Content-Type": "application/json", "X-API-Key": os.environ.get("SMARTROOM_API_KEY", "")})
        try:
            urllib.request.urlopen(req, timeout=5).close()
            print("Alert sent", max(found))
        except OSError as e:
            print("Could not send alert:", e)
        if args.save:
            Path("snapshots").mkdir(exist_ok=True)
            cv2.imwrite(f"snapshots/{datetime.now():%Y%m%d_%H%M%S}.jpg", result.plot())
    if args.show:
        cv2.imshow("Smoking detection", result.plot())
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break
video.release()
cv2.destroyAllWindows()
