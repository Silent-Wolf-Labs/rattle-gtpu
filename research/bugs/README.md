# Experiment 1: who catches the bugs?

We put the same 95 small bugs, one at a time, in the decoder in C, Rust and Rattle, and looked at what catches each. **[BUGS.md](BUGS.md) lists all 95**: the code that each changes in each language, and what caught it. It also has a packet that shows each of the 10 that C and Rust missed.

The experiment has three parts:

1. **C and Rust with the usual tools:** the compiler, our tests and fuzzing.
2. **C and Rust with a model checker** and the spec, which is what comes closest to Rattle's proofs.
3. **Rattle**, whose proofs are part of the build. It refused all 95: 94 by a proof, and 1 by the type check, before any proof.

Everything that is only for this experiment is in this folder. It also uses the code under test, which is [`../decoders`](../decoders) for C and [`../../gtpu`](../../gtpu) for Rattle, and three files that both experiments share: `../results.py`, `../workspace.py` and `../rattle.Containerfile`.

| Path | What it does |
|---|---|
| `BUGS.md`, `write_bugs_page.py` | Every bug and what caught it, and the script that writes that page from the recorded results |
| `examples.py` | Runs a packet that shows each bug that C and Rust missed. Writes `results/examples.json`. |
| `mutants.py` | Makes the same 95 bugs in all three, by rule: each number one up and one down, each operator swapped, each check deleted |
| `harness.c`, `decode_one_packet.c`, `vectors.txt` | Run a C or Rust decoder on the 18 test packets, or on one packet. They are the packets of `tests/packets.py`. |
| `fuzz.sh`, `test_and_fuzz.py` | For C and Rust: does the compiler, do the tests, or does a fuzzer catch each bug? Runs in a container from `Containerfile`. Writes `results/all.json`. |
| `prove.py` | For Rattle: does each bug build? Writes `results/rattle.json`. |
| `prove_time.py` | Times the full build in Rattle, from a clean start and after an edit. Writes `results/prove_time.json`. The times in `results/rattle.json` are of the quick build, with other builds running, and only show how the study went. |
| `harmless.py` | 10 rewrites that don't change what the decoder does. Rattle refused 2 of them. Writes `results/harmless.json`. |
| `report.py` | Sums up the bug results, stage by stage |
| `checkers/spec.c`, `checkers/spec.rs` | `gtpu/specs/Lib.antt`'s `decode`, written again in C and Rust, rule by rule |
| `checkers/cbmc.c` | What CBMC checks in C: safety, then the spec, for every input up to a size. Kani's checks are at the end of `checkers/spec.rs`. |
| `checkers/checkers.py` | Gives each bug to CBMC and Kani. Writes `results/checkers.json`. |
| `checkers/every_size.py`, `every_size.c`, `every_size.rs`, `loop_rule.h` | Give both a rule for the decoder's loop, so that they check packets of every size, and give them each bug again. Writes `results/every_size.json`. |
| `checkers/sizes.py` | Times both on the decoders without a bug, for larger and larger packets, until one gives up. Writes `results/sizes.json`. |
| `results/` | The recorded results. |

## Run it again

You need x86-64 Linux with AVX2, Podman, a nightly Rust toolchain from rustup, and `tests/ci.sh results` once first. Run everything from the repository root. These steps write over the recorded results in `results/`; `git restore research/bugs/results` brings them back.

Build the two container images:

```sh
podman build -t gtpu-fuzz -f research/bugs/Containerfile research/bugs   # clang and libFuzzer
podman build -t gtpu-rattle -f research/rattle.Containerfile research      # gcc and Bazel
```

The bugs in C and Rust, with 20 seconds for each fuzzer:

```sh
research/bugs/fuzz.sh baseline 5   # a quick check of the set-up: writes results/baseline.json, not committed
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
python3 research/bugs/prove.py research/bugs/results/rattle.json "${pairs[@]}"
podman stop gtpu-prove-{1..4}
```

The model checkers, which need Kani: `research/bugs/checkers/checkers.py`, then `research/bugs/checkers/sizes.py` and `research/bugs/checkers/every_size.py`. Then, with nothing else running, `research/bugs/prove_time.py`.

Then `research/bugs/examples.py` and `research/bugs/write_bugs_page.py`, to bring `BUGS.md` up to date.

## With a model checker

