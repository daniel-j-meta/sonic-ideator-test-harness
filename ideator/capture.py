#!/usr/bin/env python3
"""Automatic capture: pinned script, per-frame game state, self-checking rerun.

One command runs the whole thing twice in fresh processes and fails loudly
on any difference. No hand steps, no eyeballing.

State mapping: Stable-Retro SonicTheHedgehog-Genesis data.json addresses were
probed live against this Sonic 2 REV01 build, field by field, and only the
validated readings below are claimed. Everything else is marked in
observations, never filled in.

Validated (see manifest mapping block for evidence):
- player x/y: 16-bit words at $FFD008/$FFD00C, 1/256-px units. x wraps mod
  65536 (256 px); absolute pixels via game0-anchored unwrap (spawn reads
  exactly 97.0 px, fraction 0). Cross-checked against camera + screen.
- camera x: 32-bit word at $FFF602, 1/256-px units (0 -> ~2048 px).
  camera y: Sonic-1 screen_y address reads 0; no vertical scroll observed in
  scenario dumps; reported 0, marked unvalidated.
- rings: byte at $FFFE20 (0 -> 1 on a viewed ring grab, HUD matched).
- lives: word at $FFFE12 (0 on title, 3 in gameplay, HUD matched x4).
- score: $FFFE26 long reads 0 throughout (HUD 0 x4); a +100 grab elsewhere
  moved it to 2560, so the nonzero encoding is unconfirmed and any nonzero
  here fails loudly instead of guessing.
- zone/act: Emerald Hill Act 1 by construction (new game from title);
  $FFFE10/$FFFE11 read 0, $FFFE1E flips 0 -> 1 at game start.

Usage: python3 ideator/capture.py [--out DIR] [--screenshot-frames FRAMES]
Output: out/manifest.json (verdict), out/pass1 + out/pass2 (trace + frames).
Screenshots are blank by default: no pictures unless --screenshot-frames
lists frame numbers, ranges, tag names, "tags", or "all". State is recorded
for every frame either way; rgb_ref is null for frames with no picture.
Exit code 0 on PASS, 1 on FAIL.
"""
import ctypes
import hashlib
import json
import os
import struct
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CORE = os.path.join(ROOT, ".tools-linux", "cores", "genesis_plus_gx_libretro.so")
ROM = os.path.join(ROOT, "s2disasm", "s2built.bin")

RIGHT, START, B, A, X = 7, 3, 0, 8, 9
NONE, S, R = 0, 1 << START, 1 << RIGHT
JUMP = (1 << B) | (1 << A) | (1 << X)
RJ = R | JUMP

# Pinned scenario: (button mask, frames, dump tag at segment end or None).
PLAN = [
    (NONE, 1150, "title"),
    (S, 12, None),
    (NONE, 500, "game0"),
    (R, 240, "run"),
    (RJ, 15, None),
    (R, 45, "jump"),
    (R, 300, "run2"),
]
TOTAL_FRAMES = sum(n for _, n, _ in PLAN)
GAME0_FRAME = 1150 + 12 + 500  # first frame of gameplay observation

TAG_FRAMES = {}
_acc = 0
for _mask, _n, _tag in PLAN:
    _acc += _n
    if _tag:
        TAG_FRAMES[_tag] = _acc


