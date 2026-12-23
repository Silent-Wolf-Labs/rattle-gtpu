#!/usr/bin/env bash
# rattle.sh HOME PACKAGE: builds the Rattle program with the swl-rattle package. Both are full paths. HOME is a folder
# for Bazel's cache, which stays between runs.
cd "$(dirname "$0")" && mkdir -p bin "$1" && podman run --rm --init --security-opt no-new-privileges --memory 20g --memory-swap 20g --pids-limit 16384 -v "$1":/root -v "$2":/opt/rattle:ro -v "$PWD/rattle":/work -v "$PWD/../..":/gtpu:ro -v "$PWD/bin":/out -w /work localhost/gtpu-rattle bash -c 'bazel build --curses=no --color=no --symlink_prefix=/ --jobs=12 --define checked=take //:speed 2>&1 | grep -A9 "^error\|rror:\|success" | cut -c1-200 | head -50; cp -f $(find /root/.cache/bazel -path "*bin/speed" -type f | head -1) /out/rattle'
