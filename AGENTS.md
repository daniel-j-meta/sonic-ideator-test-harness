# Agent rules

## No fake or mock data

Nothing committed here may be fabricated. Every capture, trace, screenshot,
diagram, and number must come from a real run of the pinned binary through
the checked-in scripts. No mock binaries, no placeholder fixtures, no
hand-drawn stand-ins, no invented measurements.

- Recorded artifacts must be reproducible: the commit or the docs state the
  exact command that regenerates them.
- Sample and example outputs must be labeled with the run that produced them.
- Unknown or unmapped values are omitted or marked as such, never filled in.
- A diagram may only show frames, values, and hashes from real captures.

## All game interactions are scripted

Every interaction with the game runs from a pinned input script with fixed
frame counts, replayed from one command. No ad-hoc manual play for captures,
no hand-driven runs, no eyeball verification in place of hashes. The script
reruns itself and fails loudly on any difference.
