# Rattle vs C vs Rust

A research comparison: the same GTP-U decoder written in C, Rust and Rattle, given the same bugs and timed on the same traffic. It isn't part of the release, and the Bazel build skips this folder.

## See it side by side

```sh
tests/ci.sh results       # once, from the repository root
research/compare.py       # all five tests, about 10 s
research/compare.py 5     # one test
```

It needs `gcc`, `rustc` and Bazelisk as `bazel`. Each test builds and runs all three decoders now:

1. An ordinary 5G packet: all three decode it
2. A hostile packet whose extension says its length is 0: all three refuse it
3. Delete the check for length 0 (the bug behind CVE-2023-23846): C hangs, Rust crashes, Rattle doesn't build
4. Delete the check that an extension fits in the packet: C gives a wrong length, Rust crashes, Rattle doesn't build
5. Change one number, 64 to 65: C and Rust give a wrong answer and pass all 18 tests, Rattle doesn't build

Diagrams [Comparison 1](../demo/diagrams/compare-1-same-bugs.png), [Comparison 2](../demo/diagrams/compare-2-95-bugs.png) and [Comparison 3](../demo/diagrams/compare-3-speed.png) show these five tests, the full experiment and the speed.

At the end it prints the results of the full experiment below, which aren't run again.

## The full experiment

| | C | Rust | Rattle |
|---|---|---|---|
| Bugs refused by the compiler | 5 of 95 | 3 of 95 | 95 of 95 (proofs) |
| Bugs caught with tests and 20 s of fuzzing | 85 of 95 | 85 of 95 | |
| Time to decode a 4G / 5G packet | 1.8 / 3.6 ns | 1.4 / 3.4 ns | 2.2 / 3.6 ns |
| Time to encode a 4G / 5G packet | 7.9 / 8.2 ns | 7.3 / 7.7 ns | 9.3 / 9.6 ns |
| Time to encode and send a 5G packet through Linux | 2.14 µs | 2.14 µs | 2.15 µs |

The recorded results are in `out/`. What made them:

| Path | What it does |
|---|---|
| `bugs/decoder.c` | The decoder in C. The Rust one is made from `gtpu/src/lib.rt` by `bugs/mutants.py`. |
| `bugs/mutants.py` | Makes the same 95 bugs in all three, by rule: each number one up and one down, each operator swapped, each check deleted |
| `bugs/fuzz.sh`, `bugs/try.py` | For C and Rust: does the compiler, do the tests, or does a fuzzer catch each bug? Runs in a container from `bugs/Containerfile`. |
| `bugs/prove.py` | For Rattle: does each bug build? |
| `bugs/harmless.py` | 10 rewrites that don't change what the decoder does. Rattle refused 2 of them. |
| `bugs/report.py` | Sums up `out/bugs/*.json`, stage by stage |
| `traffic.py` | Writes made-up traffic. No real subscriber is in it. |
| `speed/` | Times encoding and decoding on one core: `build.sh`, `rattle.sh`, then `run.py` |
| `run.py`, `c/`, `rust/`, `rattle/` | An earlier timing that also includes the Open5GS and oxirush-gtp-u encoders |

The timings use code from Open5GS (AGPL-3.0) and oxirush-gtp-u, which isn't in this repository. `./fetch-third-party.sh` downloads them at the commits we used.

## Limits

It's one small decoder, and the bugs are mechanical changes, not bugs that people really wrote. The proofs show that the code matches our spec, not that the spec is right. The timings are from one machine.
