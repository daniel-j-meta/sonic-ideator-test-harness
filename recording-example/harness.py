"""Control harness. Only caller of the binary. Game internals stay opaque."""
import json
import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.join(HERE, "bin", "mini-game")
OUT = os.path.join(HERE, "out")
FRAMES = os.path.join(OUT, "frames")
STATE = os.path.join(OUT, ".game-state.json")


def _run(*args):
    p = subprocess.run([BIN, *args], capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"binary failed: {p.stderr.strip()}")
    return [json.loads(line) for line in p.stdout.splitlines() if line.strip()]


def reset(checkpoint="flat-quiet"):
    os.makedirs(FRAMES, exist_ok=True)
    return _run("reset", checkpoint, FRAMES, STATE)[0]


def act(buttons, frames):
    csv = ",".join(sorted(set(buttons)))
    return _run("act", csv, str(frames), FRAMES, STATE)


def observe():
    return _run("observe", FRAMES, STATE)[0]


def replay(segments, checkpoint="flat-quiet"):
    reset(checkpoint)
    out = []
    for seg in segments:
        out.extend(act(seg.get("buttons", []), seg.get("frames", 1)))
    return out
