#!/bin/bash
set -euo pipefail

project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root_dir="$(cd -- "$project_dir/.." && pwd)"
# setup-linux.sh exports LUA_BIN to point at the Linux Lua build.
lua_bin="${LUA_BIN:-$root_dir/.tools/lua/lua}"

if [[ ! -x "$lua_bin" ]]; then
  echo "The local Lua runtime is missing. Run setup first." >&2
  exit 1
fi

cd "$root_dir/s2disasm"
"$lua_bin" build.lua
test -s s2built.bin
echo "Built: $root_dir/s2disasm/s2built.bin"
if command -v md5 >/dev/null; then
  rom_md5="$(md5 -q s2built.bin)"
else
  rom_md5="$(md5sum s2built.bin | cut -d' ' -f1)"
fi
if [[ "$rom_md5" == "9feeb724052c39982d432a7851c98d3e" ]]; then
  echo "ROM is bit-perfect with Sonic 2 REV01."
fi
