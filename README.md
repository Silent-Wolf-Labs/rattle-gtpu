# rattle-gtpu

An experimental, unofficial encoder for GTP-U, written in [Rattle](https://github.com/anthropics/rattle) with proofs. GTP-U is the tunnel that carries each phone's data between the base station and the core, in both 4G and 5G. This project is not made or endorsed by Anthropic, and it isn't for production use.

```
$ printf hello | gtpuencode 305419896 | xxd
00000000: 30ff 0005 1234 5678 6865 6c6c 6f         0....4Vxhello
$ printf hello | gtpuencode 305419896 up 9 | xxd
00000000: 34ff 000d 1234 5678 0000 0085 0110 0900  4....4Vx........
00000010: 6865 6c6c 6f                             hello
```

The first is the plain header that 4G uses. The second adds the 5G extension that names the direction and the QoS flow.

## What is proved

`gtpu::encode_4g` and `gtpu::encode_5g` add to the buffer exactly the bytes that [`gtpu/specs/Lib.antt`](gtpu/specs/Lib.antt) says. They refuse data that is too long and flows over 63, and then leave the buffer as it was. For any input they never read or write out of bounds, overflow or panic, and they always finish, unless memory or the stack runs out.

The proofs show that the code matches the spec, not that the spec matches the 3GPP documents. Nobody outside the project has reviewed it yet. `tests/wireshark.py` compares the program's packets with how Wireshark reads them. The command-line program makes no promise of its own about its arguments, input and output.

## What it doesn't do

It doesn't decode, send anything, or support sequence numbers, other extensions or other message types.

## Build

You need x86-64 Linux with AVX2, [Bazelisk](https://github.com/bazelbuild/bazelisk) as `bazel`, and [swl-rattle v0.1.1](https://github.com/Silent-Wolf-Labs/swl-rattle/releases/tag/v0.1.1). Say where it is in `user.bazelrc`:

```
common --override_module=rattle=/path/to/swl-rattle-v0.1.1-linux-x86_64-avx2/rattle
```

Then `bazel build //...` proves everything, and puts the program in `build/bin/cli/gtpuencode`. The first build also proves Rattle's own library, which takes a few minutes and about 9 GB of memory. With `--define checked=take` it uses recorded results for that library instead.

`python3 tests/wireshark.py build/bin/cli/gtpuencode` needs `tshark`.
