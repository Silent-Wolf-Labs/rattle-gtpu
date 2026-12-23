# The 95 bugs

Each bug is one small change to the decoder, made by rule in `mutants.py`: a number one up or one down, an operator swapped for another, or a check deleted. The same rule makes the same bug in C, Rust and Rattle. This page lists every one, with the code that it changes and what caught it. `write_bugs_page.py` writes it from the code and the recorded results, and `tests/research.py` checks that it is up to date.

## How to read it

The bugs are grouped by the line of the decoder that they change. The Rust decoder in this experiment is made from the Rattle one, by taking out its contracts, so the two have the same code.

- **C** and **Rust** say what caught the bug first: the *compiler*, with warnings as errors; our 18 *test* packets; or 20 seconds of *fuzzing*. Where it says **missed**, the bug got past all three.
- **CBMC** and **Kani** are the model checkers for C and Rust. Given the spec and a rule for the decoder's loop, they checked packets of every size. *Spec* means that they found the bug that way. *Safety* means that they found it even with no spec, as a crash, a bad read or an endless loop, in a check of every packet of up to 24 bytes.
- **Rattle** says which function's proof failed, so that the program didn't build. *Type check* means that the compiler refused it before any proof.

## Totals

| | C | Rust | Rattle |
|---|---|---|---|
| Caught by the compiler | 5 | 3 | 95 |
| Then by the tests | 78 | 80 | |
| Then by fuzzing | 2 | 2 | |
| **Missed by all three** | **10** | **10** | **0** |
| Caught by a model checker and the spec, for packets of every size | 95 | 94, and the compiler caught the other | |

Of Rattle's 95, 94 failed a proof, and 1 failed the type check. The decoder without a bug passed every check in all three languages.

## The 10 that C and Rust missed

Each of these passes the compiler, all 18 test packets and 20 seconds of fuzzing, and still gives wrong answers. Here is a packet that shows each one. `examples.py` built the C and Rust decoders with and without the bug, and gave them the packet: C and Rust gave the same wrong answer with the bug, and without it all three languages gave the right one. Rattle has no wrong answer to show, as its version with the bug doesn't build.

| # | Bug | The line | A packet that shows it | Right answer | With the bug |
|---|---|---|---|---|---|
| 5 | 16 to 15 | `if flags / 16 != 3 {` | Not version 1 of GTP, but GTP': `2eff0009 12345678 00000000 68656c6c6f` | error: unsupported version | tunnel=305419896 length=5 |
| 31 | 12 to 13 | `if input.len() < 12 {` | A sequence number, and no data: exactly 12 bytes: `32ff0004 12345678 00000000` | tunnel=305419896 length=0 | error: truncated |
| 74 | `<` to `<=` | `if input.len() < 12 {` | The same packet of exactly 12 bytes: `32ff0004 12345678 00000000` | tunnel=305419896 length=0 | error: truncated |
| 34 | 4 to 3 | `let first = if flags / 4 % 2 == 1 { input[11] } else { 0 };` | A sequence number and an extension: `36ff000d 12345678 00000085 01100900 68656c6c6f` | tunnel=305419896 up flow=9 length=5 | tunnel=305419896 length=9 |
| 35 | 2 to 3 | `let first = if flags / 4 % 2 == 1 { input[11] } else { 0 };` | The spare flag is on: `3cff000d 12345678 00000085 01100900 68656c6c6f` | tunnel=305419896 up flow=9 length=5 | tunnel=305419896 length=9 |
| 54 | 16 to 15 | `let direction = match rest[1] / 16 {` | Downlink, with the spare bits on: `34ff000d 12345678 00000085 010f0900 68656c6c6f` | tunnel=305419896 down flow=9 length=5 | tunnel=305419896 up flow=9 length=5 |
| 60 | 64 to 65 | `flow = Some((direction, rest[2] % 64));` | Flow 9, with the flag next to it on: `34ff000d 12345678 00000085 01004900 68656c6c6f` | tunnel=305419896 down flow=9 length=5 | tunnel=305419896 down flow=8 length=5 |
| 62 | 128 to 129 | `} else if next >= 128 {` | An extension of type 128: must be known: `34ff000d 12345678 00000080 01000000 68656c6c6f` | error: unsupported extension | tunnel=305419896 length=5 |
| 63 | 128 to 127 | `} else if next >= 128 {` | An extension of type 127: may be skipped: `34ff000d 12345678 0000007f 01000000 68656c6c6f` | tunnel=305419896 length=5 | error: unsupported extension |
| 85 | `>=` to `>` | `} else if next >= 128 {` | An extension of type 128: must be known: `34ff000d 12345678 00000080 01000000 68656c6c6f` | error: unsupported extension | tunnel=305419896 length=5 |

