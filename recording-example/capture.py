"""Capture. Consumes harness step results only. Never steps the binary itself."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
TRACE = os.path.join(OUT, "trace.jsonl")


def record_step(step_json, out_f):
    # step_json already holds same-frame image plus mapped state from binary
    s = step_json["state"]
    rec = {
        "frame": step_json["frame"],
        "buttons": step_json["buttons"],
        "rgb_ref": step_json["rgb_ref"],
        "player": {"position": s["player"]},
        "camera": {"position": s["camera"]},
        "rings": s["rings"],
        "lives": s["lives"],
        "score": s["score"],
        "zone": s["zone"],
        "act": s["act"],
        "velocity_derived": s["velocity_derived"],
        "observations": {"source": "binary", "ring_event": "ring_count_changed"},
    }
    out_f.write(json.dumps(rec) + "\n")
    return rec
