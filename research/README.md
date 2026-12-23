# Rattle vs C vs Rust

A research comparison: the same GTP-U decoder written in C, Rust and Rattle, given the same bugs and timed on the same traffic. It isn't part of the release, and the Bazel build skips this folder.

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

At the end it prints the results of the full experiment below, which aren't run again. It exits with an error if a decoder without a bug gives a wrong answer, if Rattle builds a bug, if a model checker with the spec misses test 6's bug, or if the three timing programs disagree. What C and Rust do with a bug is only shown.

The live speed test is less exact than the recorded one: a screen recorder, heat or a laptop's power settings move it. Quote the recorded numbers, and use the live test to show that they hold on this machine now. Install clang and lld: test 7 then builds C as the recorded study did, with the same flags, and its times match the recorded ones. C (with clang) and Rust then share LLVM's code generator. Rattle has its own O3 backend. Without the same flags, C's times move by up to 1 ns, as the decoder lands elsewhere in memory. Test 7 says how it built C.

Diagrams [Comparison 1](../demo/diagrams/compare-1-same-bugs.png), [Comparison 2](../demo/diagrams/compare-2-95-bugs.png), [Comparison 3](../demo/diagrams/compare-3-differences.png) and [Comparison 4](../demo/diagrams/compare-4-speed.png) show tests 1 to 5, the full experiment without and with a model checker, how long each check takes as packets get bigger and what else differs, and the recorded speed.

## The full experiment

| | C | Rust | Rattle |
|---|---|---|---|
| Bugs refused by the compiler | 5 of 95 | 3 of 95 | 95 of 95 (proofs) |
| Bugs caught with tests and 20 s of fuzzing | 85 of 95 | 85 of 95 | |
| Bugs caught by a model checker and the spec, for packets up to 24 bytes | 95 of 95 (CBMC) | 95 of 95 (Kani, and the compiler for 1) | |
| Time to decode a 4G / 5G packet | 1.8 / 3.6 ns | 1.4 / 3.4 ns | 2.2 / 3.6 ns |
| Time to encode a 4G / 5G packet | 7.9 / 8.2 ns | 7.3 / 7.7 ns | 9.3 / 9.6 ns |
| Time to encode a 5G packet and transmit it over loopback, back to this machine | 2,142 ns | 2,145 ns | 2,149 ns |

The recorded results are in `out/`. `results.py` counts them, and `compare.py`, `bugs/report.py`, the diagrams and `tests/research.py` all use it, so no number is typed in twice. `tests/research.py` checks each number that this README and the main one state.

| Path | What it does |
|---|---|
| `compare.py` | The side-by-side tests above |
| `results.py` | Counts the recorded results in `out/` |
| `workspace.py` | A copy of the repository's Bazel workspace in `out/compare`, for building Rattle code with a bug or a rewrite in it, or the timing program |
| `traffic.py` | Writes made-up traffic. No real subscriber is in it. |
| `decoders/decoder.c`, `decoders/decoder.h` | The decoder in C, for both the bugs and the timing |
| `decoders/decoder.rs`, `decoders/encoder.rs` | The decoder and encoder in Rust, for the timing. For the bugs, `bugs/mutants.py` makes the Rust decoder from `gtpu/src/lib.rt`, and `bugs/head.rs` goes before it. |
| `bugs/mutants.py` | Makes the same 95 bugs in all three, by rule: each number one up and one down, each operator swapped, each check deleted |
| `bugs/harness.c`, `bugs/one.c`, `bugs/vectors.txt` | Run a C or Rust decoder on the 18 test packets, or on one packet. They are the packets of `tests/packets.py`. |
| `bugs/fuzz.sh`, `bugs/try.py` | For C and Rust: does the compiler, do the tests, or does a fuzzer catch each bug? Runs in a container from `bugs/Containerfile`. Writes `out/bugs/all.json`. |
| `bugs/prove.py` | For Rattle: does each bug build? Writes `out/bugs/rattle.json`. |
| `bugs/harmless.py` | 10 rewrites that don't change what the decoder does. Rattle refused 2 of them. Writes `out/bugs/harmless.json`. |
| `bugs/report.py` | Sums up the bug results, stage by stage |
| `checkers/spec.c`, `checkers/spec.rs` | `gtpu/specs/Lib.antt`'s `decode`, written again in C and Rust, rule by rule |
| `checkers/cbmc.c` | What CBMC checks in C: safety, then the spec, for every input up to a size. Kani's checks are at the end of `checkers/spec.rs`. |
| `checkers/checkers.py` | Gives each bug to CBMC and Kani. Writes `out/bugs/checkers.json`. |
| `checkers/sizes.py` | Times both on the decoders without a bug, for larger and larger packets, until one gives up. Writes `out/bugs/sizes.json`. |
| `speed/` | The timing programs, one for each language. `build.sh`, `rattle.sh`, then `run.py` time them with the Open5GS and oxirush-gtp-u decoders too, in a container, and write `out/speed.json`. Test 7 builds them without those. |

The full timings use code from Open5GS (AGPL-3.0) and oxirush-gtp-u, which isn't in this repository. `./fetch-third-party.sh` downloads them at the commits we used. `compare.py` doesn't need them.

## Run the full experiment again

`demo/3-compare.sh` needs none of this. It needs x86-64 Linux with AVX2, Podman, a nightly Rust toolchain from rustup, and `tests/ci.sh results` once first. These steps write over the recorded results in `out/`; `git restore research/out` brings them back. Run everything from the repository root.

Build the three container images:

```sh
podman build -t gtpu-fuzz -f research/bugs/Containerfile research/bugs            # clang and libFuzzer
podman build -t gtpu-clang -f research/speed/Containerfile research/speed         # adds lld, on top of gtpu-fuzz
podman build -t gtpu-rattle -f research/speed/rattle.Containerfile research/speed # gcc and Bazel
```

