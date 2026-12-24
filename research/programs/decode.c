// programs/decode/src/main.rt in C, for the demos: reads one GTP-U packet from standard input, with
// research/decoders/decoder.c. Writes its data to standard output, and the rest to standard error.
#include "../decoders/decoder.h"
#include <stdio.h>

// decoder.h's error numbers, in words.
static const char *const errors[] = {
    "", "truncated", "unsupported version", "not user data", "wrong length", "empty extension", "unsupported extension",
};

int main(void)
{
    static uint8_t input[1 << 17]; // More than the longest packet, so one that is too long is still seen to be.
    size_t len = fread(input, 1, sizeof input, stdin);
    if (ferror(stdin)) {
        fprintf(stderr, "can't read the input\n");
        return 2;
    }
    outcome packet;
    run_decoder(input, len, &packet);
    if (packet.error) {
        fprintf(stderr, "error: %s\n", errors[packet.error]);
        return 1;
    }
    fprintf(stderr, "tunnel=%u", packet.tunnel);
    if (packet.has_flow)
        fprintf(stderr, " %s flow=%d", packet.up ? "up" : "down", packet.flow);
    fprintf(stderr, "\n");
    if (fwrite(packet.payload, 1, packet.len, stdout) != packet.len || fflush(stdout)) {
        fprintf(stderr, "can't write the data\n");
        return 2;
    }
    return 0;
}