## In `decode`

### `if input.len() < 8 {`

| | Line | Without a bug |
|---|---|---|
| C | `decoder.c:75` | `if (input.len < 8) {` |
| Rust, Rattle | `decoder.rt:44` | `if input.len() < 8 {` |

| # | Bug | C becomes | Rust and Rattle become | C | CBMC | Rust | Kani | Rattle |
|---|---|---|---|---|---|---|---|---|
| 1 | 8 to 9 | `if (input.len < 9) {` | `if input.len() < 9 {` | tests | spec | tests | spec | proof of `decode` |
| 2 | 8 to 7 | `if (input.len < 7) {` | `if input.len() < 7 {` | tests | spec | tests | safety | proof of `decode` |
| 66 | `<` to `<=` | `if (input.len <= 8) {` | `if input.len() <= 8 {` | tests | spec | tests | spec | proof of `decode` |
| 87 | check deleted | *(the whole `if` is gone)* | *(the whole `if` is gone)* | tests | spec | tests | safety | proof of `decode` |

### `let flags = input[0];`

| | Line | Without a bug |
|---|---|---|
| C | `decoder.c:78` | `uint8_t flags = input.data[0];` |
| Rust, Rattle | `decoder.rt:47` | `let flags = input[0];` |

| # | Bug | C becomes | Rust and Rattle become | C | CBMC | Rust | Kani | Rattle |
|---|---|---|---|---|---|---|---|---|
| 3 | 0 to 1 | `uint8_t flags = input.data[1];` | `let flags = input[1];` | tests | spec | tests | spec | proof of `decode` |

### `if flags / 16 != 3 {`

| | Line | Without a bug |
|---|---|---|
| C | `decoder.c:79` | `if (flags / 16 != 3) {` |
| Rust, Rattle | `decoder.rt:48` | `if flags / 16 != 3 {` |

| # | Bug | C becomes | Rust and Rattle become | C | CBMC | Rust | Kani | Rattle |
|---|---|---|---|---|---|---|---|---|
| 4 | 16 to 17 | `if (flags / 17 != 3) {` | `if flags / 17 != 3 {` | tests | spec | tests | spec | proof of `decode` |
| 5 | 16 to 15 | `if (flags / 15 != 3) {` | `if flags / 15 != 3 {` | **missed** | spec | **missed** | spec | proof of `decode` |
| 6 | 3 to 4 | `if (flags / 16 != 4) {` | `if flags / 16 != 4 {` | tests | spec | tests | spec | proof of `decode` |
| 7 | 3 to 2 | `if (flags / 16 != 2) {` | `if flags / 16 != 2 {` | tests | spec | tests | spec | proof of `decode` |
| 67 | `/` to `%` | `if (flags % 16 != 3) {` | `if flags % 16 != 3 {` | tests | spec | tests | spec | proof of `decode` |
| 68 | `!=` to `==` | `if (flags / 16 == 3) {` | `if flags / 16 == 3 {` | tests | spec | tests | spec | proof of `decode` |
| 88 | check deleted | *(the whole `if` is gone)* | *(the whole `if` is gone)* | tests | spec | tests | spec | proof of `decode` |

### `if input[1] != 255 {`

| | Line | Without a bug |
|---|---|---|
| C | `decoder.c:82` | `if (input.data[1] != 255) {` |
| Rust, Rattle | `decoder.rt:51` | `if input[1] != 255 {` |

