#!/usr/bin/env bash
# Checks the style of the Python, C and Rust in this repository, and changes nothing. The settings are in ruff.toml,
# .clang-format and rustfmt.toml, at the root.
#
# usage: tests/lint.sh   Needs ruff and clang-format (pip install ruff clang-format), and rustfmt and Clippy
# (rustup component add rustfmt clippy). To fix the layout instead: ruff format, clang-format -i, rustfmt.
set -euo pipefail
cd "$(dirname "$0")/.."

# research/speed/shim is a copy of Open5GS's own build settings, so it keeps Open5GS's style.
mapfile -t python < <(git ls-files '*.py')
mapfile -t c < <(git ls-files '*.c' '*.h' | grep -v '^research/speed/shim/')
mapfile -t rust < <(git ls-files '*.rs')

echo "== Python: ruff"
ruff format --check "${python[@]}"
ruff check "${python[@]}"

echo "== C: clang-format"
clang-format --dry-run -Werror "${c[@]}"

echo "== Rust: rustfmt and Clippy"
rustfmt --check --config-path rustfmt.toml "${rust[@]}"
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
# The timing program, which brings in decoder.rs and encoder.rs.
clippy-driver --edition=2024 -Cpanic=abort -Dwarnings research/speed/rust/src/main.rs -o "$out/speed"
# The demos' programs.
for name in encode decode; do
  clippy-driver --edition=2024 -Dwarnings "research/programs/$name.rs" -o "$out/$name"
done
# The bug experiment's Rust decoder: decoder_types.rs, then the decoder that research/bugs/mutants.py makes from decoder.rt.
python3 -I -c '
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, "research/bugs")
import mutants
sys.stdout.write("".join(mutants.rust("gtpu/src/decoder.rt")))
' > "$out/decoder.rs"
clippy-driver --edition=2024 -Cpanic=abort -Dwarnings --crate-type=staticlib "$out/decoder.rs" -o "$out/decoder.a"
# spec.rs is checked by Kani, with the decoder above in front of it; it only builds under Kani.

echo "All style checks passed."
