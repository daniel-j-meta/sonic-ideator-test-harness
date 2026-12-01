#!/usr/bin/env python3
"""Build test-bench + ideator diagrams from the pinned REV01 capture.

Every number and frame comes from .runtime-linux/capture/pass1 (trace.jsonl,
frames/*.ppm, manifest.json). Unknowns are labeled, never filled in.

Regen: ./setup/bootstrap.sh --no-run && python3 ideator/capture.py --screenshot-frames=tags && python3 ideator/mk_state_diagrams.py
Outputs: ideator/test_bench.png, ideator/ideator_jump.png
"""
import json
import os
import struct
import subprocess
import zlib

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
CAP = os.path.join(PROJ, ".runtime-linux", "capture", "pass1")
MANDIR = os.path.join(PROJ, ".runtime-linux", "capture")
OUT = HERE
FONTDIR = "/usr/share/fonts/google-droid-sans-fonts"
FBOLD = os.path.join(FONTDIR, "DroidSans-Bold.ttf")
FREG = os.path.join(FONTDIR, "DroidSans.ttf")
FMONO = "/usr/share/fonts/liberation-mono/LiberationMono-Regular.ttf"
if not os.path.exists(FMONO):
    FMONO = FREG

TEXTS = []  # (img, text, font, size, color, x, y)


def read_ppm(path):
    with open(path, "rb") as f:
        assert f.readline().strip() == b"P6"
        wh = f.readline().split()
        w, h = int(wh[0]), int(wh[1])
        assert f.readline().strip() == b"255"
        return np.frombuffer(f.read(), dtype=np.uint8).reshape(h, w, 3)


def write_png(path, img):
    h, w, _ = img.shape
    raw = b"".join(b"\x00" + img[y].tobytes() for y in range(h))

    def chunk(typ, data):
        c = struct.pack(">I", len(data)) + typ + data
        return c + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def canvas(w, h, color=(255, 255, 255)):
    return np.full((h, w, 3), color, dtype=np.uint8)


def blit(dst, src, x, y):
    h, w = src.shape[:2]
    dst[y:y + h, x:x + w] = src


def box(dst, x, y, w, h, color, t=3):
    dst[y:y + t, x:x + w] = color
    dst[y + h - t:y + h, x:x + w] = color
    dst[y:y + h, x:x + t] = color
    dst[y:y + h, x + w - t:x + w] = color


