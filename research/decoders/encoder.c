// The GTP-U encoder in C, written to do the same steps as gtpu/src/encoder.rt (Rattle) and encoder.rs (Rust).
// The C timing program, research/speed/bench.c, includes this file so that it can be inlined as theirs are.
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

// Why a packet couldn't be encoded. In Rust and Rattle, `Vec` deals with running out of memory.
typedef enum { ENCODED, TOO_LONG, INVALID_FLOW, OUT_OF_MEMORY } encode_error;

// A growable byte buffer, like Rust's Vec<u8>. As with `Vec` in Rust and Rattle, encoding a packet takes one
// `reserve`, then two appends that each check the room.
typedef struct {
    uint8_t *bytes;
    size_t len, capacity;
} buffer;

static __attribute__((noinline, cold)) bool grow(buffer *out, size_t more)
{
    size_t capacity = out->capacity * 2 > out->len + more ? out->capacity * 2 : out->len + more;
    uint8_t *bytes = realloc(out->bytes, capacity);
    if (!bytes)
        return false;
    out->bytes = bytes;
    out->capacity = capacity;
    return true;
}

// Makes room for this many more bytes. False if there is no memory for them.
static inline bool reserve(buffer *out, size_t more)
{
    return out->capacity - out->len >= more || grow(out, more);
}

static inline bool append(buffer *out, const uint8_t *data, size_t len)
{
    if (!reserve(out, len))
        return false;
    memcpy(out->bytes + out->len, data, len);
    out->len += len;
    return true;
}

// Appends a 4G packet to out: the 8-byte header, then the payload.
static encode_error encode_4g(uint32_t tunnel, const uint8_t *payload, size_t len, buffer *out)
{
    if (len > 65535) {
        return TOO_LONG;
    }
    uint16_t n = len;
    uint32_t t = tunnel;
    if (!reserve(out, 8 + len)) {
        return OUT_OF_MEMORY;
    }
    uint8_t header[8] = {0x30, 0xff, n >> 8, n, t >> 24, t >> 16, t >> 8, t};
    return append(out, header, 8) && append(out, payload, len) ? ENCODED : OUT_OF_MEMORY;
}

// Appends a 5G packet to out: a 16-byte header, with the extension that names the direction and flow,
// then the payload.
static encode_error encode_5g(uint32_t tunnel, bool uplink, uint8_t flow, const uint8_t *payload, size_t len,
                              buffer *out)
{
    if (flow > 63) {
        return INVALID_FLOW;
    }
    if (len > 65527) {
        return TOO_LONG;
    }
    uint16_t n = len + 8;
    uint32_t t = tunnel;
    uint8_t kind = uplink ? 0x10 : 0x00;
    if (!reserve(out, 16 + len)) {
        return OUT_OF_MEMORY;
    }
    uint8_t header[16] = {0x34, 0xff, n >> 8, n, t >> 24, t >> 16, t >> 8, t, 0, 0, 0, 0x85, 1, kind, flow, 0};
    return append(out, header, 16) && append(out, payload, len) ? ENCODED : OUT_OF_MEMORY;
}
