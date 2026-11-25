#!/bin/bash
# Fetch local dependencies, build the Sonic 2 ROM, and optionally boot it (Linux).
#
# Linux port of setup.sh. The Mac scripts are untouched. Linux tools live in
# .tools-linux/ and runtime files in .runtime-linux/ so one checkout can be
# shared with macOS. Only s2disasm/ and the built ROM are shared.
set -euo pipefail

case "${1:-}" in
  "") boot=true ;;
  --no-run) boot=false ;;
  -h|--help)
    echo "Usage: ./setup-linux.sh [--no-run]"
    echo "Downloads local tools and source, builds Sonic 2, and boots it (Linux)."
    exit 0 ;;
  *) echo "Usage: ./setup-linux.sh [--no-run]" >&2; exit 1 ;;
esac
if [[ $# -gt 1 ]]; then
  echo "Usage: ./setup-linux.sh [--no-run]" >&2; exit 1
fi
if [[ "$(uname -s)" != Linux ]]; then
  echo "This setup script requires Linux (use setup.sh on macOS)." >&2
  exit 1
fi
cpu_arch="$(uname -m)"
case "$cpu_arch" in
  x86_64) arch_dir=x86_64 ;;
  i386|i686) arch_dir=x86 ;;
  *) echo "Unsupported Linux architecture: $cpu_arch" >&2; exit 1 ;;
esac
for command_name in git curl tar bsdtar unzip sha256sum make gcc; do
  if ! command -v "$command_name" >/dev/null; then
    echo "Missing command: $command_name. Install it with your package manager first." >&2
    exit 1
  fi
done

project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
tools_dir="$project_dir/.tools-linux"
cache_dir="$tools_dir/cache"
mkdir -p "$cache_dir" "$tools_dir/lua" "$tools_dir/cores"
work_dir="$(mktemp -d "$tools_dir/setup.XXXXXX")"
trap 'rm -rf -- "$work_dir"' EXIT
build_jobs="$(nproc 2>/dev/null || echo 4)"
if [[ "$build_jobs" -gt 8 ]]; then build_jobs=8; fi
s2_revision=fe84155bfa0763c03056b28852c7bb7750e9ae6f
core_revision=099c962e7374eb84cae9bba180c9e0e49e767b40
retroarch_url="https://buildbot.libretro.com/stable/1.22.2/linux/$arch_dir/RetroArch.7z"
retroarch_sha=7d62da9a21397d6e1b9490785cedbeafd262781b50115076736fbe8a77ef30e9

download() {
  local filename="$1" url="$2" expected_sha="$3"
  local target="$cache_dir/$filename"
  if [[ -f "$target" ]] && ! echo "$expected_sha  $target" | sha256sum -c - >/dev/null 2>&1; then
    rm -f -- "$target"
  fi
  if [[ ! -f "$target" ]]; then
    echo "Downloading $filename..."
    curl --fail --location --silent --show-error --retry 3 \
      --connect-timeout 20 --output "$target.part" "$url"
    mv -- "$target.part" "$target"
  fi
  echo "$expected_sha  $target" | sha256sum -c - >/dev/null
}

if [[ ! -d "$project_dir/s2disasm" ]]; then
  echo "Checking out Sonic 2 source at $s2_revision..."
  git clone --quiet --no-checkout --depth 1 \
    https://github.com/sonicretro/s2disasm.git "$work_dir/s2disasm"
  git -C "$work_dir/s2disasm" fetch --quiet --depth 1 origin "$s2_revision"
  git -C "$work_dir/s2disasm" checkout --quiet --detach "$s2_revision"
  mv -- "$work_dir/s2disasm" "$project_dir/s2disasm"
fi
if [[ ! -f "$project_dir/s2disasm/build.lua" ]]; then
  echo "s2disasm exists but does not contain the expected build.lua." >&2
  exit 1
fi
if [[ ! -x "$tools_dir/lua/lua" ]]; then
  download lua-5.4.8.tar.gz https://www.lua.org/ftp/lua-5.4.8.tar.gz \
    4f18ddae154e793e46eeab727c59ef1c0c0c2b744e7b94219710d76f530629ae
  tar -xzf "$cache_dir/lua-5.4.8.tar.gz" -C "$work_dir"
  echo "Building Lua 5.4.8 (posix target: no readline dependency)..."
  make -C "$work_dir/lua-5.4.8" posix -j"$build_jobs" > "$cache_dir/lua-build.log" 2>&1 || {
      cat "$cache_dir/lua-build.log" >&2; exit 1;
    }
  install -m 755 "$work_dir/lua-5.4.8/src/lua" "$tools_dir/lua/lua"
  cp "$work_dir/lua-5.4.8/README" "$tools_dir/lua/README"
fi
if ! ls "$tools_dir"/RetroArch-Linux-*.AppImage >/dev/null 2>&1; then
  download "RetroArch-linux-$arch_dir.7z" "$retroarch_url" "$retroarch_sha"
  echo "Extracting RetroArch 1.22.2..."
  mkdir -p "$work_dir/emulator"
  bsdtar -xf "$cache_dir/RetroArch-linux-$arch_dir.7z" -C "$work_dir/emulator" \
    > "$cache_dir/emulator-extract.log" 2>&1 || {
      cat "$cache_dir/emulator-extract.log" >&2; exit 1;
    }
  appimage="$(find "$work_dir/emulator" -maxdepth 2 -name '*.AppImage' | head -1)"
  if [[ -z "$appimage" ]]; then
    echo "RetroArch AppImage not found in the archive." >&2; exit 1
  fi
  install -m 755 "$appimage" "$tools_dir/$(basename "$appimage")"
  if [[ -d "$appimage.home" ]]; then
    rm -rf -- "$tools_dir/$(basename "$appimage").home"
    cp -r "$appimage.home" "$tools_dir/$(basename "$appimage").home"
  fi
fi
core_so="$tools_dir/cores/genesis_plus_gx_libretro.so"
if [[ ! -f "$core_so" ]]; then
  download genesis-plus-gx-099c962.tar.gz \
    "https://codeload.github.com/libretro/Genesis-Plus-GX/tar.gz/$core_revision" \
    5146e86c16a0e7cf32206533434880f0b45cf294c0575a97ace7bda0e338d219
  tar -xzf "$cache_dir/genesis-plus-gx-099c962.tar.gz" -C "$work_dir"
  echo "Building Genesis Plus GX for $cpu_arch..."
  make -C "$work_dir/Genesis-Plus-GX-$core_revision" \
    -f Makefile.libretro platform=unix \
    CC=/usr/bin/cc CXX=/usr/bin/c++ GIT_VERSION=099c962 \
    -j"$build_jobs" > "$cache_dir/core-build.log" 2>&1 || {
      cat "$cache_dir/core-build.log" >&2; exit 1;
    }
  install -m 755 "$work_dir/Genesis-Plus-GX-$core_revision/genesis_plus_gx_libretro.so" \
    "$core_so"
fi

LUA_BIN="$tools_dir/lua/lua" "$project_dir/build.sh"
echo "Ready. Boot again with: $project_dir/play-linux.sh"
if [[ "$boot" == true ]]; then
  rm -rf -- "$work_dir"
  trap - EXIT
  exec "$project_dir/play-linux.sh"
fi