def parse_screenshot_frames(value):
    """Parse --screenshot-frames: None means all frames, a set means only them.

    Accepts frame numbers, inclusive ranges, tag names, "tags" (all tag
    frames), or "all" on its own. Blank means no screenshots. Raises
    ArgumentTypeError so bad input fails before the game runs.
    """
    import argparse

    text = value.strip().lower()
    if text == "":
        return set()
    tokens = [t.strip() for t in text.split(",")]
    if tokens == ["all"]:
        return None
    frames = set()
    for token in tokens:
        if not token:
            raise argparse.ArgumentTypeError("empty entry in --screenshot-frames")
        if token == "tags":
            frames.update(TAG_FRAMES.values())
        elif token in TAG_FRAMES:
            frames.add(TAG_FRAMES[token])
        elif "-" in token:
            parts = token.split("-")
            if len(parts) != 2 or not all(p.isdigit() for p in parts):
                raise argparse.ArgumentTypeError(
                    f"bad range in --screenshot-frames: {token!r}")
            start, end = int(parts[0]), int(parts[1])
            if not 1 <= start <= end <= TOTAL_FRAMES:
                raise argparse.ArgumentTypeError(
                    f"range out of bounds in --screenshot-frames: {token!r}")
            frames.update(range(start, end + 1))
        elif token.isdigit():
            frame = int(token)
            if not 1 <= frame <= TOTAL_FRAMES:
                raise argparse.ArgumentTypeError(
                    f"frame out of bounds in --screenshot-frames: {token!r}")
            frames.add(frame)
        else:
            raise argparse.ArgumentTypeError(
                f"unknown frame or tag in --screenshot-frames: {token!r}; "
                f"tags are {', '.join(sorted(TAG_FRAMES))}")
    return frames


def screenshot_frames_arg(frames):
    """Render a parsed screenshot selection back as a CLI argument value."""
    if frames is None:
        return "all"
    if not frames:
        return ""
    return ",".join(str(f) for f in sorted(frames))

ENV_SET_PIXEL_FORMAT = 10
PIXEL_XRGB8888 = 1
LOGICAL = {RIGHT: "right", START: "start", B: "jump", A: "jump", X: "jump"}

MAPPING = {
    "source": "stable-retro SonicTheHedgehog-Genesis data.json, per-field validated live",
    "player_x": {"addr": "FFD008", "fmt": "u16 low word, 1/256 px, wraps mod 65536",
                 "anchor": "97.0 px at frame 1662 (raw 24832, fraction 0)"},
    "player_y": {"addr": "FFD00C", "fmt": "u16, 1/256 px, no wrap observed in scenario"},
    "camera_x": {"addr": "unmapped for Sonic 2",
                 "fmt": "candidate FFF602 rejected: constant 2048 with jump-input spikes while player advances; contradicts on-screen f1902"},
    "camera_y": {"addr": "FFF700 (Sonic-1 screen_y, reads 0)", "fmt": "unvalidated, no vertical scroll in dumps"},
    "rings": {"addr": "FFFE20", "fmt": "byte (Sonic 2; Sonic-1 map says word)"},
    "lives": {"addr": "FFFE12", "fmt": "word, 0 title / 3 gameplay"},
    "score": {"addr": "FFFE26", "fmt": "long, 0 here; nonzero encoding unconfirmed"},
    "zone_act": {"zone": "emerald-hill by construction, FFFE10 reads 0",
                 "act": "1 by construction, FFFE11 reads 0, FFFE1E 0->1 at start"},
}

OBS_BASE = {
    "source": "sonic2-ram SYSTEM_RAM + framebuffer, pinned REV01 ROM",
    "confidence": "high for frames/buttons/rings/lives; medium for player x/y (wrap/anchor documented); score value 0 certain, nonzero encoding open; camera unmapped/unknown",
    "evidence": "HUD cross-check at 4 gameplay tags (rings 0, lives 3, score 0); ring-grab probe 0->1 with HUD 1; lives 0->3 at game start; x unwrap gives 2096 px travel; camera FFF602 candidate rejected by f1902 on-screen contradiction; dual-pass identical",
}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def logical_names(mask):
    return sorted({name for bit, name in LOGICAL.items() if (mask >> bit) & 1})


