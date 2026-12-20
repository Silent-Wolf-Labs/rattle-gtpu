# rattle-gtpu

An experimental, unofficial encoder and decoder for GTP-U, written in [Rattle](https://github.com/anthropics/rattle) with proofs. GTP-U is the tunnel that carries each phone's data between the base station and the core, in both 4G and 5G. This project is not made or endorsed by Anthropic, and it isn't for production use.

```
$ printf hello | gtpuencode 305419896 | xxd
00000000: 30ff 0005 1234 5678 6865 6c6c 6f         0....4Vxhello
$ printf hello | gtpuencode 305419896 up 9 | xxd
00000000: 34ff 000d 1234 5678 0000 0085 0110 0900  4....4Vx........
00000010: 6865 6c6c 6f                             hello
```

The first is the plain header that 4G uses. The second adds the 5G extension that names the direction and the QoS flow. `gtpudecode` reads either:

```
$ printf hello | gtpuencode 305419896 up 9 | gtpudecode
tunnel=305419896 up flow=9
hello
```

## What is proved

`gtpu::encode_4g` and `gtpu::encode_5g` add to the buffer exactly the bytes that [`gtpu/specs/Lib.antt`](gtpu/specs/Lib.antt) says. They refuse data that is too long and flows over 63, and then leave the buffer as it was. For any input they never read or write out of bounds, overflow or panic, and they always finish, unless memory or the stack runs out.

`gtpu::decode` gives exactly what the spec's `decode` says for any input, with the same promises. It always finishes, so an extension with length 0 can't make it loop forever, as happened to Open5GS in [CVE-2023-23846](https://www.blackduck.com/blog/cyrc-advisory-open5gs-gtp-library.html). [`gtpu/proofs/RoundTrip.antt`](gtpu/proofs/RoundTrip.antt) proves that decoding any encoded packet gives back its tunnel, direction, flow and data.

The proofs show that the code matches the spec, not that the spec matches the 3GPP documents. Nobody outside the project has reviewed it yet. `tests/wireshark.py` compares the encoder's packets with how Wireshark reads them. The command-line programs make no promises of their own about their arguments, input and output.

## What it doesn't do

It doesn't send or receive anything, and reads only user data packets. The decoder skips sequence numbers and the extensions that a receiver may ignore, and refuses a packet with another extension that a receiver must know, such as a PDCP number. It also refuses a packet whose length field doesn't match its size.

## Build

You need x86-64 Linux with AVX2, [Bazelisk](https://github.com/bazelbuild/bazelisk) as `bazel`, and [swl-rattle v0.1.1](https://github.com/Silent-Wolf-Labs/swl-rattle/releases/tag/v0.1.1). Say where it is in `user.bazelrc`:

```
common --override_module=rattle=/path/to/swl-rattle-v0.1.1-linux-x86_64-avx2/rattle
```

Then `bazel build //...` proves everything, and puts the programs in `build/bin/encode/gtpuencode` and `build/bin/decode/gtpudecode`. The first build also proves Rattle's own library, which takes a few minutes and about 9 GB of memory. With `--define checked=take` it uses recorded results for that library instead.

`tests/ci.sh results` downloads swl-rattle, builds with the recorded results, and runs the tests, which need `tshark`. CI does this for each change. `tests/ci.sh cold` proves Rattle's own library too.
