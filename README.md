# rattle-gtpu-comparison

A research demo that compares [Rattle](https://github.com/anthropics/rattle), Anthropic's language with built-in proofs, with C and Rust. The example is a small encoder and decoder for GTP-U, the tunnel that carries each phone's data between the base station and the core, in both 4G and 5G.

We wrote the encoder and decoder from scratch in Rattle, with proofs, and then matching versions in C and Rust. We asked two things:

- **[Would tests have been enough?](#would-tests-have-been-enough)** Not quite. We put the same 95 small bugs in the decoder in each language. Tests and fuzzing caught 85 of them in C and in Rust. Rattle refused all 95. C and Rust can catch all 95 too, with a model checker and a spec, if someone adds them and runs them.
- **[Is it slower?](#is-it-slower)** A little, on small packets: under 3 ns more for each. Once a voice-sized packet is also transmitted, all three take the same time within 1%.

This project is experimental and unofficial. It is not made or endorsed by Anthropic, and it isn't for production use.

## Would tests have been enough?

We put the same 95 small bugs, one at a time, in this decoder and in versions of it in C and Rust. Each is a mechanical change, such as another number or comparison.

| | Bugs caught, of 95 |
|---|---|
| Rattle, as it builds: 94 by a proof, 1 by the type check | 95 |
| C: compiler, tests and fuzzing together | 85 |
| Rust: compiler, tests and fuzzing together | 85 |
| C with the CBMC model checker and the spec, for packets of every size | 95 |
| Rust with the Kani model checker and the spec, for packets of every size | 95 |

C and Rust missed the same 10. Each bug was fuzzed for 20 seconds. Fuzzing against a decoder that is known to be right found every bug that compiled, but needs such a decoder. Proofs have a cost too: Rattle also refused 2 of 10 rewrites that didn't change what the code does.

A model checker with the spec, written again in C or Rust, caught the other 10 too. So it is the spec that finds these bugs. What Rattle adds is that its proofs are part of the language, so a program whose proof fails doesn't build. All three can cover packets of every size, if a person writes a rule for the decoder's loop: without one, the model checkers gave up on packets of up to 96 bytes. See the diagrams [95 bugs](demo/diagrams/compare-2-95-bugs.png) and [Packet sizes](demo/diagrams/compare-3-packet-sizes.png).

This was our own experiment on one small decoder. Its code and results are in [research](research/README.md).

## Is it slower?

A little, on small packets. On mixed traffic, decoding a 4G packet takes 2.3 ns in Rattle, 1.6 ns in C and 1.4 ns in Rust; decoding 5G takes 3.6 ns in Rattle and C, and 3.4 ns in Rust. Rattle is also the slowest to encode it: a 4G packet takes 9.3 ns in Rattle, 7.9 ns in C and 7.3 ns in Rust, and a 5G packet 9.6, 8.4 and 7.7 ns.

We timed seven kinds of traffic, from 40-byte acknowledgements to 8,900-byte jumbo packets. Encoding or decoding in Rattle takes at most 1.57 times as long as in C and 1.71 times as long as in Rust, which is always under 3 ns more. The gap closes as packets grow: at 1,400 bytes the three encode in about the same time, and Rattle encodes jumbo packets about 17% faster. Once a voice-sized packet is also transmitted over loopback, through Linux's network code and back to the same machine, all three take about 2,130 ns, the same within 1%: Linux takes almost all of that. See the diagrams [Decoding](demo/diagrams/compare-4-decoding.png), [Encoding](demo/diagrams/compare-5-encoding.png) and [Transmitting](demo/diagrams/compare-6-transmitting.png), and [the times](research/speed/README.md#every-kind-of-traffic).

## Where things are

| Path | What is there |
|---|---|
| [`gtpu/`](gtpu) | The encoder and decoder in Rattle: the code in `src/`, what it must do in `specs/`, and the proofs in `proofs/` |
| [`programs/`](programs) | The two command-line programs built from it, `gtpuencode` and `gtpudecode` |
| [`research/`](research/README.md) | The comparison: the C and Rust versions, both experiments, their results and their limits |
| [`research/bugs/BUGS.md`](research/bugs/BUGS.md) | Every bug, with its code in each language and what caught it |
| [`demo/`](demo) | The [demos](#demos), and the diagrams in `demo/diagrams/` |
| [`tests/`](tests) | The tests. [CONTRIBUTING.md](CONTRIBUTING.md) says how to build and test everything. |

## Demos

Run `tests/ci.sh results` once first. It builds everything, with its own download of swl-rattle, and needs what [CONTRIBUTING.md](CONTRIBUTING.md#build) lists.

| Run | What it shows | Diagram |
|---|---|---|
| `demo/1-round-trip.sh` | What the programs do, in C, Rust and Rattle: data goes into a 4G packet and a 5G packet, and comes back out of each unchanged. It checks that all three make the same packets. Needs `gcc` and `rustc`. | [Our experiment](demo/diagrams/background-1-what-it-does.png) |
| `demo/2-wireshark.sh` | Wireshark, which shares no code with ours, reads what we put in the packets that C, Rust and Rattle each made: the tunnel and data from a 4G packet, and also the direction and flow from a 5G packet. Needs `tshark`, `gcc` and `rustc`. | [Wireshark check](demo/diagrams/background-2-wireshark.png) |
| `demo/3-compare.sh` | The same decoder in C, Rust and Rattle, given the same bugs, side by side. `demo/3-compare.sh 3` runs one test. Needs `gcc` and `rustc`. | [Same bugs](demo/diagrams/compare-1-same-bugs.png) |
| | The results of the full 95-bug experiment, recorded earlier: without a model checker, and with one | [95 bugs](demo/diagrams/compare-2-95-bugs.png) |
| `demo/3-compare.sh 6` | C and Rust with a model checker, which catches the bugs too, and how Rattle's proofs differ: they are part of the build. The diagram shows what checking packets of every size takes in each. Needs [Kani](https://github.com/model-checking/kani). | [Packet sizes](demo/diagrams/compare-3-packet-sizes.png) |
| `demo/3-compare.sh 7` | How fast each one decodes, and encodes and transmits over loopback, timed now. The diagrams show the recorded study. | [Decoding](demo/diagrams/compare-4-decoding.png), [Encoding](demo/diagrams/compare-5-encoding.png), [Transmitting](demo/diagrams/compare-6-transmitting.png) |

To read the three decoders next to each other, open [`gtpu/src/decoder.rt`](gtpu/src/decoder.rt) (Rattle), [`research/decoders/decoder.c`](research/decoders/decoder.c) and [`research/decoders/decoder.rs`](research/decoders/decoder.rs). The encoders are [`gtpu/src/encoder.rt`](gtpu/src/encoder.rt), [`research/decoders/encoder.c`](research/decoders/encoder.c) and [`research/decoders/encoder.rs`](research/decoders/encoder.rs). Apart from its contracts, the `ensures` lines, the Rattle reads much like the Rust.

See [research](research/README.md) for how the comparison was made, and its limits.

`demo/diagrams/draw.py` redraws the diagrams from the recorded results. It needs matplotlib.

## What the programs do

`gtpuencode` puts data in a GTP-U packet:

```
$ printf hello | gtpuencode 305419896 | xxd
00000000: 30ff 0005 1234 5678 6865 6c6c 6f         0....4Vxhello
$ printf hello | gtpuencode 305419896 up 9 | xxd
00000000: 34ff 000d 1234 5678 0000 0085 0110 0900  4....4Vx........
00000010: 6865 6c6c 6f                             hello
```

The first is the plain header that 4G uses. The second adds the 5G extension that names the direction and the QoS flow:

```
34 ff 000d 12345678   flags, type (user data), length, tunnel
0000 00 85            sequence number and N-PDU number (unused), type of the next extension
01 10 09 00           length (in 4 bytes), direction (up), QoS flow (9), no more extensions
68 65 6c 6c 6f        the data: hello
```

`gtpudecode` reads either:

```
$ printf hello | gtpuencode 305419896 up 9 | gtpudecode
tunnel=305419896 up flow=9
hello
```

## Try it

You need x86-64 Linux with AVX2, and nothing else:

```sh
curl -fLO https://github.com/Silent-Wolf-Labs/rattle-gtpu-comparison/releases/download/v0.1.1/rattle-gtpu-v0.1.1-linux-x86_64-avx2.tar.gz
curl -fLO https://github.com/Silent-Wolf-Labs/rattle-gtpu-comparison/releases/download/v0.1.1/SHA256SUMS
sha256sum --check SHA256SUMS
tar -xzf rattle-gtpu-v0.1.1-linux-x86_64-avx2.tar.gz
cd rattle-gtpu-v0.1.1-linux-x86_64-avx2
printf hello | ./gtpuencode 305419896 up 9 | ./gtpudecode
```

## What is proved

`gtpu::encode_4g` and `gtpu::encode_5g` add to the buffer exactly the bytes that [`gtpu/specs/Lib.antt`](gtpu/specs/Lib.antt) says. They refuse data that is too long and flows over 63, and then leave the buffer as it was. For any input they never read or write out of bounds, overflow or panic, and they always finish, unless memory or the stack runs out.

`gtpu::decode` gives exactly what the spec's `decode` says for any input, with the same promises. It always finishes, so an extension with length 0 can't make it loop forever, as happened to Open5GS in [CVE-2023-23846](https://www.blackduck.com/blog/cyrc-advisory-open5gs-gtp-library.html). [`gtpu/proofs/RoundTrip.antt`](gtpu/proofs/RoundTrip.antt) proves that decoding any encoded packet gives back its tunnel, direction, flow and data.

The proofs show that the code matches the spec, not that the spec matches the 3GPP documents. Nobody outside the project has reviewed it yet. `tests/wireshark.py` compares the encoder's packets with how Wireshark reads them. The command-line programs make no promises of their own about their arguments, input and output.

## What it doesn't do

It doesn't send or receive anything, and reads only user data packets. The decoder skips sequence numbers and the extensions that a receiver may ignore, and refuses a packet with another extension that a receiver must know, such as a PDCP number. It also refuses a packet whose length field doesn't match its size.

## License

Copyright 2026 Silent Wolf Labs. Licensed under the [Apache License 2.0](LICENSE).

The C and Rust logos in `demo/diagrams/logos/` are not covered by that licence. The C logo is public domain, and the Rust logo is the Rust project's, under CC BY 4.0 and the Rust trademark policy. Sources and credits are in [demo/diagrams/logos/README.md](demo/diagrams/logos/README.md).
