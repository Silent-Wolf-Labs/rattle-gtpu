// Gives the packet on standard input to the decoder, and prints what it makes of it.
#include "decoder.h"
#include <stdio.h>

// decoder.h's error numbers, in words.
static const char *const errors[] = {
    "", "truncated", "unsupported version", "not user data", "wrong length", "empty extension", "unsupported extension",
};

int main(void)
{
    static uint8_t buffer[2048]; // As a server has, so there is more memory after the packet.
    size_t n = fread(buffer, 1, 1024, stdin);
    outcome o;
    run_decoder(buffer, n, &o);
    if (o.error) {
        printf("error: %s\n", errors[o.error]);
        return 1;
    }
    printf("tunnel=%u", o.tunnel);
    if (o.has_flow)
        printf(" %s flow=%d", o.up ? "up" : "down", o.flow);
    printf(" length=%zu\n", o.len);
    return 0;
}
