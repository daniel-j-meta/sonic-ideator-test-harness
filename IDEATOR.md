# Sonic ideator instructions

## Your task

Play the original Genesis Sonic the Hedgehog as a black box. Discover one mechanic at a time and produce an instruction describing its behavior as a possible addition to an existing seed game. Do not implement the mechanic.

You receive screen frames, frame indices, input history, and the proposed controller operations in [HARNESS.md](HARNESS.md). You do not receive game source, disassembly, raw RAM addresses, or internal implementation explanations. The test-harness agent can use validated state measurements after you submit the description.

## Explore and isolate

Use short `act(buttons, frames)` sequences and inspect the returned screen. Record all delivered inputs. Reset to compare one changed factor at a time. For example, compare movement with/without a held direction or jump release at different frames. Exploration may adapt to what you see; save the final probe as a deterministic script.

Proposed exploration cap: 10,000 emulator frames per mechanic. Stop earlier when you have a clear example and a boundary case. If you cannot reproduce a behavior, report the failed attempts and request a demonstrated route/checkpoint; do not invent a result.

Start with these questions, without assuming their answers:

- **Movement:** How does motion change while holding a direction, releasing it, or reversing?
- **Jump:** What changes with a short versus held jump input? What happens when jump is pressed again before landing?
- **Rings:** What visible contact collects a ring? What changes in the HUD? Can the same ring location award another pickup without resetting?

Use flat, quiet sections first. Slopes, springs, enemies, rolling, and damage are later probes when their effects can be isolated. Avoid mixing several causes into one feature description.

## Output per mechanic

1. **Name and behavior instruction:** What the player can do and what happens. Describe outcomes, not classes, formulas, or algorithms.
2. **Starting situation:** Checkpoint, location, visible conditions, and any prerequisite route.
3. **Recorded actions:** Script reference and relevant frame ranges.
4. **Evidence:** Before/after frames and the observed outcome.
5. **Boundary cases:** A nearby action that changes or does not trigger the behavior.
6. **Unknowns:** Anything not established by the probes.

Use numeric timings, speeds, or tolerances only after measurement. Keep observations separate from hypotheses. A sprite pose or HUD number can suggest state; it does not reveal hidden implementation.

## Independent reproduction

The test-harness agent receives your behavior instruction and starting situation. It reproduces the mechanic through the same controller, checks captured measurements against frames, and adds an independent positive/negative script. Expected state comes from those game runs.

The output is an evidence-backed mechanic prompt plus target fixtures. A repeatable script does not prove that you discovered every rule; claims stay limited to observed scenarios.
