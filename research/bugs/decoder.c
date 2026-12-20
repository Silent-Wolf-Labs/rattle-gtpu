#include "decoder.h"
typedef struct { const uint8_t *data; size_t len; } slice;
typedef enum { OK, TRUNCATED, UNSUPPORTED_VERSION, NOT_USER_DATA, WRONG_LENGTH, EMPTY_EXTENSION, UNSUPPORTED_EXTENSION } error;
typedef enum { DOWNLINK, UPLINK } direction;
typedef struct { bool known; direction to; uint8_t id; } flow_id;
typedef struct { error error; uint32_t tunnel; flow_id flow; slice payload; } result;

static slice from(slice s, size_t start) { return (slice){s.data + start, s.len - start}; }
static bool is_empty(slice s) { return s.len == 0; }
static uint16_t be16(uint8_t a, uint8_t b) { return (uint16_t)(a << 8 | b); }
static uint32_t be32(uint8_t a, uint8_t b, uint8_t c, uint8_t d) { return (uint32_t)a << 24 | (uint32_t)b << 16 | (uint32_t)c << 8 | d; }
static result err(error e) { return (result){.error = e}; }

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

#ifndef NAME
#define NAME run_decoder
#endif
void NAME(const uint8_t *data, size_t len, outcome *out) {
    result r = decode((slice){data, len});
    *out = (outcome){r.error, r.tunnel, r.flow.known, r.flow.to, r.flow.id, r.payload.data, r.payload.len};
}
