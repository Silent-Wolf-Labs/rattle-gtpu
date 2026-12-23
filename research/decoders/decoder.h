// The one interface between the test programs and a decoder, in C or in Rust. Each decoder is linked in as
// run_decoder; the C decoder is also built as run_reference, a copy known to be right, for the fuzzer to compare with.
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

// The highest error number: 1 truncated, 2 unsupported version, 3 not user data, 4 wrong length,
// 5 empty extension, 6 unsupported extension.
#define MAX_ERROR 6

// What a decoder makes of one packet. The Rust decoder fills in the same struct, with the same layout.
typedef struct {
    int32_t error;          // 0 if the packet was accepted, otherwise the error's number
    uint32_t tunnel;        // the tunnel id (TEID)
    int32_t has_flow;       // 1 if the packet had the 5G extension that names a flow
    int32_t up;             // with a flow: 1 for uplink, 0 for downlink
    int32_t flow;           // with a flow: the QoS flow id, 0 to 63
    const uint8_t *payload; // the user data: points into the packet, never a copy
    size_t len;             // the user data's length
} outcome;

void run_decoder(const uint8_t *data, size_t len, outcome *out);
void run_reference(const uint8_t *data, size_t len, outcome *out);
