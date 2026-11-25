# Sonic 2 on Linux

Linux port of the macOS flow in [README](README.md). The Mac scripts are
unchanged. Linux tools live in `.tools-linux/`, runtime files in
`.runtime-linux/`; only `s2disasm/` and the built ROM are shared, so one
checkout can move between machines.

## First-time setup and boot

Requirements: Linux x86_64, a display, a C compiler, and `git curl tar bsdtar
unzip make gcc`. The AppImage also needs FUSE (`libfuse2` on Debian/Ubuntu);
without it, extract once with `./RetroArch-Linux-*.AppImage --appimage-extract`
and run `squashfs-root/AppRun` instead of the `play-linux.sh` exec line.

```sh
./setup-linux.sh
```

To prepare without opening a game window:

```sh
./setup-linux.sh --no-run
```

## Play

```sh
./play-linux.sh
```

Controls match the Mac build: arrows to move, Enter to start or pause, A/S/D
to jump, F1 for the menu, Escape to quit.

## What the port changes

| Mac | Linux |
|---|---|
| `make macosx` Lua, needs Xcode | `make posix` Lua, no readline headers needed |
| RetroArch Metal `.dmg` via 7zz | RetroArch 1.22.2 `.7z` via `bsdtar`, AppImage plus its `.home` config dir |
| `genesis_plus_gx_libretro.dylib`, `platform=osx` | `genesis_plus_gx_libretro.so`, `platform=unix`, same pinned revision |
| `md5 -q` ROM check | `md5 -q` when present, else `md5sum` |
| `.tools/`, `.runtime/` | `.tools-linux/`, `.runtime-linux/` |

Pinned downloads are identical where shared: Lua 5.4.8, Genesis Plus GX
`099c962`, Sonic 2 source `fe84155`. The Linux RetroArch 1.22.2 archive hash
is pinned inside `setup-linux.sh`.

`build.sh` accepts `LUA_BIN` so both setups share it; its default is still
the Mac Lua path.

## Troubleshooting

- `libjack.so.0` missing at boot: install your distro's JACK or PipeWire
  JACK compat package (for example `libjack-jackd2-0` on Debian/Ubuntu).
  Headless servers also need a display; the game window cannot open over
  plain SSH.