| # | Bug | C becomes | Rust and Rattle become | C | CBMC | Rust | Kani | Rattle |
|---|---|---|---|---|---|---|---|---|
| 8 | 1 to 2 | `if (input.data[2] != 255) {` | `if input[2] != 255 {` | tests | spec | tests | spec | proof of `decode` |
| 9 | 1 to 0 | `if (input.data[0] != 255) {` | `if input[0] != 255 {` | tests | spec | tests | spec | proof of `decode` |
| 10 | 255 to 256 | `if (input.data[1] != 256) {` | `if input[1] != 256 {` | compiler | spec | compiler | doesn't build | type check |
| 11 | 255 to 254 | `if (input.data[1] != 254) {` | `if input[1] != 254 {` | tests | spec | tests | spec | proof of `decode` |
| 69 | `!=` to `==` | `if (input.data[1] == 255) {` | `if input[1] == 255 {` | tests | spec | tests | spec | proof of `decode` |
| 89 | check deleted | *(the whole `if` is gone)* | *(the whole `if` is gone)* | tests | spec | tests | spec | proof of `decode` |

### `if input.len() - 8 != u16::from_be_bytes([input[2], input[3]]) as usize {`

| | Line | Without a bug |
|---|---|---|
| C | `decoder.c:85` | `if (input.len - 8 != be16(input.data[2], input.data[3])) {` |
| Rust, Rattle | `decoder.rt:54` | `if input.len() - 8 != u16::from_be_bytes([input[2], input[3]]) as usize {` |

| # | Bug | C becomes | Rust and Rattle become | C | CBMC | Rust | Kani | Rattle |
|---|---|---|---|---|---|---|---|---|
| 12 | 8 to 9 | `if (input.len - 9 != be16(input.data[2], input.data[3])) {` | `if input.len() - 9 != u16::from_be_bytes([input[2], input[3]]) as usize {` | tests | spec | tests | safety | proof of `decode` |
| 13 | 8 to 7 | `if (input.len - 7 != be16(input.data[2], input.data[3])) {` | `if input.len() - 7 != u16::from_be_bytes([input[2], input[3]]) as usize {` | tests | spec | tests | spec | proof of `decode` |
| 14 | 2 to 3 | `if (input.len - 8 != be16(input.data[3], input.data[3])) {` | `if input.len() - 8 != u16::from_be_bytes([input[3], input[3]]) as usize {` | tests | spec | tests | spec | proof of `decode` |
| 15 | 2 to 1 | `if (input.len - 8 != be16(input.data[1], input.data[3])) {` | `if input.len() - 8 != u16::from_be_bytes([input[1], input[3]]) as usize {` | tests | spec | tests | spec | proof of `decode` |
| 16 | 3 to 4 | `if (input.len - 8 != be16(input.data[2], input.data[4])) {` | `if input.len() - 8 != u16::from_be_bytes([input[2], input[4]]) as usize {` | tests | spec | tests | spec | proof of `decode` |
| 17 | 3 to 2 | `if (input.len - 8 != be16(input.data[2], input.data[2])) {` | `if input.len() - 8 != u16::from_be_bytes([input[2], input[2]]) as usize {` | tests | spec | tests | spec | proof of `decode` |
| 70 | `-` to `+` | `if (input.len + 8 != be16(input.data[2], input.data[3])) {` | `if input.len() + 8 != u16::from_be_bytes([input[2], input[3]]) as usize {` | tests | spec | tests | spec | proof of `decode` |
| 71 | `!=` to `==` | `if (input.len - 8 == be16(input.data[2], input.data[3])) {` | `if input.len() - 8 == u16::from_be_bytes([input[2], input[3]]) as usize {` | tests | spec | tests | spec | proof of `decode` |
| 90 | check deleted | *(the whole `if` is gone)* | *(the whole `if` is gone)* | compiler | spec | tests | spec | proof of `decode` |

### `let tunnel = u32::from_be_bytes([input[4], input[5], input[6], input[7]]);`

| | Line | Without a bug |
|---|---|---|
| C | `decoder.c:88` | `uint32_t tunnel = be32(input.data[4], input.data[5], input.data[6], input.data[7]);` |
| Rust, Rattle | `decoder.rt:57` | `let tunnel = u32::from_be_bytes([input[4], input[5], input[6], input[7]]);` |

