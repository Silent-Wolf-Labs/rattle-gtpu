// gtpu/specs/Lib.antt's `decode`, in C, for CBMC: what a decoder must give for each input. It follows the spec rule by
// rule, not the decoder, and is as slow and plain as the spec. Each function has the name of the rule it is.
#include "decoder.h"

// decoder.h's error numbers.
enum { OK, TRUNCATED, UNSUPPORTED_VERSION, NOT_USER_DATA, WRONG_LENGTH, EMPTY_EXTENSION, UNSUPPORTED_EXTENSION };

// What is known of the flow so far: none, or a direction and a flow.
typedef struct {
    int has, up, flow;
} flow_t;

// `byte`: the byte at this place, or 0 past the end.
static unsigned byte(const uint8_t *input, size_t len, size_t at)
{
    return at < len ? input[at] : 0;
}

// `half`: the 16-bit big-endian number at this place.
static unsigned half(const uint8_t *input, size_t len, size_t at)
{
    return 256 * byte(input, len, at) + byte(input, len, at + 1);
}

// `size`: an extension's size in bytes; its first byte counts 4-byte units.
static size_t size(const uint8_t *input, size_t len)
{
    return (size_t)byte(input, len, 0) * 4;
}

// The packet is accepted: fills in its parts.
static int unwrapped(uint32_t tunnel, flow_t flow, const uint8_t *rest, size_t len, outcome *out)
{
    *out = (outcome){OK, tunnel, flow.has, flow.up, flow.flow, rest, len};
    return OK;
}

// The packet is refused with this error.
static int failed(int error, outcome *out)
{
    *out = (outcome){.error = error};
    return error;
}

// `container`: the direction and flow in a PDU Session Container.
static int container(const uint8_t *input, size_t len, flow_t *flow)
{
    if (byte(input, len, 1) / 16 == 0) {
        *flow = (flow_t){1, 0, byte(input, len, 2) % 64};
        return OK;
    }
    if (byte(input, len, 1) / 16 == 1) {
        *flow = (flow_t){1, 1, byte(input, len, 2) % 64};
        return OK;
    }
    return UNSUPPORTED_EXTENSION;
}

// `learned`: what is known of the flow after an extension of this type.
static int learned(unsigned type, flow_t *flow, const uint8_t *input, size_t len)
{
    if (type == 133)
        return container(input, len, flow);
    if (type < 128)
        return OK;
    return UNSUPPORTED_EXTENSION;
}

// `extension`: the same for one extension, if it fits.
static int extension(unsigned type, flow_t *flow, const uint8_t *input, size_t len)
{
    if (len == 0)
        return TRUNCATED;
    if (size(input, len) == 0)
        return EMPTY_EXTENSION;
    if (len < size(input, len))
        return TRUNCATED;
    return learned(type, flow, input, len);
}

// `up_to`: reads up to `most` extensions.
static int up_to(size_t most, uint32_t tunnel, unsigned type, flow_t flow, const uint8_t *input, size_t len,
                 outcome *out)
{
    if (type == 0)
        return unwrapped(tunnel, flow, input, len, out);
    if (most == 0)
        return failed(TRUNCATED, out);
    int error = extension(type, &flow, input, len);
    if (error != OK)
        return failed(error, out);
    size_t s = size(input, len);
    return up_to(most - 1, tunnel, byte(input, len, s - 1), flow, input + s, len - s, out);
}

// `body`: with any of the lowest 3 flags, 4 more bytes come before the extensions.
static int body(uint32_t tunnel, unsigned flags, const uint8_t *input, size_t len, outcome *out)
{
    if (flags % 8 == 0)
        return unwrapped(tunnel, (flow_t){0, 0, 0}, input + 8, len - 8, out);
    if (len < 12)
        return failed(TRUNCATED, out);
    unsigned type = flags / 4 % 2 == 1 ? byte(input, len, 11) : 0;
    return up_to(len - 12, tunnel, type, (flow_t){0, 0, 0}, input + 12, len - 12, out);
}

// `decode`: the fixed 8-byte header, then the rest. CBMC compares the decoder's answer with this one.
void spec_decode(const uint8_t *input, size_t len, outcome *out)
{
    if (len < 8) {
        failed(TRUNCATED, out);
        return;
    }
    if (byte(input, len, 0) / 16 != 3) {
        failed(UNSUPPORTED_VERSION, out);
        return;
    }
    if (byte(input, len, 1) != 255) {
        failed(NOT_USER_DATA, out);
        return;
    }
    if (len - 8 != half(input, len, 2)) {
        failed(WRONG_LENGTH, out);
        return;
    }
    uint32_t tunnel = (uint32_t)half(input, len, 4) << 16 | half(input, len, 6);
    body(tunnel, byte(input, len, 0), input, len, out);
}
