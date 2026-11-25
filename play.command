#!/bin/bash
set -euo pipefail

project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
emulator="$project_dir/.tools/RetroArch.app/Contents/MacOS/RetroArch"
core="$project_dir/.tools/cores/genesis_plus_gx_libretro.dylib"
rom="$project_dir/s2disasm/s2built.bin"

if [[ ! -x "$emulator" || ! -f "$core" ]]; then
  echo "The local emulator is missing. Run ./setup.sh first." >&2
  exit 1
fi

if [[ ! -s "$rom" ]]; then
  "$project_dir/build.sh"
fi

mkdir -p "$project_dir/.runtime/saves" "$project_dir/.runtime/states" \
  "$project_dir/.runtime/screenshots" "$project_dir/.runtime/system"

{
  cat "$project_dir/emulator.cfg"
  printf '\nsavefile_directory = "%s"\n' "$project_dir/.runtime/saves"
  printf 'savestate_directory = "%s"\n' "$project_dir/.runtime/states"
  printf 'screenshot_directory = "%s"\n' "$project_dir/.runtime/screenshots"
  printf 'system_directory = "%s"\n' "$project_dir/.runtime/system"
  printf 'libretro_directory = "%s"\n' "$project_dir/.tools/cores"
  printf 'libretro_info_path = "%s"\n' "$project_dir/.tools/RetroArch.app/Contents/Resources/info"
  printf 'core_options_path = "%s"\n' "$project_dir/.runtime/core-options.cfg"
  printf 'assets_directory = "%s"\n' "$project_dir/.tools/RetroArch.app/Contents/Resources/assets"
} > "$project_dir/.runtime/retroarch.cfg"

cd "$project_dir"
exec "$emulator" --config "$project_dir/.runtime/retroarch.cfg" \
  -L "$core" "$rom" "$@"
