#!/usr/bin/env python3
"""Headless Sonic 2 capture: drive the Genesis Plus GX core directly, no display.

Usage: python3 headless-shot.py [--frames N] [--out DIR]
Runs a scripted input list, dumps chosen frames as PPM, prints geometry.
Real game pixels, straight from the core framebuffer.
"""
import argparse
import ctypes
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CORE = os.path.join(HERE, ".tools-linux", "cores", "genesis_plus_gx_libretro.so")
ROM = os.path.join(HERE, "s2disasm", "s2built.bin")

# libretro joypad ids
RIGHT, START, B, A, X = 7, 3, 0, 8, 9
JUMP = (1 << B) | (1 << A) | (1 << X)

ENV_SET_PIXEL_FORMAT = 10
PIXEL_XRGB8888 = 1

latest = {}


def video_refresh(data, width, height, pitch):
    if not data:
        return
    n = height * pitch
    latest["w"] = width
    latest["h"] = height
    latest["pitch"] = pitch
    latest["buf"] = ctypes.string_at(data, n)


def audio_sample(l, r):
    pass


def audio_batch(data, frames):
    return frames


def input_poll():
    pass


buttons = {"mask": 0}


def input_state(port, device, idx, btn_id):
    if port == 0 and device == 1 and idx == 0:
        return 1 if (buttons["mask"] >> btn_id) & 1 else 0
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, ".runtime-linux", "shots"))
    ap.add_argument("--dump-every", type=int, default=60)
    ap.add_argument("--frames", type=int, default=1200)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    lib = ctypes.CDLL(CORE)
    CF = ctypes.CFUNCTYPE

    sysdir = os.path.join(HERE, ".runtime-linux", "system")
    os.makedirs(sysdir, exist_ok=True)
    sysdir_b = sysdir.encode() + b"\x00"
    sysdir_buf = ctypes.create_string_buffer(sysdir_b)

    @CF(ctypes.c_bool, ctypes.c_uint, ctypes.c_void_p)
    def environment(cmd, data):
        if cmd == ENV_SET_PIXEL_FORMAT:
            ctypes.cast(data, ctypes.POINTER(ctypes.c_int))[0] = PIXEL_XRGB8888
            return True
        if cmd == 1:  # GET_SYSTEM_DIRECTORY
            ctypes.cast(data, ctypes.POINTER(ctypes.c_void_p))[0] = ctypes.cast(sysdir_buf, ctypes.c_void_p).value
            return True
        return False

    import faulthandler
    faulthandler.dump_traceback_later(240, exit=True)

    cb_env = CF(ctypes.c_bool, ctypes.c_uint, ctypes.c_void_p)(environment)
    cb_video = CF(None, ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint, ctypes.c_size_t)(video_refresh)
    cb_audio = CF(None, ctypes.c_short, ctypes.c_short)(audio_sample)
    cb_batch = CF(ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t)(audio_batch)
    cb_poll = CF(None)(input_poll)
    cb_state = CF(ctypes.c_int16, ctypes.c_uint, ctypes.c_uint, ctypes.c_uint, ctypes.c_uint)(input_state)
    lib.retro_set_environment(cb_env)
    lib.retro_set_video_refresh(cb_video)
    lib.retro_set_audio_sample(cb_audio)
    lib.retro_set_audio_sample_batch(cb_batch)
    lib.retro_set_input_poll(cb_poll)
    lib.retro_set_input_state(cb_state)
    lib.retro_init()

    with open(ROM, "rb") as f:
        rom = f.read()

    class GameInfo(ctypes.Structure):
        _fields_ = [("path", ctypes.c_char_p), ("data", ctypes.c_void_p),
                    ("size", ctypes.c_size_t), ("meta", ctypes.c_char_p)]

    buf = ctypes.create_string_buffer(rom)
    gi = GameInfo(ROM.encode(), ctypes.cast(buf, ctypes.c_void_p), len(rom), None)
    if not lib.retro_load_game(ctypes.byref(gi)):
        sys.exit("retro_load_game failed")

    def run(mask, n):
        buttons["mask"] = mask
        for _ in range(n):
            lib.retro_run()

    def dump(tag):
        # Core delivers RGB565 (2 bytes/pixel); content is w*2 bytes per row.
        w, h, pitch = latest["w"], latest["h"], latest["pitch"]
        path = os.path.join(args.out, f"f{tag}.ppm")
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
        print(f"dump {tag}: {w}x{h} pitch={pitch} rgb565 -> {path}", flush=True)

    print(f"rom={len(rom)} bytes", flush=True)
    out_seq = os.path.join(args.out, "seq")
    os.makedirs(out_seq, exist_ok=True)
    frame_no = [0]

    def step(mask, n, every=0, tag="s"):
        buttons["mask"] = mask
        for _ in range(n):
            lib.retro_run()
            frame_no[0] += 1
            if every and frame_no[0] % every == 0:
                w, h, pitch = latest["w"], latest["h"], latest["pitch"]
                path = os.path.join(out_seq, f"{tag}{frame_no[0]:05d}.ppm")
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
                print(f"dump {tag}{frame_no[0]:05d}", flush=True)

    step(0, 1150)            # boot to title
    step(1 << START, 12)
    step(0, 500)             # into Emerald Hill
    step(1 << RIGHT, 240)    # run right toward rings
    step((1 << RIGHT) | JUMP, 90, every=6, tag="jump")   # full jump arc
    step(1 << RIGHT, 300, every=30, tag="ring")          # ring run
    print("done", flush=True)


main()
