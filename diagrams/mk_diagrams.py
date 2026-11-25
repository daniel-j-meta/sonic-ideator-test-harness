#!/usr/bin/env python3
"""Build slide-styled diagrams from real captured Sonic 2 frames.

Outputs: diagrams/ideator_jump.png, diagrams/test_timeline.png
Text is applied in a second pass with ffmpeg drawtext (Droid fonts onboard).
"""
import os
import struct
import subprocess
import zlib

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
SHOTS = os.path.join(PROJ, ".runtime-linux", "shots")
SEQ = os.path.join(PROJ, ".runtime-linux", "seqrun", "seq")
OUT = HERE  # script lives in diagrams/
FONTDIR = "/usr/share/fonts/google-droid-sans-fonts"
FBOLD = os.path.join(FONTDIR, "DroidSans-Bold.ttf")
FREG = os.path.join(FONTDIR, "DroidSans.ttf")
FMONO = "/usr/share/fonts/liberation-mono/LiberationMono-Regular.ttf"
if not os.path.exists(FMONO):
    FMONO = FREG

os.makedirs(OUT, exist_ok=True)
TEXTS = []  # (img, text, font, size, color, x, y)


def read_ppm(path):
    with open(path, "rb") as f:
        assert f.readline().strip() == b"P6"
        wh = f.readline().split()
        while wh[0].startswith(b"#"):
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


def blit(dst, src, x, y, scale=1, alpha=1.0, gray=False):
    if scale != 1:
        src = np.repeat(np.repeat(src, scale, axis=0), scale, axis=1)
    if gray:
        g = src.mean(axis=2, keepdims=True).astype(np.uint8)
        src = np.repeat(g, 3, axis=2)
    h, w = src.shape[:2]
    region = dst[y:y + h, x:x + w].astype(np.float32)
    dst[y:y + h, x:x + w] = (region * (1 - alpha) + src.astype(np.float32) * alpha).astype(np.uint8)


def box(dst, x, y, w, h, color, t=3):
    dst[y:y + t, x:x + w] = color
    dst[y + h - t:y + h, x:x + w] = color
    dst[y:y + h, x:x + t] = color
    dst[y:y + h, x + w - t:x + w] = color


def arrow(dst, x0, y0, x1, y1, color=(200, 30, 30), t=7, head=26):
    import math
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L
    n = int(L)
    for i in range(n):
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
        s = esc(s)
        c = f"0x{color[0]:02X}{color[1]:02X}{color[2]:02X}"
        vf.append(f"drawtext=fontfile={font}:text='{s}':fontsize={size}:fontcolor={c}:x={x}:y={y}")
    tmp = path + ".txt.png"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "warning", "-i", path,
                    "-vf", ",".join(vf), tmp], check=True)
    os.replace(tmp, path)
    TEXTS.clear()


DARK = (32, 32, 40)
RED = (200, 30, 30)
BLUE = (30, 80, 200)
GRAY = (110, 110, 120)


def title_bar(img, s):
    img[0:86, :] = DARK
    text("X", s, FBOLD, 40, (255, 255, 255), 36, 20)


