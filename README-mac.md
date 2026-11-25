# Build and boot Sonic 2 locally on macOS

The Sonic 2 Git checkout is in `s2disasm/`. The scripts beside it download local tools, assemble a Sega Genesis ROM, and boot it in RetroArch.

## First-time setup and boot

Requirements: macOS, an internet connection for initial downloads, and Apple's Command Line Tools. If the tools are missing, install them once with `xcode-select --install` and finish the installer before continuing.

```sh
cd /Users/danieljomaa/side-scoller-mvp
./setup.sh
```

`setup.sh` checks out the source if needed, builds Lua and the Genesis emulator core, extracts RetroArch, builds `s2built.bin`, and launches the game. Everything it installs stays under this project folder; it does not require Homebrew or `sudo`.

To prepare the checkout without opening a game window:

```sh
./setup.sh --no-run
```

Setup can be run again: it reuses installed tools and cached downloads, preserves the existing Sonic source and edits, and rebuilds the ROM. If you copy these scripts and `emulator.cfg` into another empty folder, the same setup command creates the source checkout and tools there. The scripts resolve paths relative to their own location.

## Play

Double-click `play.command` in Finder, or run:

```sh
./play.command
```

Controls: arrow keys to move, Enter to start or pause, A/S/D to jump, F1 for the emulator menu, and Escape to quit.

## Rebuild after editing the assembly

```sh
./build.sh
./play.command
```

The ROM is `s2disasm/s2built.bin`. The default unmodified build matches Sonic 2 REV01 byte for byte. The build script confirms that match when the ROM has the original MD5 hash; edited ROMs can legitimately differ.

## Pinned dependencies and local files

- [Sonic Retro source](https://github.com/sonicretro/s2disasm/tree/fe84155bfa0763c03056b28852c7bb7750e9ae6f): revision `fe84155bfa0763c03056b28852c7bb7750e9ae6f`, used when creating a fresh source checkout.
- Lua 5.4.8, built locally.
- RetroArch 1.22.2, the universal macOS app.
- [Genesis Plus GX](https://github.com/libretro/Genesis-Plus-GX/tree/099c962e7374eb84cae9bba180c9e0e49e767b40): revision `099c962e7374eb84cae9bba180c9e0e49e767b40`, built for the current Mac's architecture.
- 7-Zip 26.06, used to extract RetroArch's disk image without mounting it.

Download URLs and SHA-256 checksums are pinned in `setup.sh`. A fresh installation builds the emulator core from pinned source instead of depending on a changing nightly binary. Apple Silicon is validated here; the script also selects Intel binaries and build flags on an Intel Mac, which has not been tested here.

`.tools/` contains installed tools and cached downloads. `.runtime/` contains local configuration, saves, states, and screenshots. Build logs are in `.tools/cache/`. These generated directories are ignored by `.gitignore`. RetroArch may also create its standard macOS history and preferences folders.

The OpenGL renderer is selected in `emulator.cfg` because it successfully boots the title screen on this Mac. A Genesis BIOS is not required.

The original repository's usage disclaimer is in `s2disasm/readme.md`.