Tests and fuzzing are what most C and Rust code gets. To be fair, we also gave C and Rust the tools that come closest to Rattle's proofs: a model checker, [CBMC](https://github.com/diffblue/cbmc) 6.11.0 for C and [Kani](https://github.com/model-checking/kani) 0.68.0 for Rust. Both are free. Each tries every input up to a size that we choose, at first 24 bytes, and is asked two things: whether the decoder is safe, with no out-of-bounds read, overflow, panic or endless loop, and whether it also gives what the spec says. For that, we wrote `gtpu/specs/Lib.antt` again in C and in Rust, rule by rule. The decoders without a bug pass both. Then we gave each a rule for the decoder's loop too, and it checked packets of every size against the spec.

| | C with CBMC | Rust with Kani |
|---|---|---|
| Bugs found by the safety check alone | 10 of 95 | 17 of 94 that build |
| Bugs found with the spec | 95 of 95 | 94 of 94 that build |
| Bugs found with the spec and a loop rule, for packets of every size | 95 of 95 | 94 of 94 that build |
| Of the 10 that got past tests and fuzzing | all 10 | all 10 |
| Time for one check, up to 24 bytes | 2.3 s at the median, 9.9 s at most | 25 s at the median, 82 s at most |

So with a spec and a model checker, C and Rust catch every one of these bugs too. It is the spec that finds them, and Rattle needs one as well. What differs is how:

- **In Rattle, the proofs are part of the language.** A program whose proof fails doesn't build. CBMC and Kani are separate tools, with a harness and the spec written in C or Rust, and they find nothing unless someone runs them. Rattle needs its spec too, and proofs written by hand: 112 lines of spec and 109 of proofs here.
- **All three can check packets of every size, with a rule for the loop.** Rattle's proof needs one. For CBMC and Kani it is optional, and without it their time grows fast with the size of packet (on the decoders without a bug):

  | Packets up to | CBMC (C) | Kani (Rust) | Rattle |
  |---|---|---|---|
  | 24 bytes, no loop rule | 5 s | 37 s | |
  | 48 bytes, no loop rule | 111 s | 146 s | |
  | 96 bytes, no loop rule | gave up after 15 min | gave up after 15 min | |
  | Every size, with a loop rule | 23 s | 20 s | 4.5 s after an edit, 37 s clean |

  The decoder reads extensions in a loop, and a bigger packet can go around it more times. Without a rule, CBMC and Kani copy out every turn that the loop could take, and solve all the copies together. With one, a tool proves that one turn, any turn, keeps the rule true, which covers any number of turns. The rule is the same in all three: at the start of each turn, the decoder and the spec are at the same place in the packet and know the same (`gtpu/proofs/Invariants.antt`, `checkers/loop_rule.h` and `checkers/every_size.rs`). With it, they also caught 95 of 95 bugs in C and 94 of the 94 that build in Rust.

  The rule is work in each: `loop_rule.h` and `every_size.c` are 90 lines and `every_size.rs` is 123, besides the spec. With the spec, that is 218 lines for C, 214 for Rust and 221 for Rattle, comments too. C and Rust also share a script that runs the tools, `every_size.py`. Rattle's 109 lines of proofs also cover the encoder and the round trip. Loop rules are still an unstable feature in Kani, and we had to lower its limit on objects in memory for the check to fit in 16 GB. If the limit were too low, the check would stop with an error.

  Rattle's times are for the whole build, compiling too, on one core, as CBMC and Kani solve on one (`prove_time.py`). After an edit, it proves all of our code again in 4.5 s. A clean build takes 37 s, since it first loads Rattle's saved proofs of its own library. On every core of the same machine, those are 2.1 s and 8.3 s. CBMC and Kani start afresh each time, so an edit makes no difference to them. The times aren't exactly like for like. Rattle's covers the encoder and the round trip too, but the saved proofs of Rattle's library take a few minutes and about 9 GB of memory to make, once. It also starts from proofs that a person wrote, where a model checker searches for itself between the rule and the spec. So this is no measure of which tool is faster in general.
- **Rattle's proof reaches the program that runs.** Our programs are built proved, so each executable is the one that Rattle's verified backend made from the proved code. Rattle's threat model, `docs/THREAT_MODEL.md` in its source, says what that still trusts, such as the `rattle` executable itself. CBMC and Kani check the source, and the C or Rust compiler is trusted.
