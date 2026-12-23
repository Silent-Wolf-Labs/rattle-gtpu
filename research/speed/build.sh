#!/usr/bin/env bash
cd "$(dirname "$0")/.." || exit; O=speed/third_party/open5gs/lib
mkdir -p speed/bin
podman run --rm --network none -v "$PWD":/b -w /b/speed gtpu-clang bash -c "cd /b; clang --version | head -1; clang -O3 -march=x86-64-v3 -flto -DOPEN5GS -fuse-ld=lld -w -Ispeed/shim -I$O -I$O/core -I$O/gtp -I$O/gtp/v2 -Idecoders -ffunction-sections -Wl,--gc-sections speed/bench.c $O/gtp/v2/build.c $O/gtp/util.c -o speed/bin/c" 2>&1 | grep -E 'error|undefined|version' | head
(cd speed/rust && RUSTFLAGS="-C target-cpu=x86-64-v3" cargo build -q --release --features real 2>&1 | grep -A7 '^error' | head -40; cp target/release/speed ../bin/rust)
