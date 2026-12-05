"""Fake ESP32 node: python simulator.py --key YOUR_API_KEY --room lab1 --node node1
Add --fault to freeze the sensor."""
import argparse, json, random, time, urllib.request
from app.logic import twin

ap = argparse.ArgumentParser()
ap.add_argument("--url", default="http://127.0.0.1:8000")
ap.add_argument("--key", default="")
ap.add_argument("--room", default="lab1")
ap.add_argument("--node", default="node1")
ap.add_argument("--interval", type=float, default=5)
ap.add_argument("--speed", type=float, default=1, help="simulated seconds per real second")
ap.add_argument("--fault", action="store_true")
args = ap.parse_args()


def call(path, body=None):
    req = urllib.request.Request(args.url + path, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "X-API-Key": args.key})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.load(r)


temp, co2 = 31.0, 600.0
while True:
    try:
        on = {d["device_type"]: d["is_on"] for d in call(f"/api/devices?room={args.room}")}
        temp, co2 = twin.step(temp, co2, minutes=args.interval * args.speed / 60,
                              outdoor_c=32, occupants=2, ac_on=on.get("ac", False))
        reading = {"room_id": args.room, "node_id": args.node,
                   "temperature_c": 31.0 if args.fault else round(temp + random.uniform(-0.1, 0.1), 2),
                   "humidity_pct": round(random.uniform(48, 55), 1),
                   "co2_ppm": round(co2 + random.uniform(-10, 10)), "co_ppm": 0,
                   "motion_detected": random.random() < 0.6, "smoke_detected": False}
        call("/api/readings", reading)
        print(reading)
    except OSError as e:
        print("API error:", e)
    time.sleep(args.interval)
