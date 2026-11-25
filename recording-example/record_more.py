"""Extended probe: more frames, more recorded state, binary untouched.

Probes: hold right, coast, reverse, short jump, long jump, ring run.
Records per frame: mapped state plus deltas, events, input history.
Writes out/trace_full.jsonl and out/summary.json.
"""
import hashlib
import json
import os

import harness

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
TRACE = os.path.join(OUT, "trace_full.jsonl")
SUMMARY = os.path.join(OUT, "summary.json")

PROBES = [
    ("hold-right", [{"buttons": ["right"], "frames": 60}]),
    ("coast", [{"buttons": [], "frames": 30}]),
    ("reverse", [{"buttons": ["left"], "frames": 30}]),
    ("short-jump", [{"buttons": ["right", "jump"], "frames": 5},
                    {"buttons": ["right"], "frames": 40}]),
    ("long-jump", [{"buttons": ["right", "jump"], "frames": 20},
                   {"buttons": ["right"], "frames": 40}]),
    ("ring-run", [{"buttons": ["right"], "frames": 120}]),
]


def main():
    os.makedirs(os.path.join(OUT, "frames"), exist_ok=True)
    script_hash = hashlib.sha256(json.dumps(PROBES).encode()).hexdigest()[:16]
    harness.reset("near-rings")
    frame0 = harness.observe()
    prev = frame0["state"]
    prev_buttons = []
    records = []
    seen = set()

    with open(TRACE, "w") as f:
        for name, segs in PROBES:
            for seg in segs:
                for step in harness.act(seg["buttons"], seg["frames"]):
                    s = step["state"]
                    dx = round(s["player"]["x"] - prev["player"]["x"], 3)
                    dy = round(s["player"]["y"] - prev["player"]["y"], 3)
                    dvx = round(s["velocity_derived"]["vx"] - prev["velocity_derived"]["vx"], 3)
                    cam_dx = round(s["camera"]["x"] - prev["camera"]["x"], 3)
                    rings_d = s["rings"] - prev["rings"]
                    score_d = s["score"] - prev["score"]
                    events = []
                    if rings_d:
                        events.append("ring_count_changed")
                    if cam_dx:
                        events.append("camera_moved")
                    if s["player"]["y"] > 0:
                        events.append("above_ground_observed")
                    if seg["buttons"] != prev_buttons:
                        events.append("input_changed")
                    rec = {
                        "frame": step["frame"],
                        "probe": name,
                        "buttons": step["buttons"],
                        "prev_buttons": prev_buttons,
                        "rgb_ref": step["rgb_ref"],
                        "player": s["player"],
                        "camera": s["camera"],
                        "rings": s["rings"],
                        "rings_delta": rings_d,
                        "score": s["score"],
                        "score_delta": score_d,
                        "lives": s["lives"],
                        "zone": s["zone"],
                        "act": s["act"],
                        "velocity_derived": s["velocity_derived"],
                        "delta": {"dx": dx, "dy": dy, "dvx": dvx, "camera_dx": cam_dx},
                        "events": events,
                        "observations": {"source": "binary", "script_hash": script_hash},
                    }
                    f.write(json.dumps(rec) + "\n")
                    records.append(rec)
                    seen.add(step["frame"])
                    prev = s
                    prev_buttons = list(seg["buttons"])

    frames = [r["frame"] for r in records]
    contiguous = frames == list(range(frames[0], frames[0] + len(frames))) if frames else False
    summary = {
        "probes": [p[0] for p in PROBES],
        "frames_recorded": len(records),
        "frame_lo": min(frames) if frames else None,
        "frame_hi": max(frames) if frames else None,
        "contiguous_no_gaps_dupes": contiguous and len(seen) == len(records),
        "rings_end": records[-1]["rings"] if records else 0,
        "score_end": records[-1]["score"] if records else 0,
        "x_end": records[-1]["player"]["x"] if records else 0,
        "y_max": max(r["player"]["y"] for r in records) if records else 0,
        "camera_travel": round(records[-1]["camera"]["x"] - records[0]["camera"]["x"], 2) if records else 0,
        "ring_frames": [r["frame"] for r in records if r["rings_delta"]],
        "script_hash": script_hash,
    }
    with open(SUMMARY, "w") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary))


main()
