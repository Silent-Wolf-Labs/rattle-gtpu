# Building and testing

[README.md](README.md) says what this project is and what it found.

## Build

You need x86-64 Linux with AVX2, [Bazelisk](https://github.com/bazelbuild/bazelisk) as `bazel`, and [swl-rattle v0.1.2](https://github.com/Silent-Wolf-Labs/swl-rattle/releases/tag/v0.1.2). Say where it is in `user.bazelrc`:

```
common --override_module=rattle=/path/to/swl-rattle-v0.1.2-linux-x86_64-avx2/rattle
```

Then `bazel build //...` proves everything, and puts the programs in `build/bin/programs/encode/gtpuencode` and `build/bin/programs/decode/gtpudecode`. The first build also proves Rattle's own library, which takes a few minutes and about 9 GB of memory. With `--define checked=take` it uses recorded results for that library instead.

## Test

`tests/ci.sh results` downloads swl-rattle, builds with the recorded results, and runs the tests, which need `tshark`, `gcc` and `rustc`. `tests/ci.sh cold` proves Rattle's own library too. The tests:

| Test | What it checks |
|---|---|
| `tests/packets.py` | The programs on 18 packets written out by hand, and on 200 that the encoder made |
| `tests/wireshark.py` | That Wireshark reads 400 packets from each encoder, in C, Rust and Rattle, as we meant them |
| `tests/differential.py` | That `gtpudecode` and the C decoder in `research/decoders` agree on 3000 random packets, right and wrong |
| `tests/research.py` | That each language gets the same bugs and the same test packets, and that each number the READMEs state matches the recorded results. Also that the same-bugs picture shows the table that `demo/3-compare.sh` checks |
| `tests/ci.sh` | The first three above, and the first two demos, which check the C, Rust and Rattle programs |
| `tests/lint.sh` | The style of the Python, C and Rust, with the settings in `ruff.toml`, `.clang-format` and `rustfmt.toml`. Run it on its own: it needs ruff and clang-format, and CI doesn't run it |

CI runs these for each change, checks the scripts with shellcheck, and runs `demo/3-compare.sh`.

## The commit hook

`.githooks/pre-commit` runs shellcheck on each shell script that a commit adds or changes, and stops the commit if it finds a problem. Git doesn't turn on a repository's hooks by itself, so run `git config core.hooksPath .githooks` once in each clone. `git commit --no-verify` skips it.
