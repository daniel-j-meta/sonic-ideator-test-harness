# Sonic the Hedgehog MVP plan

## 1. Control harness

- Wrap one Stable-Retro environment running the original Genesis Sonic binary as a black box.
- Expose `reset(checkpoint)`, `act(buttons, frames)`, `observe()`, and `replay(script)`. Apply controller inputs for exact emulator-frame counts; observing the screen must not advance the game.
- Pin the ROM, core/version, options, checkpoint, and button mapping. Only this harness advances the emulator; agent thinking time and network latency do not affect simulation.

[Control contract](HARNESS.md)

## 2. Test-state capture

- After every emulator step, record the delivered buttons, frame index, RGB image, and mapped state from that same frame.
- Capture player x/y, camera x/y, rings, lives, score, zone, and act. Validate their meaning through movement, scrolling, ring collection, and reset probes.
- Store frame records as JSONL with image references. Label calculated velocity as derived; leave grounded state, hitboxes, and unmapped objects unknown. Read measurements, never Sonic source or disassembly.

## 3. Test bench

- Package each mechanic as a checkpoint, [input script](input-script.example.json), expected state trace, images, and assertions. Generate expected values by running the binary.
- Replay each script three times and compare frame-aligned images/state. Report the first difference; reject missing or duplicate frames.
- Cover movement/coasting, jump press/release, and ring collection with positive and boundary cases. Check that altered inputs change the relevant recorded outcome and duplicated ring-count events fail the assertions.
- A separate test-harness agent reproduces the ideator's description and adds independent probes. Freeze recorded expectations before any later implementation.

## 4. Ideator

- Give the agent screen frames and input history only, plus the control-harness operations.
- Let it explore with short action sequences, isolate one mechanic, and save its actions as a replayable script.
- Produce a behavior instruction, starting checkpoint, script, evidence frames, boundary cases, and unknowns. Describe observable outcomes without prescribing algorithms or guessing measurements.

[Ideator instructions](IDEATOR.md)