| # | Bug | C becomes | Rust and Rattle become | C | CBMC | Rust | Kani | Rattle |
|---|---|---|---|---|---|---|---|---|
| 18 | 4 to 5 | `uint32_t tunnel = be32(input.data[5], input.data[5], input.data[6], input.data[7]);` | `let tunnel = u32::from_be_bytes([input[5], input[5], input[6], input[7]]);` | tests | spec | tests | spec | proof of `decode` |
| 19 | 4 to 3 | `uint32_t tunnel = be32(input.data[3], input.data[5], input.data[6], input.data[7]);` | `let tunnel = u32::from_be_bytes([input[3], input[5], input[6], input[7]]);` | tests | spec | tests | spec | proof of `decode` |
| 20 | 5 to 6 | `uint32_t tunnel = be32(input.data[4], input.data[6], input.data[6], input.data[7]);` | `let tunnel = u32::from_be_bytes([input[4], input[6], input[6], input[7]]);` | tests | spec | tests | spec | proof of `decode` |
| 21 | 5 to 4 | `uint32_t tunnel = be32(input.data[4], input.data[4], input.data[6], input.data[7]);` | `let tunnel = u32::from_be_bytes([input[4], input[4], input[6], input[7]]);` | tests | spec | tests | spec | proof of `decode` |
| 22 | 6 to 7 | `uint32_t tunnel = be32(input.data[4], input.data[5], input.data[7], input.data[7]);` | `let tunnel = u32::from_be_bytes([input[4], input[5], input[7], input[7]]);` | tests | spec | tests | spec | proof of `decode` |
| 23 | 6 to 5 | `uint32_t tunnel = be32(input.data[4], input.data[5], input.data[5], input.data[7]);` | `let tunnel = u32::from_be_bytes([input[4], input[5], input[5], input[7]]);` | tests | spec | tests | spec | proof of `decode` |
| 24 | 7 to 8 | `uint32_t tunnel = be32(input.data[4], input.data[5], input.data[6], input.data[8]);` | `let tunnel = u32::from_be_bytes([input[4], input[5], input[6], input[8]]);` | tests | spec | tests | safety | proof of `decode` |
| 25 | 7 to 6 | `uint32_t tunnel = be32(input.data[4], input.data[5], input.data[6], input.data[6]);` | `let tunnel = u32::from_be_bytes([input[4], input[5], input[6], input[6]]);` | tests | spec | tests | spec | proof of `decode` |

### `if flags % 8 == 0 {`

| | Line | Without a bug |
|---|---|---|
| C | `decoder.c:89` | `if (flags % 8 == 0) {` |
| Rust, Rattle | `decoder.rt:58` | `if flags % 8 == 0 {` |

| # | Bug | C becomes | Rust and Rattle become | C | CBMC | Rust | Kani | Rattle |
|---|---|---|---|---|---|---|---|---|
| 26 | 8 to 9 | `if (flags % 9 == 0) {` | `if flags % 9 == 0 {` | tests | spec | tests | spec | proof of `decode` |
| 27 | 8 to 7 | `if (flags % 7 == 0) {` | `if flags % 7 == 0 {` | tests | spec | tests | spec | proof of `decode` |
| 28 | 0 to 1 | `if (flags % 8 == 1) {` | `if flags % 8 == 1 {` | tests | spec | tests | spec | proof of `decode` |
| 72 | `%` to `/` | `if (flags / 8 == 0) {` | `if flags / 8 == 0 {` | tests | spec | tests | spec | proof of `decode` |
| 73 | `==` to `!=` | `if (flags % 8 != 0) {` | `if flags % 8 != 0 {` | tests | spec | tests | spec | proof of `decode` |

### `payload: &input[8..],`

| | Line | Without a bug |
|---|---|---|
| C | `decoder.c:92` | `.payload = from(input, 8),` |
| Rust, Rattle | `decoder.rt:62` | `payload: &input[8..],` |

| # | Bug | C becomes | Rust and Rattle become | C | CBMC | Rust | Kani | Rattle |
|---|---|---|---|---|---|---|---|---|
| 29 | 8 to 9 | `.payload = from(input, 9),` | `payload: &input[9..],` | tests | spec | tests | safety | proof of `decode` |
| 30 | 8 to 7 | `.payload = from(input, 7),` | `payload: &input[7..],` | tests | spec | tests | spec | proof of `decode` |