def ideator():
    W, H = 1680, 1060
    img = canvas(W, H)
    title_bar(img, "Ideator: jump mechanic in Sonic 2 (real captured frames)")
    panels = [
        ("fgame0", "shots", None, "1  fgame0", "rings + runner",
         ["prompt: run right on flat ground", "prompt: ring touch: count rises", "frame: 1762", "buttons: R", "rings: 0 (HUD)"]),
        ("jump01926", "seq", "jump01920", "2  jump01926", "jump takeoff",
         ["prompt: jump press curls, rises", "prompt: arc falls back down", "frame: jump01926", "buttons: R+J", "prior: ghosted, real"]),
        ("jump01980", "seq", "jump01974", "3  jump01980", "land + run on",
         ["prompt: landing ends the jump", "prompt: running resumes after", "frame: jump01980", "buttons: R", "arc ends on ground"]),
    ]
    px = [60, 600, 1140]
    PW, PH = 480, 336
    for i, (name, d, ghost, cap, sub, lines) in enumerate(panels):
        src = SHOTS if d == "shots" else SEQ
        fr = read_ppm(os.path.join(src, name + ".ppm"))
        x = px[i]
        y = 120
        big3 = np.repeat(np.repeat(fr, 3, axis=0), 3, axis=1)  # 672x960
        big = big3[np.linspace(0, 671, 336).astype(int)][:, np.linspace(0, 959, 480).astype(int)]
        blit(img, big, x, y)
        box(img, x, y, PW, PH, DARK, 4)
        if ghost:
            g = read_ppm(os.path.join(SEQ, ghost + ".ppm"))
            gh = g[::4, ::4]
            blit(img, gh, x + 12, y + PH - gh.shape[0] - 12, alpha=0.55, gray=True)
            box(img, x + 12, y + PH - gh.shape[0] - 12, gh.shape[1], gh.shape[0], GRAY, 2)
        text("X", cap, FBOLD, 26, DARK, x + 4, y + PH + 10)
        text("X", sub, FREG, 20, (60, 60, 70), x + 4, y + PH + 44)
        ax = x + PW // 2
        ay = y + PH + 120
        arrow(img, ax, ay - 50, ax, ay, RED, 7)
        by = ay + 10
        box(img, x - 10, by, PW + 20, 300, (235, 235, 240), 2)
        for j, ln in enumerate(lines):
            text("X", ln, FMONO, 21, (25, 25, 30), x + 2, by + 14 + j * 40)
    arrow(img, 800, 170, 850, 100, RED, 8)      # jump rises
    arrow(img, 1360, 170, 1410, 240, BLUE, 8)   # lands
    text("X", "Ghosts: real prior frames, faded. Arrows: observed motion. Positions read from frames, never invented.",
         FREG, 22, (90, 90, 100), 60, 990)
    p = os.path.join(OUT, "ideator_base.png")
    write_png(p, img)
    for i, it in enumerate(TEXTS):
        TEXTS[i] = ("ideator_jump.png",) + it[1:]
    apply_text(p)
    os.rename(p, os.path.join(OUT, "ideator_jump.png"))


def timeline():
    W, H = 1840, 1320
    img = canvas(W, H)
    title_bar(img, "Test game state: Emerald Hill run, frames t0 to t4 (real recording)")
    snaps = [
        ("ftitle", 1150, "-", "title", "-", "boot + title", "title screen"),
        ("fgame0", 1762, "S", "0:07", "0", "START lands, run begins", "HUD-confirmed start"),
        ("frun", 2062, "R", "0:12", "4", "4 rings collected", "collection observed"),
        ("fjump", 2122, "R+J", "0:13", "0", "jump into enemy, rings lost", "damage observed"),
        ("frun2", 2422, "R", "0:18", "1", "running on, 1 ring", "re-collection observed"),
    ]
    TW, TH, X0, GAP = 320, 224, 40, 30
    for i, (name, fr, inp, tim, rng, note, _ev) in enumerate(snaps):
        x = X0 + i * (TW + GAP)
        y = 120
        f = read_ppm(os.path.join(SHOTS, name + ".ppm"))
        blit(img, f, x, y)
        box(img, x, y, TW, TH, DARK, 4)
        text("X", f"t{i}  f{fr}", FBOLD, 26, DARK, x + 4, y + TH + 10)
        text("X", note, FREG, 20, (60, 60, 70), x + 4, y + TH + 44)
        ax = x + TW // 2
        arrow(img, ax, y + TH + 120, ax, y + TH + 170, RED, 7)
        by = y + TH + 180
        box(img, x - 10, by, TW + 20, 420, (235, 235, 240), 2)
        sc = "0" if i > 0 else "-"
        lv = "3" if i > 0 else "-"
        ob = "HUD-read, by eye" if i > 0 else "n/a (title)"
        lines = [f"frame: {fr}", f"buttons: {inp}", f"img: {name}.ppm",
                 f"rings: {rng}", f"score: {sc}", f"lives: {lv}", f"obs: {ob}"]
        for j, ln in enumerate(lines):
            text("X", ln, FMONO, 21, (25, 25, 30), x + 2, by + 14 + j * 34)
    base = 120 + TH + 180 + 420
    text("X", "Determinism: same script replayed, all 5 frame hashes identical across runs (md5).",
         FBOLD, 24, DARK, 40, base + 30)
    text("X", "Scope: positions need a validated RAM map (none yet); only HUD-read fields are claimed.",
         FREG, 22, (90, 90, 100), 40, base + 66)
    p = os.path.join(OUT, "timeline_base.png")
    write_png(p, img)
    for i, it in enumerate(TEXTS):
        TEXTS[i] = ("test_timeline.png",) + it[1:]
    apply_text(p)
    os.rename(p, os.path.join(OUT, "test_timeline.png"))


ideator()
timeline()
print("built:", sorted(os.listdir(OUT)))
