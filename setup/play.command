#!/bin/bash
set -euo pipefail

project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root_dir="$(cd -- "$project_dir/.." && pwd)"
emulator="$root_dir/.tools/RetroArch.app/Contents/MacOS/RetroArch"
core="$root_dir/.tools/cores/genesis_plus_gx_libretro.dylib"
rom="$root_dir/s2disasm/s2built.bin"

if [[ ! -x "$emulator" || ! -f "$core" ]]; then
  echo "The local emulator is missing. Run ./setup/setup.sh first." >&2
  exit 1
fi

if [[ ! -s "$rom" ]]; then
  "$project_dir/build.sh"
fi

mkdir -p "$root_dir/.runtime/saves" "$root_dir/.runtime/states" \
  "$root_dir/.runtime/screenshots" "$root_dir/.runtime/system"

{
  cat "$project_dir/emulator.cfg"
  printf '\nsavefile_directory = "%s"\n' "$root_dir/.runtime/saves"
  printf 'savestate_directory = "%s"\n' "$root_dir/.runtime/states"
  printf 'screenshot_directory = "%s"\n' "$root_dir/.runtime/screenshots"
  printf 'system_directory = "%s"\n' "$root_dir/.runtime/system"
  printf 'libretro_directory = "%s"\n' "$root_dir/.tools/cores"
  printf 'libretro_info_path = "%s"\n' "$root_dir/.tools/RetroArch.app/Contents/Resources/info"
  printf 'core_options_path = "%s"\n' "$root_dir/.runtime/core-options.cfg"
  printf 'assets_directory = "%s"\n' "$root_dir/.tools/RetroArch.app/Contents/Resources/assets"
} > "$root_dir/.runtime/retroarch.cfg"

cd "$root_dir"
exec "$emulator" --config "$root_dir/.runtime/retroarch.cfg" \
  -L "$core" "$rom" "$@"
