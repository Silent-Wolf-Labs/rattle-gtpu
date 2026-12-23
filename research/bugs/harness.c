// Tests one decoder, in C or in Rust: both are linked in through decoder.h. test_and_fuzz.py and
// compare.py build it two ways.
//
//   -DVECTORS   A program that checks the decoder on each test packet in vectors.txt, and exits 1 if any is wrong.
//   -DMODE=N    A libFuzzer target, which stops with "FOUND ..." when it finds something:
//                 1: crashes and hangs only (the sanitizers and libFuzzer see those)
//                 2: also the round trip: the packet we encode must decode back to what went in
//                 3: also gives each input to a decoder that is known to be right, run_reference, and compares
//
// Each packet is decoded straight from a buffer of exactly its size, so a read past its end is a sanitizer error.
#include "decoder.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

// Reads every byte of a payload that the decoder gave, so that a payload pointing outside the packet is caught.
static volatile uint8_t sink;
static void read_payload(const outcome *o)
{
    if (o->error)
        return;
    for (size_t i = 0; i < o->len; i++)
        sink ^= o->payload[i];
}

#if MODE != 1 // Mode 1 compares nothing.
// Whether two outcomes say the same: the same error, or the same tunnel, direction, flow and payload.
// Direction and flow count only when there is a flow.
static bool same(const outcome *a, const outcome *b)
{
    if (a->error || b->error)
        return a->error == b->error;
    if (a->tunnel != b->tunnel || a->has_flow != b->has_flow)
        return false;
    if (a->has_flow && (a->up != b->up || a->flow != b->flow))
        return false;
    if (a->len != b->len)
        return false;
    return a->len == 0 || memcmp(a->payload, b->payload, a->len) == 0;
}
#endif

#ifdef VECTORS

// Each line of the file: a name, the packet in hex ("-" if empty), then what the decoder must give:
//   error N                                 where N is an error number from decoder.h
//   ok TUNNEL HAS_FLOW UP FLOW PAYLOAD_LEN  with the tunnel in hex; the payload is the last PAYLOAD_LEN bytes
int main(int argc, char **argv)
{
    FILE *file = fopen(argv[argc - 1], "r");
    char name[64], hex[512], kind[8];
    int failed = 0;
    while (fscanf(file, "%63s %511s %7s", name, hex, kind) == 3) {
        size_t len = strcmp(hex, "-") == 0 ? 0 : strlen(hex) / 2;
        uint8_t *packet = malloc(len ? len : 1);
        for (size_t i = 0; i < len; i++) {
            unsigned byte;
            sscanf(hex + 2 * i, "%2x", &byte);
            packet[i] = (uint8_t)byte;
        }

        outcome want = {0}, got;
        if (strcmp(kind, "error") == 0) {
            if (fscanf(file, "%d", &want.error) != 1)
                return 3;
        } else {
            unsigned tunnel;
            if (fscanf(file, "%x %d %d %d %zu", &tunnel, &want.has_flow, &want.up, &want.flow, &want.len) != 5)
                return 3;
            want.tunnel = tunnel;
            want.payload = packet + len - want.len;
        }

        run_decoder(packet, len, &got);
        read_payload(&got);
        if (!same(&want, &got)) {
            printf("FAILED %s\n", name);
            failed = 1;
        }
        free(packet);
    }
    return failed;
}

#else

#if MODE == 2 || MODE == 3
static void found(const char *what)
{
    fprintf(stderr, "FOUND %s\n", what);
    abort();
}
#endif

#if MODE == 2
// Writes a user data packet with the given tunnel and payload into out, which must have room for 16 + len bytes.
// With five, it adds the 5G extension that names the direction and flow. Gives the packet's size.
static size_t encode(uint32_t tunnel, int five, int up, int flow, const uint8_t *payload, size_t len, uint8_t *out)
{
    size_t header = five ? 16 : 8;
    size_t after_eight = header - 8 + len; // The length field counts every byte after the first 8.
    uint8_t bytes[16] = {
        five ? 0x34 : 0x30, // version 1, GTP; with five, an extension follows
        0xff,               // type: user data (G-PDU)
        (uint8_t)(after_eight >> 8),
        (uint8_t)after_eight,
        (uint8_t)(tunnel >> 24),
        (uint8_t)(tunnel >> 16),
        (uint8_t)(tunnel >> 8),
        (uint8_t)tunnel,
        0,
        0,             // the 5G part from here: sequence number, unused
        0,             // N-PDU number, unused
        0x85,          // next extension: PDU Session Container
        1,             // its length, in 4 bytes
        up ? 0x10 : 0, // PDU type: uplink, or downlink
        (uint8_t)flow, // QoS flow
        0,             // no more extensions
    };
    memcpy(out, bytes, header);
    if (len)
        memcpy(out + header, payload, len);
    return header + len;
}

// Turns a fuzzer input into a packet to encode: 4 bytes of tunnel, then a byte whose bit 0 picks 5G and bit 1 the
// direction, then a byte whose low 6 bits are the flow, then the payload. Then decodes it, and checks it came back.
static void round_trip(const uint8_t *data, size_t size)
{
    if (size < 6)
        return;
    uint32_t tunnel;
    memcpy(&tunnel, data, 4);
    int five = data[4] & 1, up = data[4] >> 1 & 1, flow = data[5] & 63;
    const uint8_t *payload = data + 6;
    size_t len = size - 6;

    uint8_t *room = malloc(len + 16);
    size_t packet_len = encode(tunnel, five, up, flow, payload, len, room);
    uint8_t *packet = malloc(packet_len); // Exactly the packet's size, for the sanitizer.
    memcpy(packet, room, packet_len);

    outcome got;
    run_decoder(packet, packet_len, &got);
    read_payload(&got);
    outcome want = {
        .error = 0, .tunnel = tunnel, .has_flow = five, .up = up, .flow = flow, .payload = payload, .len = len};
    if (!same(&want, &got))
        found("round trip");
    free(room);
    free(packet);
}
#endif

int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size)
{
    outcome got;
    run_decoder(data, size, &got);
    read_payload(&got);
#if MODE == 2
    round_trip(data, size);
#elif MODE == 3
    outcome want;
    run_reference(data, size, &want);
    if (!same(&want, &got))
        found("difference");
#endif
    return 0;
}

#endif
