# Sonic control and capture harness contract

This is proposed implementation work around an existing binary. Read only emulator outputs and measurement metadata; do not inspect Sonic source or executable instructions. Reading tool/API documentation and a RAM-address mapping is permitted; those mappings do not supply mechanic acceptance rules.

## Control: deterministic screen interaction

Use one Stable-Retro environment. Its documented API supports creation/reset, image observations, mapped `info` values, and `.bk2` replay files containing initial state and controller inputs. An action script records the actual buttons delivered to the emulator.

Proposed agent-facing operations:

| Operation | Behavior |
| --- | --- |
| `reset(checkpoint)` | Restore the pinned emulator save state, clear controller holds, perform the runner's fixed reset/warm-up procedure, and capture frame 0. |
| `act(buttons, frames)` | Apply a complete held-button mask for exactly that many emulator frames. Capture every intermediate frame; return the final image and frame index to the ideator. |
| `observe()` | Return the current image and frame index without advancing. |
| `replay(script)` | Reset, expand the script's segments into per-frame masks, and execute them in order without agent intervention. |

Logical buttons are `left`, `right`, `up`, `down`, `jump`, and `start`. At setup, validate their mapping to the emulator's actual Genesis button names. Bind `jump` to one working button and pin it; do not assume a button-vector order. Each segment replaces the full mask; an empty mask releases everything. Reject contradictory/unsupported buttons and invalid frame counts.

Frame 0 is the observation returned after the complete reset procedure, including any backend warm-up. For frame n: apply its buttons, advance once, capture the returned RGB image and mapped state, then assign index n. Stop and wait between requests. Rendering a preview never steps the emulator. Disable unsolicited keyboard/gamepad input. There is no `sleep(seconds)` in a gameplay script.

Record emulator/core version, options, ROM hash, checkpoint hash, input mapping, script hash, and native frame-rate metadata. Compare in emulator frames; do not assume one frame equals 1/60 second. Retain both logical inputs and the masks actually delivered. A timed-out action must not be blindly retried: resolve its completed frame index or restore the checkpoint and replay.

## Capture: one record per frame

The recorder consumes the control harness's step result synchronously. Images and state must refer to the same completed frame. It can buffer file writes, but must preserve all records and their order.

Minimum frame record:

| Field | Meaning |
| --- | --- |
| `frame`, `buttons`, `rgb_ref` | Emulator frame index, delivered mask, and original RGB-frame artifact. |
| `player.position` | Mapped x/y, with native coordinate conventions recorded and checked. |
| `camera.position` | Candidate camera fields `screen_x` / `screen_y`, validated through a scrolling probe. |
| `sonic.rings`, `lives`, `score`, `zone`, `act` | Directly mapped counters/identifiers from the original Sonic integration. |
| `player.velocity` | Optional x/y difference per emulator frame, explicitly labeled derived. |
| `observations` | Source, confidence, and evidence for each graded value or inferred event. |

The checked [original Sonic mapping](https://github.com/Farama-Foundation/stable-retro/blob/master/stable_retro/data/stable/SonicTheHedgehog-Genesis-v0/data.json) includes these named counters and coordinates. It does **not** include native velocity, grounded state, hitboxes, or an enemy/object table. Leave those unknown or add externally validated measurements when a selected mechanic needs them. Do not pass unobserved conditions.

Validate field meaning with controlled actions: move while the camera is still, cross a camera-scroll threshold, collect one visible ring, and repeat after reset. Check coordinate origin, signedness, and counter interpretation. Never infer grounded state from zero vertical velocity alone. A ring-count increase is initially a `ring_count_changed` event; label it a collection only when the isolated probe and frames support that cause.

## Checkpoints and replay evidence

Reach checkpoints using ordinary controller inputs, then save emulator state. Restoring a checkpoint restores the whole emulated system; do not write individual gameplay variables or fabricate a test room. Record the route used to reach each checkpoint.

Replay each script three times under the pinned environment. Require identical mapped fields and raw RGB frames before claiming exact determinism; compare emulator RAM as an additional check when available. Fail on missing/duplicate frames or unexpected input. If results diverge, retain the first differing frame and investigate initialization/options/timing before freezing fixtures. Do not hide divergence by widening tolerances.

A fixture contains the run manifest, checkpoint, input script, state trace, frames, behavior description, and comparison assertions. Freeze target evidence before any later seed implementation. The ideator writes requirements; the running game supplies expected values.

## Runtime identity

The checked `SonicTheHedgehog-Genesis-v0/rom.sha` lists SHA-1 `69e102855d4389c3fd1a8f3dc7d193f8eee5fe5b`. Check a supplied ROM against that integration before using its mappings; record a SHA-256 for the experiment as well. The plan does not supply a ROM or assert that one was installed.

References: [Python API/replays](https://stable-retro.farama.org/python/) · [Save states and measurement mappings](https://stable-retro.farama.org/integration/) · [ROM identity](https://github.com/Farama-Foundation/stable-retro/blob/master/stable_retro/data/stable/SonicTheHedgehog-Genesis-v0/rom.sha)