### `if input.len() < 12 {`

| | Line | Without a bug |
|---|---|---|
| C | `decoder.c:95` | `if (input.len < 12) {` |
| Rust, Rattle | `decoder.rt:65` | `if input.len() < 12 {` |

| # | Bug | C becomes | Rust and Rattle become | C | CBMC | Rust | Kani | Rattle |
|---|---|---|---|---|---|---|---|---|
| 31 | 12 to 13 | `if (input.len < 13) {` | `if input.len() < 13 {` | **missed** | spec | **missed** | spec | proof of `decode` |
| 32 | 12 to 11 | `if (input.len < 11) {` | `if input.len() < 11 {` | fuzzing | safety | fuzzing | safety | proof of `decode` |
| 74 | `<` to `<=` | `if (input.len <= 12) {` | `if input.len() <= 12 {` | **missed** | spec | **missed** | spec | proof of `decode` |
| 91 | check deleted | *(the whole `if` is gone)* | *(the whole `if` is gone)* | tests | safety | tests | safety | proof of `decode` |

### `let first = if flags / 4 % 2 == 1 { input[11] } else { 0 };`

| | Line | Without a bug |
|---|---|---|
| C | `decoder.c:98` | `uint8_t first = (flags / 4 % 2 == 1) ? input.data[11] : 0;` |
| Rust, Rattle | `decoder.rt:68` | `let first = if flags / 4 % 2 == 1 { input[11] } else { 0 };` |

| # | Bug | C becomes | Rust and Rattle become | C | CBMC | Rust | Kani | Rattle |
|---|---|---|---|---|---|---|---|---|
| 33 | 4 to 5 | `uint8_t first = (flags / 5 % 2 == 1) ? input.data[11] : 0;` | `let first = if flags / 5 % 2 == 1 { input[11] } else { 0 };` | tests | spec | tests | spec | proof of `decode` |
| 34 | 4 to 3 | `uint8_t first = (flags / 3 % 2 == 1) ? input.data[11] : 0;` | `let first = if flags / 3 % 2 == 1 { input[11] } else { 0 };` | **missed** | spec | **missed** | spec | proof of `decode` |
| 35 | 2 to 3 | `uint8_t first = (flags / 4 % 3 == 1) ? input.data[11] : 0;` | `let first = if flags / 4 % 3 == 1 { input[11] } else { 0 };` | **missed** | spec | **missed** | spec | proof of `decode` |
| 36 | 2 to 1 | `uint8_t first = (flags / 4 % 1 == 1) ? input.data[11] : 0;` | `let first = if flags / 4 % 1 == 1 { input[11] } else { 0 };` | tests | spec | tests | spec | proof of `decode` |
| 37 | 1 to 2 | `uint8_t first = (flags / 4 % 2 == 2) ? input.data[11] : 0;` | `let first = if flags / 4 % 2 == 2 { input[11] } else { 0 };` | tests | spec | tests | spec | proof of `decode` |
| 38 | 1 to 0 | `uint8_t first = (flags / 4 % 2 == 0) ? input.data[11] : 0;` | `let first = if flags / 4 % 2 == 0 { input[11] } else { 0 };` | tests | spec | tests | spec | proof of `decode` |
| 39 | 11 to 12 | `uint8_t first = (flags / 4 % 2 == 1) ? input.data[12] : 0;` | `let first = if flags / 4 % 2 == 1 { input[12] } else { 0 };` | tests | spec | tests | safety | proof of `decode` |
| 40 | 11 to 10 | `uint8_t first = (flags / 4 % 2 == 1) ? input.data[10] : 0;` | `let first = if flags / 4 % 2 == 1 { input[10] } else { 0 };` | tests | spec | tests | spec | proof of `decode` |
| 41 | 0 to 1 | `uint8_t first = (flags / 4 % 2 == 1) ? input.data[11] : 1;` | `let first = if flags / 4 % 2 == 1 { input[11] } else { 1 };` | tests | spec | tests | spec | proof of `decode` |
| 75 | `/` to `%` | `uint8_t first = (flags % 4 % 2 == 1) ? input.data[11] : 0;` | `let first = if flags % 4 % 2 == 1 { input[11] } else { 0 };` | tests | spec | tests | spec | proof of `decode` |
| 76 | `%` to `/` | `uint8_t first = (flags / 4 / 2 == 1) ? input.data[11] : 0;` | `let first = if flags / 4 / 2 == 1 { input[11] } else { 0 };` | tests | spec | tests | spec | proof of `decode` |
| 77 | `==` to `!=` | `uint8_t first = (flags / 4 % 2 != 1) ? input.data[11] : 0;` | `let first = if flags / 4 % 2 != 1 { input[11] } else { 0 };` | tests | spec | tests | spec | proof of `decode` |

