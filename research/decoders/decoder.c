// The GTP-U decoder in C, written to follow gtpu/src/decoder.rt line by line, so that a bug made by rule in one is the
// same bug in the other. It reads only user data packets (G-PDU), and gives an error for anything it can't accept.
#include "decoder.h"

// A view of some bytes, as Rust's &[u8] is: never a copy.
typedef struct {
    const uint8_t *data;
    size_t len;
} slice;

// Why a packet was refused. The numbers are those of decoder.h.
typedef enum {
    OK,
    TRUNCATED,
    UNSUPPORTED_VERSION,
    NOT_USER_DATA,
    WRONG_LENGTH,
    EMPTY_EXTENSION,
    UNSUPPORTED_EXTENSION
} error;

typedef enum { DOWNLINK, UPLINK } direction;

// The QoS flow that the 5G extension names, if there was one.
typedef struct {
    bool known;
    direction to;
    uint8_t id;
} flow_id;

// The decoder's answer: an error, or the packet's parts.
typedef struct {
    error error;
    uint32_t tunnel;
    flow_id flow;
    slice payload;
} result;

// The bytes of s from start on. The caller has checked that start <= s.len.
static slice from(slice s, size_t start)
{
    return (slice){s.data + start, s.len - start};
}

static bool is_empty(slice s)
{
    return s.len == 0;
}

// Big-endian, as the network sends numbers.
static uint16_t be16(uint8_t a, uint8_t b)
{
    return (uint16_t)(a << 8 | b);
}

static uint32_t be32(uint8_t a, uint8_t b, uint8_t c, uint8_t d)
{
    return (uint32_t)a << 24 | (uint32_t)b << 16 | (uint32_t)c << 8 | d;
}

// A refusal, with nothing else filled in.
static result err(error e)
{
    return (result){.error = e};
}

// The bugs are made by rule from the exact text between BEGIN and END (research/bugs/mutants.py), so the
// formatter must leave it alone: a change of layout there changes which bugs are made.
// clang-format off
// BEGIN
static result extensions(uint32_t tunnel, uint8_t first, slice input);

static result decode(slice input)
{
    if (input.len < 8) {
        return err(TRUNCATED);
    }
    uint8_t flags = input.data[0];
    if (flags / 16 != 3) {
        return err(UNSUPPORTED_VERSION);
    }
    if (input.data[1] != 255) {
        return err(NOT_USER_DATA);
    }
    if (input.len - 8 != be16(input.data[2], input.data[3])) {
        return err(WRONG_LENGTH);
    }
    uint32_t tunnel = be32(input.data[4], input.data[5], input.data[6], input.data[7]);
    if (flags % 8 == 0) {
        return (result){
            .tunnel = tunnel,
            .payload = from(input, 8),
        };
    }
    if (input.len < 12) {
        return err(TRUNCATED);
    }
    uint8_t first = (flags / 4 % 2 == 1) ? input.data[11] : 0;
    return extensions(tunnel, first, from(input, 12));
}

static result extensions(uint32_t tunnel, uint8_t first, slice input)
{
    uint8_t next = first;
    flow_id flow = {.known = false};
    slice rest = input;
    while (next != 0) {
        if (is_empty(rest)) {
            return err(TRUNCATED);
        }
        size_t size = (size_t)rest.data[0] * 4;
        if (size == 0) {
            return err(EMPTY_EXTENSION);
        }
        if (rest.len < size) {
            return err(TRUNCATED);
        }
        if (next == 0x85) {
            direction to;
            switch (rest.data[1] / 16) {
                case 0: to = DOWNLINK; break;
                case 1: to = UPLINK; break;
                default: return err(UNSUPPORTED_EXTENSION);
            }
            flow = (flow_id){true, to, rest.data[2] % 64};
        } else if (next >= 128) {
            return err(UNSUPPORTED_EXTENSION);
        }
        next = rest.data[size - 1];
        rest = from(rest, size);
    }
    return (result){
        .tunnel = tunnel,
        .flow = flow,
        .payload = rest,
    };
}
// END
// clang-format on

// decoder.h's interface. Built with -DNAME=run_reference, this is the copy the fuzzer compares with.
#ifndef NAME
#define NAME run_decoder
#endif
void NAME(const uint8_t *data, size_t len, outcome *out)
{
    result r = decode((slice){data, len});
    *out = (outcome){r.error, r.tunnel, r.flow.known, r.flow.to, r.flow.id, r.payload.data, r.payload.len};
}
