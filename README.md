# Sonic Ideator Test Harness

Black-box harness for driving a game binary, recording per-frame state, and capturing screenshots. The game itself is never stored here; setup fetches it and builds everything.

## Layout

- `setup/` — setup, ROM build, and macOS boot.
- `ideator/` — ideation prompt, game-driving and screenshot recorder, and diagrams built from a capture.
- `game_state/` — record schema, and a recorder entry point that delegates to the ideator recorder.

## Setup

```sh
./setup/bootstrap.sh --no-run
```

On macOS, setup builds Lua and the emulator core, extracts RetroArch, builds the ROM, and boots the game. On Linux, setup builds the same ROM and core for headless recording only; there is no interactive boot. Setup is rerunnable and reuses installed tools and cached downloads.

Pinned: Sonic 2 source `fe84155`, Lua 5.4.8, RetroArch 1.22.2, Genesis Plus GX `099c962`. The ROM must match Sonic 2 REV01; the build script checks this. macOS needs Apple's Command Line Tools. The OpenGL renderer is selected in the emulator config, and no Genesis BIOS is required. On macOS, boot with `./setup/play.command`: arrows move, Enter starts, A/S/D jump, F1 menu, Escape quits.

## Ideator

The ideator plays the original Genesis Sonic game as a black box, discovers one mechanic at a time, and produces an instruction describing its behavior as a possible addition to a seed game. It does not implement the mechanic.

It receives screen frames, frame indices, and input history only: no game source, disassembly, memory addresses, or internal explanations. It explores with short input sequences, restarts from the title screen to change one factor at a time, and saves the final probe as a deterministic script. Flat, quiet sections come first; slopes, springs, enemies, rolling, and damage are later probes, only when their effects can be isolated. The cap is 10,000 emulator frames per mechanic.

It starts from three open questions: how motion changes while holding, releasing, or reversing a direction; what changes with a short versus held jump, and with a second jump press before landing; and what visible contact collects a ring, what changes in the HUD, and whether the same ring location can award another pickup without restarting.

Per mechanic it produces: name and behavior instruction, starting situation, recorded actions, evidence frames, boundary cases, and unknowns. Outcomes are described, never classes, formulas, or algorithms. Numbers are used only after measurement, and observations stay separate from hypotheses. A test-harness agent then reproduces the description with the same fixed input script, checks measurements against frames, and adds an independent positive/negative script. Full prompt: `ideator/IDEATOR.md`.

## Game state

The recorder, in `ideator/`, drives the emulator core directly, with no window and no manual play. Run it with `python3 ideator/capture.py`; `game_state/capture.py` delegates to it. A fixed script of 2,262 frames covers boot, title, start, run, jump, and run on. Each step sets the inputs, steps one frame, and reads the result. Inputs replace the previous inputs in full.

After each frame it copies the game's working memory and records the frame number, inputs, player position, derived speed, rings, lives, score, zone, and act, plus notes on source, confidence, and evidence. Positions come from a Sonic 1 memory mapping checked live against this Sonic 2 build. Horizontal position wraps, so it is tracked change by change and anchored at the first gameplay frame, which must read exactly the known start, or the run fails. Speed is worked out from position change and labelled derived. The run fails if the score reads non-zero, or lives and zone markers are unexpected, because the non-zero score encoding is unconfirmed.

Camera position is not measured, is shown as zero, and is marked unknown. Grounded state, hitboxes, and enemies are not recorded. A ring-count increase is treated as a count change first, and called a collection only when an isolated probe and frames support that cause. Grounded state is never inferred from zero vertical speed alone.

Determinism is checked by running the same script twice, in fresh processes, and comparing both full records and the marked pictures captured. A summary gives the fingerprints of the script, game, core, and full record, plus a pass or fail verdict. Screenshots are blank by default: no pictures unless configured, with `--screenshot-frames`, listing frame numbers, ranges, tag names, `tags`, or `all`. State is still recorded for every frame, and unpictured frames carry no picture reference. A captured picture comes from the same frame as the state: the emulator supplies a picture after each frame, the harness expands it from 16-bit colour to 8-bit, and saves it at native size, with no scaling or smoothing. Diagrams in `ideator/` need the five tag frames, so run with `--screenshot-frames=tags`, and enlarge pictures by repeating pixels only.

Not built: the proposed control layer with reset, act, observe, and replay operations, saved checkpoints, and three replay runs. There is no checkpoint restore and nothing is written into game memory to set up a scene.

## Rules

Binary only: the harness sends inputs and reads outputs, never inspects game source or disassembly. No fake or mock data, ever: every capture, trace, screenshot, diagram, and number must come from a real run of the pinned binary through the checked-in scripts, and recorded artifacts state the exact command that regenerates them. All game interactions are scripted, with fixed frame counts, replayed from one command. Unknown or unmapped values are omitted or marked as such, never filled in.
