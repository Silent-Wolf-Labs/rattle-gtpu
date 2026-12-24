// programs/encode/src/main.rt in C, for the demos: wraps standard input in one GTP-U packet, with
// research/decoders/encoder.c, and writes it to standard output.
#include "../decoders/encoder.c"
#include <stdio.h>

// Reads a decimal number from 0 to max. False if the text is anything else.
static bool number(const char *text, uint64_t max, uint64_t *out)
{
    uint64_t n = 0;
    if (!*text)
        return false;
    for (; *text; text++) {
        if (*text < '0' || *text > '9')
            return false;
        n = n * 10 + (uint64_t)(*text - '0');
        if (n > max)
            return false;
    }
    *out = n;
    return true;
}

int main(int argc, char **argv)
{
    static uint8_t data[1 << 17]; // More than fits in a packet, so data that is too long is still seen to be.
    uint64_t tunnel, flow = 0;
    bool five = argc == 4, up = five && !strcmp(argv[2], "up");
    if ((argc != 2 && !five) || !number(argv[1], UINT32_MAX, &tunnel) ||
        (five && ((!up && strcmp(argv[2], "down")) || !number(argv[3], UINT8_MAX, &flow)))) {
        fprintf(stderr, "usage: gtpuencode-c TUNNEL [up|down FLOW] < DATA > PACKET\n");
        return 2;
    }
    size_t len = fread(data, 1, sizeof data, stdin);
    if (ferror(stdin)) {
        fprintf(stderr, "can't read the input\n");
        return 2;
    }
    buffer packet = {0};
    encode_error error = five ? encode_5g((uint32_t)tunnel, up, (uint8_t)flow, data, len, &packet)
                              : encode_4g((uint32_t)tunnel, data, len, &packet);
    switch (error) {
    case ENCODED:
        break;
    case TOO_LONG:
        fprintf(stderr, "error: too much data for one packet\n");
        return 1;
    case INVALID_FLOW:
        fprintf(stderr, "error: a flow is from 0 to 63\n");
        return 1;
    case OUT_OF_MEMORY:
        fprintf(stderr, "error: out of memory\n");
        return 1;
    }
    bool written = fwrite(packet.bytes, 1, packet.len, stdout) == packet.len && !fflush(stdout);
    free(packet.bytes);
    if (!written) {
        fprintf(stderr, "can't write the packet\n");
        return 2;
    }
    return 0;
}