### `extensions(tunnel, first, &input[12..])`

| | Line | Without a bug |
|---|---|---|
| C | `decoder.c:99` | `return extensions(tunnel, first, from(input, 12));` |
| Rust, Rattle | `decoder.rt:69` | `extensions(tunnel, first, &input[12..])` |

| # | Bug | C becomes | Rust and Rattle become | C | CBMC | Rust | Kani | Rattle |
|---|---|---|---|---|---|---|---|---|
| 42 | 12 to 13 | `return extensions(tunnel, first, from(input, 13));` | `extensions(tunnel, first, &input[13..])` | tests | safety | tests | safety | proof of `decode` |
| 43 | 12 to 11 | `return extensions(tunnel, first, from(input, 11));` | `extensions(tunnel, first, &input[11..])` | tests | spec | tests | spec | proof of `decode` |

## In `extensions`

### `'chain: while next != 0 {`

| | Line | Without a bug |
|---|---|---|
| C | `decoder.c:107` | `while (next != 0) {` |
| Rust, Rattle | `decoder.rt:81` | `'chain: while next != 0 {` |

| # | Bug | C becomes | Rust and Rattle become | C | CBMC | Rust | Kani | Rattle |
|---|---|---|---|---|---|---|---|---|
| 44 | 0 to 1 | `while (next != 1) {` | `'chain: while next != 1 {` | tests | spec | tests | spec | proof of `extensions` |
| 78 | `!=` to `==` | `while (next == 0) {` | `'chain: while next == 0 {` | tests | spec | tests | spec | proof of `extensions` |

### `if rest.is_empty() {`

| | Line | Without a bug |
|---|---|---|
| C | `decoder.c:108` | `if (is_empty(rest)) {` |
| Rust, Rattle | `decoder.rt:82` | `if rest.is_empty() {` |

| # | Bug | C becomes | Rust and Rattle become | C | CBMC | Rust | Kani | Rattle |
|---|---|---|---|---|---|---|---|---|
| 92 | check deleted | *(the whole `if` is gone)* | *(the whole `if` is gone)* | compiler | safety | tests | safety | proof of `extensions` |

### `let size = rest[0] as usize * 4;`

| | Line | Without a bug |
|---|---|---|
| C | `decoder.c:111` | `size_t size = (size_t)rest.data[0] * 4;` |
| Rust, Rattle | `decoder.rt:85` | `let size = rest[0] as usize * 4;` |

| # | Bug | C becomes | Rust and Rattle become | C | CBMC | Rust | Kani | Rattle |
|---|---|---|---|---|---|---|---|---|
| 45 | 0 to 1 | `size_t size = (size_t)rest.data[1] * 4;` | `let size = rest[1] as usize * 4;` | tests | spec | tests | safety | proof of `extensions` |
| 46 | 4 to 5 | `size_t size = (size_t)rest.data[0] * 5;` | `let size = rest[0] as usize * 5;` | tests | spec | tests | spec | proof of `extensions` |
| 47 | 4 to 3 | `size_t size = (size_t)rest.data[0] * 3;` | `let size = rest[0] as usize * 3;` | tests | spec | tests | spec | proof of `extensions` |
| 79 | `*` to `+` | `size_t size = (size_t)rest.data[0] + 4;` | `let size = rest[0] as usize + 4;` | tests | spec | tests | spec | proof of `extensions` |

### `if size == 0 {`

| | Line | Without a bug |
|---|---|---|
| C | `decoder.c:112` | `if (size == 0) {` |
| Rust, Rattle | `decoder.rt:86` | `if size == 0 {` |

