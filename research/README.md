# Rattle vs C vs Rust

A research comparison: the same GTP-U decoder written in C, Rust and Rattle, given the same bugs and timed on the same traffic. It isn't part of the release, and the Bazel build skips this folder.

## See it side by side

```sh
tests/ci.sh results       # once, from the repository root
research/compare.py       # all five tests, about 15 s
research/compare.py 5     # one test
```

It needs `gcc`, `rustc` and Bazelisk as `bazel`. Each test builds and runs all three decoders now:

1. A normal 4G packet
2. A 5G packet with a flow number
3. Delete the check for a zero-length extension (the bug behind CVE-2023-23846)
4. Delete the check that an extension fits in the packet
5. Change one number, 64 to 65

At the end it prints the results of the full experiment below, which aren't run again.

## The full experiment

| | C | Rust | Rattle |
|---|---|---|---|
| Bugs refused by the compiler | 5 of 95 | 3 of 95 | 95 of 95 (proofs) |
| Bugs caught with tests and 20 s of fuzzing | 85 of 95 | 85 of 95 | |
| Time to decode a 4G / 5G packet | 1.8 / 3.6 ns | 1.4 / 3.4 ns | 2.2 / 3.6 ns |

The recorded results are in `out/`. What made them:

| Path | What it does |
|---|---|
| `bugs/decoder.c` | The decoder in C. The Rust one is made from `gtpu/src/lib.rt` by `bugs/mutants.py`. |
| `bugs/mutants.py` | Makes the same 95 bugs in all three, by rule: each number one up and one down, each operator swapped, each check deleted |
| `bugs/fuzz.sh`, `bugs/try.py` | For C and Rust: does the compiler, do the tests, or does a fuzzer catch each bug? Runs in a container from `bugs/Containerfile`. |
| `bugs/prove.py` | For Rattle: does each bug build? |
| `bugs/harmless.py` | 10 rewrites that don't change what the decoder does. Rattle refused 2 of them. |
| `bugs/report.py` | Sums up `out/bugs/*.json` |
| `traffic.py` | Writes made-up traffic. No real subscriber is in it. |
| `speed/` | Times encoding and decoding on one core: `build.sh`, `rattle.sh`, then `run.py` |
| `run.py`, `c/`, `rust/`, `rattle/` | An earlier timing that also includes the Open5GS and oxirush-gtp-u encoders |

The timings use code from Open5GS (AGPL-3.0) and oxirush-gtp-u, which isn't in this repository. `./fetch-third-party.sh` downloads them at the commits we used.

## Limits

It's one small decoder, and the bugs are mechanical changes, not bugs that people really wrote. The proofs show that the code matches our spec, not that the spec is right. The timings are from one machine.
