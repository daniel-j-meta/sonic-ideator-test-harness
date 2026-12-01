#!/bin/bash
# Bootstrap: pull the Sonic 2 source the harness drives, then run platform setup.
#
# The s2disasm checkout is intentionally NOT stored in this repo. This script
# fetches it at the pinned revision and hands off to setup.sh (macOS) or
# setup-linux.sh (Linux), which build the ROM and the emulator.
#
# Usage: ./setup/bootstrap.sh [--no-run]
set -euo pipefail

project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root_dir="$(cd -- "$project_dir/.." && pwd)"
s2_revision=fe84155bfa0763c03056b28852c7bb7750e9ae6f

if [[ ! -f "$root_dir/s2disasm/build.lua" ]]; then
  if [[ -e "$root_dir/s2disasm" ]]; then
    echo "s2disasm exists but has no build.lua; remove it and rerun." >&2
    exit 1
  fi
  echo "Pulling Sonic 2 source at $s2_revision..."
  work_dir="$(mktemp -d)"
  trap 'rm -rf -- "$work_dir"' EXIT
  git clone --quiet --no-checkout --depth 1 \
    https://github.com/sonicretro/s2disasm.git "$work_dir/s2disasm"
  git -C "$work_dir/s2disasm" fetch --quiet --depth 1 origin "$s2_revision"
  git -C "$work_dir/s2disasm" checkout --quiet --detach "$s2_revision"
  mv -- "$work_dir/s2disasm" "$root_dir/s2disasm"
  trap - EXIT
else
  echo "Sonic 2 source already present."
fi

if [[ "$(uname -s)" == Darwin ]]; then
  exec "$project_dir/setup.sh" "$@"
else
  exec "$project_dir/setup-linux.sh" "$@"
fi
