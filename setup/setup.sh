#!/bin/bash
# Fetch local dependencies, build the Sonic 2 ROM, and optionally boot it.
set -euo pipefail

case "${1:-}" in
  "") boot=true ;;
  --no-run) boot=false ;;
  -h|--help)
    echo "Usage: ./setup/setup.sh [--no-run]"
    echo "Downloads local tools and source, builds Sonic 2, and boots it."
    exit 0 ;;
  *) echo "Usage: ./setup/setup.sh [--no-run]" >&2; exit 1 ;;
esac
if [[ $# -gt 1 ]]; then
  echo "Usage: ./setup/setup.sh [--no-run]" >&2
  exit 1
fi
if [[ "$(uname -s)" != Darwin ]]; then
  echo "This setup script requires macOS." >&2
  exit 1
fi
cpu_arch="$(uname -m)"
case "$cpu_arch" in
  arm64)
    core_arch=arm
    sevenzip_name=7z2606-mac.tar.xz
    sevenzip_sha=b6f17920b4240940461dac8ef4009891881ac44d2a5ead625ede2ec8472185dd ;;
  x86_64)
    core_arch=intel
    sevenzip_name=7z2606-mac-x64.tar.xz
    sevenzip_sha=3af68b124052da7fc2a246c96b0bea6a68bfee389baa788f4cead1a133445586 ;;
  *) echo "Unsupported Mac architecture: $cpu_arch" >&2; exit 1 ;;
esac
for command_name in git curl tar unzip shasum make xcrun; do
  if ! command -v "$command_name" >/dev/null; then
    echo "Missing command: $command_name. Install Apple's Command Line Tools with: xcode-select --install" >&2
    exit 1
  fi
done
if ! sdk_path="$(xcrun --sdk macosx --show-sdk-path 2>/dev/null)"; then
  echo "Install Apple's Command Line Tools first: xcode-select --install" >&2
  exit 1
fi

project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root_dir="$(cd -- "$project_dir/.." && pwd)"
tools_dir="$root_dir/.tools"
cache_dir="$tools_dir/cache"
mkdir -p "$cache_dir" "$tools_dir/lua" "$tools_dir/cores"
work_dir="$(mktemp -d "$tools_dir/setup.XXXXXX")"
trap 'rm -rf -- "$work_dir"' EXIT
build_jobs="$(sysctl -n hw.logicalcpu)"
if [[ "$build_jobs" -gt 8 ]]; then build_jobs=8; fi
s2_revision=fe84155bfa0763c03056b28852c7bb7750e9ae6f
core_revision=099c962e7374eb84cae9bba180c9e0e49e767b40

download() {
  local filename="$1" url="$2" expected_sha="$3"
  local target="$cache_dir/$filename"
  if [[ -f "$target" ]] && ! echo "$expected_sha  $target" | shasum -a 256 -c - >/dev/null 2>&1; then
    rm -f -- "$target"
  fi
  if [[ ! -f "$target" ]]; then
    echo "Downloading $filename..."
    curl --fail --location --silent --show-error --retry 3 \
      --connect-timeout 20 --output "$target.part" "$url"
    mv -- "$target.part" "$target"
  fi
  echo "$expected_sha  $target" | shasum -a 256 -c - >/dev/null
}

if [[ ! -d "$root_dir/s2disasm" ]]; then
  echo "Checking out Sonic 2 source at $s2_revision..."
  git clone --quiet --no-checkout --depth 1 \
    https://github.com/sonicretro/s2disasm.git "$work_dir/s2disasm"
  git -C "$work_dir/s2disasm" fetch --quiet --depth 1 origin "$s2_revision"
  git -C "$work_dir/s2disasm" checkout --quiet --detach "$s2_revision"
  mv -- "$work_dir/s2disasm" "$root_dir/s2disasm"
fi
if [[ ! -f "$root_dir/s2disasm/build.lua" ]]; then
  echo "s2disasm exists but does not contain the expected build.lua." >&2
  exit 1