def arrow(dst, x0, y0, x1, y1, color=(200, 30, 30), t=7, head=26):
    import math
    dx, dy = x1 - x0, y1 - y0
    length = math.hypot(dx, dy)
    ux, uy = dx / length, dy / length
    for i in range(int(length)):
        cx, cy = int(x0 + ux * i), int(y0 + uy * i)
        dst[max(0, cy - t // 2):cy + t // 2 + 1, max(0, cx - t // 2):cx + t // 2 + 1] = color
    ang = math.atan2(dy, dx)
    for s in (-1, 1):
        a = ang + math.pi + s * 0.45
        for i in range(head):
            cx, cy = int(x1 + math.cos(a) * i), int(y1 + math.sin(a) * i)
            dst[max(0, cy - t // 2):cy + t // 2 + 1, max(0, cx - t // 2):cx + t // 2 + 1] = color


def esc(s):
    out = []
    for ch in s:
        if ch in "\\:',[]":
            out.append("\\")
        out.append(ch)
    return "".join(out).replace("\n", " ")


def text(img, s, font, size, color, x, y):
    TEXTS.append((img, s, font, size, color, x, y))


def apply_text(path):
    vf = []
    for _, s, font, size, color, x, y in TEXTS:
        c = f"0x{color[0]:02X}{color[1]:02X}{color[2]:02X}"
        vf.append(f"drawtext=fontfile={font}:text='{esc(s)}':fontsize={size}:fontcolor={c}:x={x}:y={y}")
    tmp = path + ".txt.png"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "warning", "-i", path,
                    "-vf", ",".join(vf), "-frames:v", "1", tmp], check=True)
    os.replace(tmp, path)
    TEXTS.clear()


DARK = (32, 32, 40)
RED = (200, 30, 30)
GRAY = (110, 110, 120)


def title_bar(img, s):
    img[0:86, :] = DARK
    text("X", s, FBOLD, 40, (255, 255, 255), 36, 20)


def load():
    recs = {}
    with open(os.path.join(CAP, "trace.jsonl")) as f:
        for line in f:
            r = json.loads(line)
            recs[r["frame"]] = r
    man = json.load(open(os.path.join(MANDIR, "manifest.json")))
    return recs, man


def fmt_xy(p):
    return f"{p['x']:.2f},{p['y']:.2f}"


def fixture_lines(r, md5):
    btns = "+".join(b for b in r["buttons"]) if r["buttons"] else "-"
    return [
        f"frame: {r['frame']}",
        f"buttons: {btns}",
        f"img md5: {md5[:16]}",
        f"rings: {r['rings']}",
        f"lives: {r['lives']}",
        f"score: {r['score']}",
        f"x,y: {fmt_xy(r['player']['position'])}",
        f"zone/act: {r['zone']} {r['act']}",
        "camera: unknown (unmapped)",
    ]


def test_bench():
    recs, man = load()
    tags = [
        ("t0", 1150, "title", "boot to title"),
        ("t1", 1662, "game0", "START, run begins"),
        ("t2", 1902, "run", "running right"),
        ("t3", 1962, "jump", "mid-air"),
        ("t4", 2262, "run2", "landed, onward"),
    ]
    PW, PH, GAP, X0 = 320, 224, 30, 40
    W = X0 * 2 + len(tags) * PW + (len(tags) - 1) * GAP
    box_top = 120 + PH + 120
    box_h = 360
    H = box_top + box_h + 130
    img = canvas(W, H)
    title_bar(img, "Test bench: Emerald Hill run t0-t4 (pinned REV01 capture)")
    for i, (t, fr, tag, note) in enumerate(tags):
        r = recs[fr]
        md5 = man["dumps"][tag]["md5"]
        x = X0 + i * (PW + GAP)
        y = 120
        blit(img, read_ppm(os.path.join(CAP, r["rgb_ref"])), x, y)
        box(img, x, y, PW, PH, DARK, 4)
        text("X", f"{t}  f{fr}", FBOLD, 26, DARK, x + 4, y + PH + 10)
        text("X", note, FREG, 20, (60, 60, 70), x + 4, y + PH + 44)
        ax = x + PW // 2
        arrow(img, ax, y + PH + 90, ax, y + PH + 130, RED, 7)
        by = box_top
        box(img, x - 8, by, PW + 16, box_h, (235, 235, 240), 2)
        for j, ln in enumerate(fixture_lines(r, md5)):
            text("X", ln, FMONO, 19, (25, 25, 30), x, by + 12 + j * 34)
    base = box_top + box_h
    text("X", f"Determinism: same script replayed, trace + tag frame hashes identical ({man['verdict']}).",
         FBOLD, 22, DARK, 40, base + 24)
    text("X", f"trace sha256: {man['trace_sha256'][:16]}...  rom: REV01 bit-perfect.",
         FREG, 20, (90, 90, 100), 40, base + 56)
    text("X", "Scope: player/rings/lives/score validated by HUD + probes; camera unmapped, never filled in.",
         FREG, 20, (90, 90, 100), 40, base + 86)
    p = os.path.join(OUT, "bench_base.png")
    write_png(p, img)
    for i, it in enumerate(TEXTS):
        TEXTS[i] = ("test_bench.png",) + it[1:]
    apply_text(p)
    os.rename(p, os.path.join(OUT, "test_bench.png"))


def ideator():
    recs, man = load()
    panels = [
        (1902, "run", "1  f1902 run", "running before jump"),
        (1962, "jump", "2  f1962 jump", "jump rises, then falls"),
        (2262, "run2", "3  f2262 run2", "landed, running on"),
    ]
    PW, PH, GAP, X0 = 320, 224, 60, 60
    W = X0 * 2 + len(panels) * PW + (len(panels) - 1) * GAP
    box_top = 120 + PH + 120
    box_h = 360
    H = box_top + box_h + 110
    img = canvas(W, H)
    title_bar(img, "Ideator: jump in Sonic 2 (pinned REV01 capture)")
    for i, (fr, tag, cap, note) in enumerate(panels):
        r = recs[fr]
        md5 = man["dumps"][tag]["md5"]
        x = X0 + i * (PW + GAP)
        y = 120
        blit(img, read_ppm(os.path.join(CAP, r["rgb_ref"])), x, y)
        box(img, x, y, PW, PH, DARK, 4)
        if tag == "jump":
            arrow(img, x + PW // 2 + 40, y + PH - 40, x + PW // 2 + 40, y + 30, RED, 7)
        text("X", cap, FBOLD, 26, DARK, x + 4, y + PH + 10)
        text("X", note, FREG, 20, (60, 60, 70), x + 4, y + PH + 44)
        ax = x + PW // 2
        arrow(img, ax, y + PH + 90, ax, y + PH + 130, RED, 7)
        by = box_top
        box(img, x - 8, by, PW + 16, box_h, (235, 235, 240), 2)
        for j, ln in enumerate(fixture_lines(r, md5)):
            text("X", ln, FMONO, 19, (25, 25, 30), x, by + 12 + j * 34)
    base = box_top + box_h
    text("X", "Up arrow marks observed rise; positions read from validated RAM, never invented.",
         FREG, 20, (90, 90, 100), 60, base + 30)
    text("X", f"Run: {man['trace_sha256'][:16]}... {man['verdict']}, frames {man['frames']}.",
         FREG, 20, (90, 90, 100), 60, base + 60)
    p = os.path.join(OUT, "ideator_base.png")
    write_png(p, img)
    for i, it in enumerate(TEXTS):
        TEXTS[i] = ("ideator_jump.png",) + it[1:]
    apply_text(p)
    os.rename(p, os.path.join(OUT, "ideator_jump.png"))


if __name__ == "__main__":
    test_bench()
    ideator()
    print("built:", sorted(os.listdir(OUT)))
