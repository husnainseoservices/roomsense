"""Fit your room: python calibrate.py data.csv --room lab1 --outdoor 22 --occupants 2
data.csv comes from the dashboard button "Export calibration data"."""
import argparse, csv, json, pathlib, re
from datetime import datetime
from app.logic import calibrate

ap = argparse.ArgumentParser()
ap.add_argument("csv_file")
ap.add_argument("--room", default="lab1")
ap.add_argument("--node", help="use only this node_id")
ap.add_argument("--outdoor", type=float, required=True, help="average outdoor degC during recording")
ap.add_argument("--occupants", type=int, required=True)
args = ap.parse_args()
if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", args.room):
    ap.error("invalid room name")

with open(args.csv_file, newline="", encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))
nodes = sorted({r["node_id"] for r in rows})
node = args.node or (nodes[0] if len(nodes) == 1 else None)
if node is None:
    ap.error(f"several nodes in file, choose one with --node: {nodes}")
samples = sorted(({"t": datetime.fromisoformat(r["recorded_at"].replace("Z", "+00:00")),
                   "temperature_c": float(r["temperature_c"]) if r["temperature_c"] else None,
                   "ac_on": r["ac_on"] == "True"} for r in rows if r["node_id"] == node),
                 key=lambda s: s["t"])
result = calibrate.fit(samples, outdoor_c=args.outdoor, occupants=args.occupants)
print(json.dumps(result, indent=2))
if result["test_rmse_c"] >= result["baseline_rmse_c"]:
    print("Warning: the model is no better than assuming no change. Collect more varied data.")
else:
    path = pathlib.Path(f"room_params_{args.room}.json")
    path.write_text(json.dumps(result, indent=2))
    print("Saved", path)
