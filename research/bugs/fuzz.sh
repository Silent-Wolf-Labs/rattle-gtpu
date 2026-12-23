#!/usr/bin/env bash
# fuzz.sh baseline|all SECONDS
cd "$(dirname "$0")" && podman run --rm --init --network none --cap-drop all --cap-add SYS_PTRACE --memory 24g --pids-limit 8192 --tmpfs /tmp:exec,size=12g \
  -v "$PWD":/bugs:ro -v "$PWD/results":/out -v "$PWD/../..":/gtpu:ro -v "$HOME/.rustup/toolchains/nightly-x86_64-unknown-linux-gnu":/rust:ro \
  -e PATH=/rust/bin:/usr/bin:/bin -e PYTHONDONTWRITEBYTECODE=1 -w /bugs gtpu-fuzz python3 test_and_fuzz.py "$@"
