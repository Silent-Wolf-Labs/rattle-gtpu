# Rattle vs C vs Rust

A research comparison: the same GTP-U decoder written in C, Rust and Rattle, given the same bugs and timed on the same traffic. It isn't part of the release, and the Bazel build skips this folder.

There are two experiments. Each has its own folder, with its scripts, its results and a README that says how to run it:

| Folder | Question |
|---|---|
| [`bugs/`](bugs/README.md) | Who catches the bugs? 95 of them, each [listed with its code in all three languages](bugs/BUGS.md). |
| [`speed/`](speed/README.md) | Is Rattle slower? |

## See it side by side

```sh
tests/ci.sh results       # once, from the repository root
demo/3-compare.sh         # all seven tests, about a minute
demo/3-compare.sh 5       # one test
```

`demo/3-compare.sh` runs `research/compare.py`. It needs `gcc`, `rustc` and Bazelisk as `bazel`, and for test 6 [Kani](https://github.com/model-checking/kani) 0.68.0: `cargo install --locked kani-verifier --version 0.68.0`, then `cargo kani setup`. Without Kani, test 6 is skipped. Each test builds and runs all three decoders now:

1. An ordinary 5G packet: all three decode it
2. A hostile packet whose extension says its length is 0: all three refuse it
3. Delete the check for length 0 (the bug behind CVE-2023-23846): C hangs, Rust crashes, Rattle doesn't build
4. Delete the check that an extension fits in the packet: C gives a wrong length, Rust crashes, Rattle doesn't build
5. Change one number, 64 to 65: C and Rust give a wrong answer and pass all 18 tests, Rattle doesn't build
6. Add a model checker to C and Rust, and give it test 5's bug again: CBMC and Kani find it when given the spec, and miss it without. It shows what each language needed added for that, and for which packets the answer holds.
7. Speed: times all three decoding 4G and 5G, and encoding 5G and transmitting it over loopback, on one core of this machine. `SPEED_ROUNDS` sets how many rounds, 15 by default. Before it times them, it checks that the three decode and encode the same traffic the same way.

At the end it prints the results of the full experiment below, which aren't run again. It exits with an error if a decoder without a bug gives a wrong answer, if Rattle builds a bug, if a model checker with the spec misses test 6's bug, if the three timing programs disagree, or if any language does something in tests 3 to 5 that the [same-bugs diagram](../demo/diagrams/compare-1-same-bugs.png) doesn't show.

The live speed test is less exact than the recorded one: a screen recorder, heat or a laptop's power settings move it. Quote the recorded numbers, and use the live test to show that they hold on this machine now. Install clang and lld: test 7 then builds C as the recorded study did, with the same flags, and its times match the recorded ones. C (with clang) and Rust then share LLVM's code generator. Rattle has its own O3 backend. Without the same flags, C's times move by up to 1 ns, as the decoder lands elsewhere in memory. Test 7 says how it built C.

The diagrams [Same bugs](../demo/diagrams/compare-1-same-bugs.png), [95 bugs](../demo/diagrams/compare-2-95-bugs.png), [Packet sizes](../demo/diagrams/compare-3-packet-sizes.png), [Decoding](../demo/diagrams/compare-4-decoding.png), [Encoding](../demo/diagrams/compare-5-encoding.png) and [Transmitting](../demo/diagrams/compare-6-transmitting.png) show who stops the bugs in tests 3 to 5, the full experiment without and with a model checker, what checking packets of every size takes in each language, and the recorded speed.

## The full experiment

| | C | Rust | Rattle |
|---|---|---|---|
| Bugs refused by the compiler | 5 of 95 | 3 of 95 | 95 of 95 (94 by a proof, 1 by the type check) |
| Bugs caught with tests and 20 s of fuzzing | 85 of 95 | 85 of 95 | |
| Bugs caught by a model checker and the spec, for packets of every size | 95 of 95 (CBMC) | 95 of 95 (Kani, and the compiler for 1) | |
| Time to decode a 4G / 5G packet | 1.6 / 3.6 ns | 1.4 / 3.4 ns | 2.3 / 3.6 ns |
| Time to encode a 4G / 5G packet | 7.9 / 8.4 ns | 7.3 / 7.7 ns | 9.3 / 9.6 ns |
| Time to encode a 5G packet and transmit it over loopback, back to this machine | 2,132 ns | 2,131 ns | 2,136 ns |

The recorded results are in each experiment's `results/`. `results.py` counts them, and `compare.py`, `bugs/report.py`, `bugs/BUGS.md`, the diagrams and `tests/research.py` all use it, so no number is typed in twice. `tests/research.py` checks each number that this README and the main one state.

Both experiments share these:

| Path | What it does |
|---|---|
| `programs/` | `gtpuencode` and `gtpudecode` in C and Rust, for `demo/1-round-trip.sh` and `demo/2-wireshark.sh` only |
| `compare.py` | The side-by-side tests above |
| `results.py` | Counts the recorded results of both experiments |
| `workspace.py` | A copy of the repository's Bazel workspace in `out/compare`, for building Rattle code with a bug or a rewrite in it, or the timing program. Not committed. |
| `rattle.Containerfile` | The container that builds the Rattle in the full experiments |
| `decoders/decoder.c`, `decoders/decoder.h` | The decoder in C, for the bugs, the timing and the demos |
| `decoders/encoder.c` | The encoder in C, for the timing and the demos |
| `decoders/decoder.rs`, `decoders/encoder.rs` | The decoder and encoder in Rust, for the timing and the demos. For the bugs, `bugs/mutants.py` makes the Rust decoder from `gtpu/src/decoder.rt`, and `bugs/decoder_types.rs` goes before it. |

The Rattle encoder and decoder are in [`../gtpu`](../gtpu), as the programs that we release are built from them.

## Limits

It's one small decoder, and the bugs are mechanical changes, not bugs that people really wrote. The proofs show that the code matches our spec, not that the spec is right. We wrote the C and Rust versions of the spec ourselves, from Rattle's. To check packets of every size, CBMC and Kani also need a rule for the loop, which we wrote, as Rattle's proof does. They are more often used with a size limit: see [the bugs](bugs/README.md#with-a-model-checker). The timings are from one machine.
