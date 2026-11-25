"""Run: replay input script through binary, record JSONL, check determinism."""
import json
import os
import shutil

import harness
from capture import TRACE, OUT, record_step

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "input-script.example.json")


def run_once(segments, checkpoint):
    harness.reset(checkpoint)
    recs = []
    with open(TRACE, "w") as f:
        snap0 = harness.observe()
        snap0["buttons"] = []
        record_step(snap0, f)
        for seg in segments:
            for step in harness.act(seg.get("buttons", []), seg.get("frames", 1)):
                recs.append(record_step(step, f))
    with open(TRACE) as f:
        lines = f.read()
    return lines


def main():
    shutil.rmtree(os.path.join(OUT, "frames"), ignore_errors=True)
    os.makedirs(os.path.join(OUT, "frames"), exist_ok=True)
    with open(SCRIPT) as f:
        script = json.load(f)
    segs = script["segments"]
    # short demo: cap total frames so output stays small
    total = sum(s["frames"] for s in segs)
    print(f"segments={len(segs)} frames={total} checkpoint=near-rings")
    first = run_once(segs, "near-rings")
    n = first.count("\n")
    second = run_once(segs, "near-rings")
    print(f"frames_recorded={n} deterministic={first == second}")
    print("trace=out/trace.jsonl frames=out/frames/")


main()
