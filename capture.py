#!/usr/bin/env python3
"""Automatic capture: pinned script, manifest, self-checking rerun.

One command runs the whole thing twice in fresh processes and fails loudly
on any difference. No hand steps, no eyeballing.

Usage: python3 capture.py [--out DIR]
Output: out/manifest.json (verdict), out/pass1 + out/pass2 (trace + frames).
Exit code 0 on PASS, 1 on FAIL.
"""
import ctypes
import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CORE = os.path.join(HERE, ".tools-linux", "cores", "genesis_plus_gx_libretro.so")
ROM = os.path.join(HERE, "s2disasm", "s2built.bin")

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

ENV_SET_PIXEL_FORMAT = 10
PIXEL_XRGB8888 = 1
NAMES = {RIGHT: "R", START: "S", B: "J", A: "J", X: "J"}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def mask_names(mask):
    return sorted({name for bit, name in NAMES.items() if (mask >> bit) & 1})


def run_pass(out_dir):
    os.makedirs(os.path.join(out_dir, "frames"), exist_ok=True)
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

    sysdir = os.path.join(HERE, ".runtime-linux", "system")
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

    def dump_ppm(tag):
        w, h, pitch = latest["w"], latest["h"], latest["pitch"]
        path = os.path.join(out_dir, "frames", f"{tag}.ppm")
        with open(path, "wb") as f:
            f.write(f"P6\n{w} {h}\n255\n".encode())
            raw = latest["buf"]
            for y in range(h):
                row = raw[y * pitch:y * pitch + w * 2]
                out = bytearray()
                for x in range(0, w * 2, 2):
                    v = row[x] | (row[x + 1] << 8)
                    out.append(((v >> 11) & 31) * 255 // 31)
                    out.append(((v >> 5) & 63) * 255 // 63)
                    out.append((v & 31) * 255 // 31)
                f.write(out)
        return sha256_file(path)

    hashes = {}
    frame = 0
    with open(os.path.join(out_dir, "trace.jsonl"), "w") as t:
        for mask, n, tag in PLAN:
            buttons["mask"] = mask
            names = mask_names(mask)
            for _ in range(n):
                lib.retro_run()
                frame += 1
                rec = {"frame": frame, "buttons": names, "img": None}
                t.write(json.dumps(rec) + "\n")
            if tag:
                md = dump_ppm(f"f{frame:06d}-{tag}")
                hashes[tag] = {"frame": frame, "md5": md,
                               "file": f"frames/f{frame:06d}-{tag}.ppm"}
    with open(os.path.join(out_dir, "run.json"), "w") as f:
        json.dump({"frames": frame, "hashes": hashes}, f, indent=2)
    return frame, hashes


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, ".runtime-linux", "capture"))
    ap.add_argument("--only-pass", default=None)
    args = ap.parse_args()

    if args.only_pass:
        run_pass(os.path.join(args.out, args.only_pass))
        print(f"{args.only_pass} done", flush=True)
        return 0

    shutil.rmtree(args.out, ignore_errors=True)
    for p in ("pass1", "pass2"):
        r = subprocess.run([sys.executable, os.path.abspath(__file__),
                            "--out", os.path.abspath(args.out),
                            "--only-pass", p],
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
             and r1["frames"] == r2["frames"] == sum(n for _, n, _ in PLAN))

    manifest = {
        "scenario_sha256": hashlib.sha256(repr(PLAN).encode()).hexdigest(),
        "rom_sha256": sha256_file(ROM),
        "core_sha256": sha256_file(CORE),
        "frames": r1["frames"],
        "dumps": r1["hashes"],
        "pass2_match": r1["hashes"] == r2["hashes"] and t1 == t2,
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
    import shutil
    sys.exit(main())