The bugs in C and Rust, with 20 seconds for each fuzzer:

```sh
research/bugs/fuzz.sh baseline 5   # a quick check of the set-up
research/bugs/fuzz.sh all 20
```

The bugs in Rattle, in as many containers as you have memory for, each with its own copy of the workspace:

```sh
package=$PWD/build-tools/swl-rattle-v0.1.2-linux-x86_64-avx2
pairs=()
for i in 1 2 3 4; do
  work=$PWD/build-tools/prove/$i
  mkdir -p "$work"
  cp -r .bazelrc .bazelversion MODULE.bazel MODULE.bazel.lock gtpu "$work"
  echo "common --override_module=rattle=/opt/rattle/rattle" > "$work/user.bazelrc"
  podman run -d --rm --init --name "gtpu-prove-$i" -v "$work":/work -v "$package":/opt/rattle:ro -w /work gtpu-rattle sleep infinity
  podman exec "gtpu-prove-$i" bazel run --define checked=take //gtpu:gtpu.dev   # the first build is the slow one
  pairs+=("gtpu-prove-$i=$work")
done
python3 research/bugs/prove.py research/out/bugs/rattle.json "${pairs[@]}"
podman stop gtpu-prove-{1..4}
```

The model checkers, which need Kani: `research/checkers/checkers.py`, then `research/checkers/sizes.py`.

The timings, each cell 25 times. `run.py` uses processor core 8; change `CORE` in it if you have fewer:

```sh
research/fetch-third-party.sh
research/speed/build.sh
research/speed/rattle.sh "$PWD/build-tools/speed-home" "$PWD/build-tools/swl-rattle-v0.1.2-linux-x86_64-avx2"
python3 research/traffic.py research/out
(cd research/speed && python3 run.py 25)
```

## With a model checker

Tests and fuzzing are what most C and Rust code gets. To be fair, we also gave C and Rust the tools that come closest to Rattle's proofs: a model checker, [CBMC](https://github.com/diffblue/cbmc) 6.11.0 for C and [Kani](https://github.com/model-checking/kani) 0.68.0 for Rust. Both are free. Each tries every input up to a size that we choose, here 24 bytes, and is asked two things: whether the decoder is safe, with no out-of-bounds read, overflow, panic or endless loop, and whether it also gives what the spec says. For that, we wrote `gtpu/specs/Lib.antt` again in C and in Rust, rule by rule. The decoders without a bug pass both.

| | C with CBMC | Rust with Kani |
|---|---|---|
| Bugs found by the safety check alone | 10 of 95 | 17 of 94 that build |
| Bugs found with the spec | 95 of 95 | 94 of 94 that build |
| Of the 10 that got past tests and fuzzing | all 10 | all 10 |
| Time for one check | 2.3 s at the median, 9.9 s at most | 25 s at the median, 82 s at most |

So with a spec and a model checker, C and Rust catch every one of these bugs too. It is the spec that finds them, and Rattle needs one as well. What differs is how:

- **In Rattle, the proofs are part of the language.** A program whose proof fails doesn't build. CBMC and Kani are separate tools, with a harness and the spec written in C or Rust, and they find nothing unless someone runs them. Rattle needs its spec too, and proofs written by hand: 111 lines of spec and 109 of proofs here.
- **Rattle's proof holds for packets of every size.** A model checker looks at packets up to a size, and its time grows fast with that size (`checkers/sizes.py`, on the decoders without a bug):

  | Packets up to | CBMC (C) | Kani (Rust) | Rattle |
  |---|---|---|---|
  | 24 bytes | 5 s | 37 s | |
  | 48 bytes | 111 s | 146 s | |
  | 96 bytes | gave up after 15 min | gave up after 15 min | |
  | Any size | not reached | not reached | 26 s to build and prove it all |

  Rattle's 26 s builds our code and proves it, using Rattle's saved proofs of its own library. Proving that library too takes a few minutes and about 9 GB of memory, once.

  A GTP-U packet can be up to 65,543 bytes. Each of these 95 bugs shows in packets of 24 bytes or fewer, so the limit didn't matter here, but a bug that only shows in larger packets would get past a model checker and not past Rattle.
- **Rattle's proof reaches the program that runs.** Our programs are built proved, so each executable is the one that Rattle's verified backend made from the proved code. Rattle's threat model, `docs/THREAT_MODEL.md` in its source, says what that still trusts, such as the `rattle` executable itself. CBMC and Kani check the source, and the C or Rust compiler is trusted.

## Existing libraries, for scale

The full timings also ran two GTP-U libraries that other people wrote, on the same traffic and machine:

| | Open5GS (C) | oxirush-gtp-u (Rust) |
|---|---|---|
| Time to decode a 4G / 5G packet | 2.0 / 5.9 ns | 5.8 / 22.4 ns |
| Time to encode a 4G / 5G packet | 8.4 / 9.9 ns | 12.2 / 33.2 ns |

These aren't a comparison of languages, and they aren't in the diagrams. Each library has its own design and does different work: oxirush, for example, builds a general packet value that a program can ask questions of, where our decoder gives only the tunnel, direction, flow and data. We didn't check that they accept and refuse the same packets as ours, as we did for our three. They show only that our decoders take no longer than GTP-U code already in use.

## Limits

It's one small decoder, and the bugs are mechanical changes, not bugs that people really wrote. The proofs show that the code matches our spec, not that the spec is right. We wrote the C and Rust versions of the spec ourselves, from Rattle's. We gave CBMC and Kani a size limit, as they are most often used. Both can also prove a decoder for every size if a person writes loop contracts, extra hints for each loop, and we didn't try that. The timings are from one machine.