| # | Bug | C becomes | Rust and Rattle become | C | CBMC | Rust | Kani | Rattle |
|---|---|---|---|---|---|---|---|---|
| 48 | 0 to 1 | `if (size == 1) {` | `if size == 1 {` | tests | safety | tests | safety | proof of `extensions` |
| 80 | `==` to `!=` | `if (size != 0) {` | `if size != 0 {` | tests | safety | tests | safety | proof of `extensions` |
| 93 | check deleted | *(the whole `if` is gone)* | *(the whole `if` is gone)* | tests | safety | tests | safety | proof of `extensions` |

### `if rest.len() < size {`

| | Line | Without a bug |
|---|---|---|
| C | `decoder.c:115` | `if (rest.len < size) {` |
| Rust, Rattle | `decoder.rt:89` | `if rest.len() < size {` |

| # | Bug | C becomes | Rust and Rattle become | C | CBMC | Rust | Kani | Rattle |
|---|---|---|---|---|---|---|---|---|
| 81 | `<` to `<=` | `if (rest.len <= size) {` | `if rest.len() <= size {` | tests | spec | tests | spec | proof of `extensions` |
| 94 | check deleted | *(the whole `if` is gone)* | *(the whole `if` is gone)* | tests | safety | tests | safety | proof of `extensions` |

### `if next == 0x85 {`

| | Line | Without a bug |
|---|---|---|
| C | `decoder.c:118` | `if (next == 0x85) {` |
| Rust, Rattle | `decoder.rt:92` | `if next == 0x85 {` |

| # | Bug | C becomes | Rust and Rattle become | C | CBMC | Rust | Kani | Rattle |
|---|---|---|---|---|---|---|---|---|
| 49 | 133 to 134 | `if (next == 134) {` | `if next == 134 {` | tests | spec | tests | spec | proof of `extensions` |
| 50 | 133 to 132 | `if (next == 132) {` | `if next == 132 {` | tests | spec | tests | spec | proof of `extensions` |
| 82 | `==` to `!=` | `if (next != 0x85) {` | `if next != 0x85 {` | tests | spec | tests | spec | proof of `extensions` |

### `let direction = match rest[1] / 16 {`

| | Line | Without a bug |
|---|---|---|
| C | `decoder.c:120` | `switch (rest.data[1] / 16) {` |
| Rust, Rattle | `decoder.rt:93` | `let direction = match rest[1] / 16 {` |

| # | Bug | C becomes | Rust and Rattle become | C | CBMC | Rust | Kani | Rattle |
|---|---|---|---|---|---|---|---|---|
| 51 | 1 to 2 | `switch (rest.data[2] / 16) {` | `let direction = match rest[2] / 16 {` | tests | spec | tests | spec | proof of `extensions` |
| 52 | 1 to 0 | `switch (rest.data[0] / 16) {` | `let direction = match rest[0] / 16 {` | tests | spec | tests | spec | proof of `extensions` |
| 53 | 16 to 17 | `switch (rest.data[1] / 17) {` | `let direction = match rest[1] / 17 {` | tests | spec | tests | spec | proof of `extensions` |
| 54 | 16 to 15 | `switch (rest.data[1] / 15) {` | `let direction = match rest[1] / 15 {` | **missed** | spec | **missed** | spec | proof of `extensions` |
| 83 | `/` to `%` | `switch (rest.data[1] % 16) {` | `let direction = match rest[1] % 16 {` | tests | spec | tests | spec | proof of `extensions` |

### `0 => Direction::Downlink,`

| | Line | Without a bug |
|---|---|---|
| C | `decoder.c:121` | `case 0: to = DOWNLINK; break;` |
| Rust, Rattle | `decoder.rt:94` | `0 => Direction::Downlink,` |

| # | Bug | C becomes | Rust and Rattle become | C | CBMC | Rust | Kani | Rattle |
|---|---|---|---|---|---|---|---|---|
| 55 | 0 to 1 | `case 1: to = DOWNLINK; break;` | `1 => Direction::Downlink,` | compiler | spec | compiler | spec | proof of `extensions` |

### `1 => Direction::Uplink,`