fi
if [[ ! -x "$tools_dir/lua/lua" ]]; then
  download lua-5.4.8.tar.gz https://www.lua.org/ftp/lua-5.4.8.tar.gz \
    4f18ddae154e793e46eeab727c59ef1c0c0c2b744e7b94219710d76f530629ae
  tar -xzf "$cache_dir/lua-5.4.8.tar.gz" -C "$work_dir"
  echo "Building Lua 5.4.8..."
  SDKROOT="$sdk_path" make -C "$work_dir/lua-5.4.8" macosx \
    CC=/usr/bin/cc -j"$build_jobs" > "$cache_dir/lua-build.log" 2>&1 || {
      cat "$cache_dir/lua-build.log" >&2; exit 1;
    }
  install -m 755 "$work_dir/lua-5.4.8/src/lua" "$tools_dir/lua/lua"
  cp "$work_dir/lua-5.4.8/README" "$tools_dir/lua/README"
fi
if [[ ! -x "$tools_dir/RetroArch.app/Contents/MacOS/RetroArch" ]]; then
  download RetroArch_Metal-1.22.2.dmg \
    https://buildbot.libretro.com/stable/1.22.2/apple/osx/universal/RetroArch_Metal.dmg \
    81b79121ba26d539064ae13b4d0419a120c3d165afbe656cf5f5412b15fdb434
  download "$sevenzip_name" \
    "https://github.com/ip7z/7zip/releases/download/26.06/$sevenzip_name" "$sevenzip_sha"
  mkdir "$work_dir/sevenzip"
  tar -xf "$cache_dir/$sevenzip_name" -C "$work_dir/sevenzip"
  echo "Extracting RetroArch 1.22.2..."
  "$work_dir/sevenzip/7zz" x "$cache_dir/RetroArch_Metal-1.22.2.dmg" \
    "-o$work_dir/emulator" -y > "$cache_dir/emulator-extract.log" 2>&1 || {
      cat "$cache_dir/emulator-extract.log" >&2; exit 1;
    }
  ditto "$work_dir/emulator/RetroArch/RetroArch.app" "$tools_dir/RetroArch.app"
fi
resources_dir="$tools_dir/RetroArch.app/Contents/Resources"
if [[ ! -d "$resources_dir/assets" || ! -d "$resources_dir/info" ]]; then
  unzip -q -o "$resources_dir/assets.zip" -d "$resources_dir"
fi
if [[ ! -f "$tools_dir/cores/genesis_plus_gx_libretro.dylib" ]]; then
  download genesis-plus-gx-099c962.tar.gz \
    "https://codeload.github.com/libretro/Genesis-Plus-GX/tar.gz/$core_revision" \
    5146e86c16a0e7cf32206533434880f0b45cf294c0575a97ace7bda0e338d219
  tar -xzf "$cache_dir/genesis-plus-gx-099c962.tar.gz" -C "$work_dir"
  echo "Building Genesis Plus GX for $cpu_arch..."
  SDKROOT="$sdk_path" make -C "$work_dir/Genesis-Plus-GX-$core_revision" \
    -f Makefile.libretro platform=osx arch="$core_arch" "ARCHFLAGS=-arch $cpu_arch" \
    CC=/usr/bin/cc CXX=/usr/bin/c++ OSX_LT_MAVERICKS=NO GIT_VERSION=099c962 \
    -j"$build_jobs" > "$cache_dir/core-build.log" 2>&1 || {
      cat "$cache_dir/core-build.log" >&2; exit 1;
    }
  install -m 755 "$work_dir/Genesis-Plus-GX-$core_revision/genesis_plus_gx_libretro.dylib" \
    "$tools_dir/cores/genesis_plus_gx_libretro.dylib"
fi

"$project_dir/build.sh"
echo "Ready. Boot again with: $project_dir/play.command"
if [[ "$boot" == true ]]; then
  rm -rf -- "$work_dir"
  trap - EXIT
  exec "$project_dir/play.command"
fi