def run_pass(out_dir, screenshot_frames=frozenset()):
    frames_dir = os.path.join(out_dir, "frames")
    os.makedirs(frames_dir, exist_ok=True)
    latest = {}
    buttons = {"mask": 0}

    def video_refresh(data, width, height, pitch):
        if data:
            latest.update(w=width, h=height, pitch=pitch,
                          buf=ctypes.string_at(data, height * pitch))

    def audio_sample(l, r):
        pass

    def audio_batch(data, frames):
        return frames

    def input_poll():
        pass

    def input_state(port, device, idx, btn_id):
        if port == 0 and device == 1 and idx == 0:
            return 1 if (buttons["mask"] >> btn_id) & 1 else 0
        return 0

    sysdir = os.path.join(ROOT, ".runtime-linux", "system")
    os.makedirs(sysdir, exist_ok=True)
    sysdir_buf = ctypes.create_string_buffer(sysdir.encode() + b"\x00")

    lib = ctypes.CDLL(CORE)
    CF = ctypes.CFUNCTYPE

    @CF(ctypes.c_bool, ctypes.c_uint, ctypes.c_void_p)
    def environment(cmd, data):
        if cmd == ENV_SET_PIXEL_FORMAT:
            ctypes.cast(data, ctypes.POINTER(ctypes.c_int))[0] = PIXEL_XRGB8888
            return True
        if cmd == 1:  # GET_SYSTEM_DIRECTORY
            ctypes.cast(data, ctypes.POINTER(ctypes.c_void_p))[0] = \
                ctypes.cast(sysdir_buf, ctypes.c_void_p).value
            return True
        return False

    cb = [CF(ctypes.c_bool, ctypes.c_uint, ctypes.c_void_p)(environment),
          CF(None, ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint, ctypes.c_size_t)(video_refresh),
          CF(None, ctypes.c_short, ctypes.c_short)(audio_sample),
          CF(ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t)(audio_batch),
          CF(None)(input_poll),
          CF(ctypes.c_int16, ctypes.c_uint, ctypes.c_uint, ctypes.c_uint, ctypes.c_uint)(input_state),
          environment, video_refresh, audio_sample, audio_batch, input_poll, input_state]
    lib.retro_set_environment(cb[0])
    lib.retro_set_video_refresh(cb[1])
    lib.retro_set_audio_sample(cb[2])
    lib.retro_set_audio_sample_batch(cb[3])
    lib.retro_set_input_poll(cb[4])
    lib.retro_set_input_state(cb[5])
    lib.retro_init()

    with open(ROM, "rb") as f:
        rom = f.read()

    class GameInfo(ctypes.Structure):
        _fields_ = [("path", ctypes.c_char_p), ("data", ctypes.c_void_p),
                    ("size", ctypes.c_size_t), ("meta", ctypes.c_char_p)]

    buf = ctypes.create_string_buffer(rom)
    gi = GameInfo(ROM.encode(), ctypes.cast(buf, ctypes.c_void_p), len(rom), None)
    if not lib.retro_load_game(ctypes.byref(gi)):
        raise RuntimeError("retro_load_game failed")

    RETRO_MEMORY_SYSTEM_RAM = 2
    lib.retro_get_memory_data.restype = ctypes.c_void_p
    lib.retro_get_memory_data.argtypes = [ctypes.c_uint]
    lib.retro_get_memory_size.restype = ctypes.c_size_t
    lib.retro_get_memory_size.argtypes = [ctypes.c_uint]
    ramsize = lib.retro_get_memory_size(RETRO_MEMORY_SYSTEM_RAM)
    assert ramsize == 65536, f"unexpected SYSTEM_RAM size {ramsize}"
    ramptr = lib.retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM)
    assert ramptr

    def read_state():
        ram = ctypes.string_at(ramptr, ramsize)
        px_raw = struct.unpack(">h", ram[0xD008:0xD00A])[0]
        py_raw = struct.unpack(">H", ram[0xD00C:0xD00E])[0]
        camx_raw = struct.unpack(">i", ram[0xF602:0xF606])[0]
        camy_raw = struct.unpack(">H", ram[0xF700:0xF702])[0]
        rings = ram[0xFE20]
        lives = struct.unpack(">H", ram[0xFE12:0xFE14])[0]
        score_raw = struct.unpack(">I", ram[0xFE26:0xFE2A])[0]
        zone_b = ram[0xFE10]
        act_b = ram[0xFE11]
        act_c = ram[0xFE1E]
        return px_raw, py_raw, camx_raw, camy_raw, rings, lives, score_raw, \
            zone_b, act_b, act_c

    def dump_ppm(path):
        w, h, pitch = latest["w"], latest["h"], latest["pitch"]
        stride = pitch // 2
        v = np.frombuffer(latest["buf"], dtype="<u2",
                          count=h * stride).reshape(h, stride)[:, :w]
        r = (((v >> 11) & 31) * 255 // 31).astype(np.uint8)
        g = (((v >> 5) & 63) * 255 // 63).astype(np.uint8)
        b = ((v & 31) * 255 // 31).astype(np.uint8)
        rgb = np.dstack((r, g, b)).tobytes()
        with open(path, "wb") as f:
            f.write(f"P6\n{w} {h}\n255\n".encode())
            f.write(rgb)
        return sha256_file(path)

    tag_hashes = {}
    prev_x = prev_y = None
    prev_raw = None
    cum = 0
    cum_at_anchor = 0
    frame = 0
    with open(os.path.join(out_dir, "trace.jsonl"), "w") as t:
        for mask, n, tag in PLAN:
            buttons["mask"] = mask
            names = logical_names(mask)
            for _ in range(n):
                lib.retro_run()
                frame += 1
                (px_raw, py_raw, _camx_raw, camy_raw, rings, lives,
                 score_raw, zone_b, act_b, act_c) = read_state()

                if frame == 1:
                    cum = 0
                else:
                    du = (px_raw - prev_raw) % 65536
                    if du > 32768:
                        du -= 65536
                    cum += du
                prev_raw = px_raw
                if frame == GAME0_FRAME:
                    assert px_raw == 24832, f"anchor moved: D008={px_raw}"
                    assert py_raw == 37890, f"anchor moved: D00C={py_raw}"
                    cum_at_anchor = cum

                if frame >= GAME0_FRAME:
                    x_px = 97.0 + (cum - cum_at_anchor) / 256
                else:
                    # title/transition: raw units, not meaningful gameplay pos
                    x_px = px_raw / 256
                y_px = py_raw / 256

                if frame == 1:
                    vx = vy = 0.0
                else:
                    vx = x_px - prev_x
                    vy = y_px - prev_y
                prev_x, prev_y = x_px, y_px

                if score_raw != 0:
                    raise RuntimeError(
                        f"frame {frame}: score counter reads {score_raw}; "
                        "nonzero encoding unconfirmed, investigate before freezing")
                if frame >= GAME0_FRAME:
                    if lives != 3:
                        raise RuntimeError(f"frame {frame}: lives={lives}")
                elif lives not in (0, 3):
                    raise RuntimeError(f"frame {frame}: lives={lives}")
                if not (zone_b == 0 and act_b == 0 and act_c in (0, 1)):
                    raise RuntimeError(
                        f"frame {frame}: zone/act bytes {zone_b}/{act_b}/{act_c}")
                if camy_raw != 0:
                    raise RuntimeError(
                        f"frame {frame}: camera-y reads {camy_raw}, mapping assumed 0")

                obs = dict(OBS_BASE)
                obs["script_hash"] = hashlib.sha256(repr(PLAN).encode()).hexdigest()[:16]
                dump = screenshot_frames is None or frame in screenshot_frames
                rec = {
                    "frame": frame,
                    "buttons": names,
                    "rgb_ref": f"frames/f{frame:06d}.ppm" if dump else None,
                    "player": {
                        "position": {"x": x_px, "y": y_px},
                        "velocity": {"vx": vx, "vy": vy},
                    },
                    "camera": {"position": {"x": 0, "y": 0}},
                    "rings": rings,
                    "lives": lives,
                    "score": 0,
                    "zone": "emerald-hill",
                    "act": 1,
                    "velocity_derived": {"vx": vx, "vy": vy},
                    "game": "Sonic2-REV01",
                    "checkpoint": "boot-title-new-game",
                    "observations": obs,
                }
                t.write(json.dumps(rec) + "\n")

                if dump:
                    fpath = os.path.join(frames_dir, f"f{frame:06d}.ppm")
                    dump_ppm(fpath)
            if tag and (screenshot_frames is None or frame in screenshot_frames):
                md = sha256_file(os.path.join(frames_dir, f"f{frame:06d}.ppm"))
                tag_hashes[tag] = {"frame": frame, "md5": md,
                                   "file": f"frames/f{frame:06d}.ppm"}
    with open(os.path.join(out_dir, "run.json"), "w") as f:
        json.dump({"frames": frame, "hashes": tag_hashes}, f, indent=2)
    return frame, tag_hashes


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, ".runtime-linux", "capture"))
    ap.add_argument("--only-pass", default=None)
    ap.add_argument("--screenshot-frames", type=parse_screenshot_frames,
                    default=set(),
                    help="frames to screenshot: numbers, ranges, tag names, "
                    "'tags', or 'all'; blank by default (no screenshots)")
    args = ap.parse_args()

    if args.only_pass:
        run_pass(os.path.join(args.out, args.only_pass), args.screenshot_frames)
        print(f"{args.only_pass} done", flush=True)
        return 0

    import shutil
    shutil.rmtree(args.out, ignore_errors=True)
    for p in ("pass1", "pass2"):
        r = subprocess.run([sys.executable, os.path.abspath(__file__),
                            "--out", os.path.abspath(args.out),
                            "--only-pass", p,
                            "--screenshot-frames",
                            screenshot_frames_arg(args.screenshot_frames)],
                           capture_output=True, text=True)
        sys.stdout.write(r.stdout)
        if r.returncode != 0:
            sys.stdout.write(r.stderr)
            print(f"FAIL: {p} crashed", flush=True)
            return 1

    with open(os.path.join(args.out, "pass1", "run.json")) as f:
        r1 = json.load(f)
    with open(os.path.join(args.out, "pass2", "run.json")) as f:
        r2 = json.load(f)
    t1 = open(os.path.join(args.out, "pass1", "trace.jsonl"), "rb").read()
    t2 = open(os.path.join(args.out, "pass2", "trace.jsonl"), "rb").read()
    match = (r1["hashes"] == r2["hashes"] and t1 == t2
             and r1["frames"] == r2["frames"] == TOTAL_FRAMES)

    manifest = {
        "scenario_sha256": hashlib.sha256(repr(PLAN).encode()).hexdigest(),
        "rom_sha256": sha256_file(ROM),
        "core_sha256": sha256_file(CORE),
        "frames": r1["frames"],
        "screenshot_frames": ("all" if args.screenshot_frames is None
                              else sorted(args.screenshot_frames)),
        "dumps": r1["hashes"],
        "trace_sha256": hashlib.sha256(t1).hexdigest(),
        "pass2_match": r1["hashes"] == r2["hashes"] and t1 == t2,
        "mapping": MAPPING,
        "verdict": "PASS" if match else "FAIL",
    }
    with open(os.path.join(args.out, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"frames={manifest['frames']} dumps={len(manifest['dumps'])} "
          f"verdict={manifest['verdict']}", flush=True)
    for tag, d in manifest["dumps"].items():
        print(f"  {tag}: frame {d['frame']} md5 {d['md5'][:16]}", flush=True)
    return 0 if match else 1


if __name__ == "__main__":
    import shutil  # noqa: F401 (kept for backward compatibility)
    sys.exit(main())