| | Line | Without a bug |
|---|---|---|
| C | `decoder.c:122` | `case 1: to = UPLINK; break;` |
| Rust, Rattle | `decoder.rt:95` | `1 => Direction::Uplink,` |

| # | Bug | C becomes | Rust and Rattle become | C | CBMC | Rust | Kani | Rattle |
|---|---|---|---|---|---|---|---|---|
| 56 | 1 to 2 | `case 2: to = UPLINK; break;` | `2 => Direction::Uplink,` | tests | spec | tests | spec | proof of `extensions` |
| 57 | 1 to 0 | `case 0: to = UPLINK; break;` | `0 => Direction::Uplink,` | compiler | spec | compiler | spec | proof of `extensions` |

### `flow = Some((direction, rest[2] % 64));`

| | Line | Without a bug |
|---|---|---|
| C | `decoder.c:125` | `flow = (flow_id){true, to, rest.data[2] % 64};` |
| Rust, Rattle | `decoder.rt:98` | `flow = Some((direction, rest[2] % 64));` |

| # | Bug | C becomes | Rust and Rattle become | C | CBMC | Rust | Kani | Rattle |
|---|---|---|---|---|---|---|---|---|
| 58 | 2 to 3 | `flow = (flow_id){true, to, rest.data[3] % 64};` | `flow = Some((direction, rest[3] % 64));` | tests | spec | tests | spec | proof of `extensions` |
| 59 | 2 to 1 | `flow = (flow_id){true, to, rest.data[1] % 64};` | `flow = Some((direction, rest[1] % 64));` | tests | spec | tests | spec | proof of `extensions` |
| 60 | 64 to 65 | `flow = (flow_id){true, to, rest.data[2] % 65};` | `flow = Some((direction, rest[2] % 65));` | **missed** | spec | **missed** | spec | proof of `extensions` |
| 61 | 64 to 63 | `flow = (flow_id){true, to, rest.data[2] % 63};` | `flow = Some((direction, rest[2] % 63));` | fuzzing | spec | fuzzing | spec | proof of `extensions` |
| 84 | `%` to `/` | `flow = (flow_id){true, to, rest.data[2] / 64};` | `flow = Some((direction, rest[2] / 64));` | tests | spec | tests | spec | proof of `extensions` |

### `} else if next >= 128 {`

| | Line | Without a bug |
|---|---|---|
| C | `decoder.c:126` | `} else if (next >= 128) {` |
| Rust, Rattle | `decoder.rt:99` | `} else if next >= 128 {` |

| # | Bug | C becomes | Rust and Rattle become | C | CBMC | Rust | Kani | Rattle |
|---|---|---|---|---|---|---|---|---|
| 62 | 128 to 129 | `} else if (next >= 129) {` | `} else if next >= 129 {` | **missed** | spec | **missed** | spec | proof of `extensions` |
| 63 | 128 to 127 | `} else if (next >= 127) {` | `} else if next >= 127 {` | **missed** | spec | **missed** | spec | proof of `extensions` |
| 85 | `>=` to `>` | `} else if (next > 128) {` | `} else if next > 128 {` | **missed** | spec | **missed** | spec | proof of `extensions` |
| 95 | check deleted | *(the whole `if` is gone)* | *(the whole `if` is gone)* | tests | spec | tests | spec | proof of `extensions` |

### `next = rest[size - 1];`

| | Line | Without a bug |
|---|---|---|
| C | `decoder.c:129` | `next = rest.data[size - 1];` |
| Rust, Rattle | `decoder.rt:102` | `next = rest[size - 1];` |

| # | Bug | C becomes | Rust and Rattle become | C | CBMC | Rust | Kani | Rattle |
|---|---|---|---|---|---|---|---|---|
| 64 | 1 to 2 | `next = rest.data[size - 2];` | `next = rest[size - 2];` | tests | spec | tests | spec | proof of `extensions` |
| 65 | 1 to 0 | `next = rest.data[size - 0];` | `next = rest[size - 0];` | tests | safety | tests | safety | proof of `extensions` |
| 86 | `-` to `+` | `next = rest.data[size + 1];` | `next = rest[size + 1];` | tests | safety | tests | safety | proof of `extensions` |
