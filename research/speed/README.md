# Experiment 2: is Rattle slower?

We timed the same encoder and decoder in C, Rust and Rattle on the same made-up traffic. The results are in [the overview](../README.md#the-full-experiment) and the [speed diagram](../../demo/diagrams/compare-4-speed.png).

Everything that is only for this experiment is in this folder. It also uses the code under test, which is [`../decoders`](../decoders) for C and Rust and [`../../gtpu`](../../gtpu) for Rattle, and `../rattle.Containerfile`, which both experiments share.

| Path | What it does |
|---|---|
| `bench.c`, `rust/`, `rattle/` | The timing programs, one for each language. They take the same arguments, which `bench.c` explains, and do the same work. |
| `traffic.py` | Writes made-up traffic. No real subscriber is in it. |
| `build.sh`, `rattle.sh` | Build the timing programs in containers, from `Containerfile` and `../rattle.Containerfile`, into `bin/` |
| `run.py` | Times them, and writes `results/speed.json` |
| `fetch-third-party.sh` | Downloads Open5GS and oxirush-gtp-u, which only the full study times, into `third_party/` |
| `shim/` | Open5GS's build settings, so that its code builds without the rest of it |
| `results/` | The recorded results |

`demo/3-compare.sh 7` builds and times the three programs now, without containers or the outside libraries.

## How to read the numbers

All three are built for x86-64 with AVX2:

- **C:** clang 18 with `-O3` and link-time optimization (LTO), linked by lld. Its link flags alone moved its time by up to 1 ns.
- **Rust:** rustc with opt-level 3 and fat LTO.
- **Rattle:** its own O3 backend, not LLVM.

The diagram splits "encode, then transmit" in two. We timed encoding alone, and encoding and transmitting together, on the same voice-sized 5G packets. The transmit time is the second less the first; it was not timed by itself.

## Run it again

You need x86-64 Linux with AVX2, Podman, Rust, and `tests/ci.sh results` once first. Run everything from the repository root. The last step writes over the recorded results; `git restore research/speed/results` brings them back.

Build the two container images:

```sh
podman build -t gtpu-clang -f research/speed/Containerfile research/speed   # clang and lld
podman build -t gtpu-rattle -f research/rattle.Containerfile research       # gcc and Bazel
```

The timings, each cell 25 times. `run.py` uses processor core 8; change `CORE` in it if you have fewer:

```sh
research/speed/fetch-third-party.sh
research/speed/build.sh
research/speed/rattle.sh "$PWD/build-tools/speed-home" "$PWD/build-tools/swl-rattle-v0.1.2-linux-x86_64-avx2"
python3 research/speed/traffic.py research/speed/bin
(cd research/speed && python3 run.py 25)
```

The full timings use code from Open5GS (AGPL-3.0) and oxirush-gtp-u, which isn't in this repository. `fetch-third-party.sh` downloads them at the commits we used. `compare.py` doesn't need them.

## Existing libraries, for scale

The full timings also ran two GTP-U libraries that other people wrote, on the same traffic and machine:

| | Open5GS (C) | oxirush-gtp-u (Rust) |
|---|---|---|
| Time to decode a 4G / 5G packet | 2.0 / 5.9 ns | 5.8 / 22.4 ns |
| Time to encode a 4G / 5G packet | 8.4 / 9.9 ns | 12.2 / 33.2 ns |

These aren't a comparison of languages, and they aren't in the diagrams. Each library has its own design and does different work: oxirush, for example, builds a general packet value that a program can ask questions of, where our decoder gives only the tunnel, direction, flow and data. We didn't check that they accept and refuse the same packets as ours, as we did for our three. They show only that our decoders take no longer than GTP-U code already in use.
