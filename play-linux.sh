#!/bin/bash
# Boot the locally built Sonic 2 ROM in RetroArch (Linux).
#
# Linux counterpart of play.command. Uses .tools-linux/ and .runtime-linux/
# so macOS files are never touched. Needs a display; the AppImage also needs
# FUSE (package libfuse2) unless extracted first (see README-linux.md).
set -euo pipefail

project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
emulator="$(ls "$project_dir"/.tools-linux/RetroArch-Linux-*.AppImage 2>/dev/null | head -1)"
core="$project_dir/.tools-linux/cores/genesis_plus_gx_libretro.so"
rom="$project_dir/s2disasm/s2built.bin"

if [[ -z "$emulator" || ! -x "$emulator" || ! -f "$core" ]]; then
  echo "The local emulator is missing. Run ./setup-linux.sh first." >&2
  exit 1
fi

if [[ ! -s "$rom" ]]; then
  LUA_BIN="$project_dir/.tools-linux/lua/lua" "$project_dir/build.sh"
fi

home_dir="$emulator.home"
mkdir -p "$project_dir/.runtime-linux/saves" "$project_dir/.runtime-linux/states" \
  "$project_dir/.runtime-linux/screenshots" "$project_dir/.runtime-linux/system"

{
  cat "$project_dir/emulator.cfg"
  printf '\nsavefile_directory = "%s"\n' "$project_dir/.runtime-linux/saves"
  printf 'savestate_directory = "%s"\n' "$project_dir/.runtime-linux/states"
  printf 'screenshot_directory = "%s"\n' "$project_dir/.runtime-linux/screenshots"
  printf 'system_directory = "%s"\n' "$project_dir/.runtime-linux/system"
  printf 'libretro_directory = "%s"\n' "$project_dir/.tools-linux/cores"
  printf 'libretro_info_path = "%s"\n' "$home_dir/.config/retroarch/cores"
  printf 'core_options_path = "%s"\n' "$project_dir/.runtime-linux/core-options.cfg"
  printf 'assets_directory = "%s"\n' "$home_dir/.config/retroarch/assets"
} > "$project_dir/.runtime-linux/retroarch.cfg"

cd "$project_dir"
exec "$emulator" --config "$project_dir/.runtime-linux/retroarch.cfg" \
  -L "$core" "$rom" "$@"
