# Sonic Ideator Test Harness

Black-box harness for driving a game binary, recording per-frame state, and
capturing screenshots. The game itself is never stored here; `bootstrap.sh`
pulls it and builds everything.

## Quick start

```sh
./bootstrap.sh        # fetch source, build ROM and emulator, boot the game
./bootstrap.sh --no-run
```

macOS and Linux share this repo. `bootstrap.sh` picks `setup.sh` or
`setup-linux.sh` for the platform. Details: [macOS](README-mac.md),
[Linux](README-linux.md).

## Layout

| Path | Purpose |
|---|---|
| `bootstrap.sh` | Pull pinned Sonic 2 source, hand off to platform setup |
| `setup.sh`, `play.command` | macOS build, tools, and boot |
| `setup-linux.sh`, `play-linux.sh` | Linux build, tools, and boot |
| `build.sh` | Assemble the ROM, verify it is bit-perfect REV01 |
| `headless-shot.py` | Drive the emulator core directly, no display needed |
| `recording-example/` | Mock binary plus harness, capture, and probe scripts |
| `shots/` | Sample real captures from `headless-shot.py` |
| `PLAN.md`, `HARNESS.md`, `IDEATOR.md` | Harness contract and explorer rules |

## Rules

Binary only. The harness sends inputs and reads outputs; it never inspects
game source or disassembly. See [HARNESS](HARNESS.md).

No fake or mock data, ever. See [AGENTS](AGENTS.md).
