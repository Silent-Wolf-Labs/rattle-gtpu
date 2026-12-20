// One harness for both languages. MODE: 1 crashes and hangs only, 2 also the round trip, 3 also the right decoder's answers.
#include "decoder.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static volatile uint8_t sink;
static void fail(const char *why) { fprintf(stderr, "FOUND %s\n", why); abort(); }
static void look(const outcome *o) { if (!o->error) for (size_t i = 0; i < o->len; i++) sink ^= o->payload[i]; }
static bool same(const outcome *a, const outcome *b) {
    if (a->error || b->error) return a->error == b->error;
    return a->tunnel == b->tunnel && a->has_flow == b->has_flow && (!a->has_flow || (a->up == b->up && a->flow == b->flow))
        && a->len == b->len && (!a->len || !memcmp(a->payload, b->payload, a->len));
}
static size_t encode(uint32_t t, int five, int up, int flow, const uint8_t *d, size_t n, uint8_t *p) {
    size_t k = five ? 16 : 8, after = n + k - 8;
    uint8_t h[16] = {five ? 0x34 : 0x30, 0xff, after >> 8, after, t >> 24, t >> 16, t >> 8, t, 0, 0, 0, 0x85, 1, up ? 0x10 : 0, flow, 0};
    memcpy(p, h, k); if (n) memcpy(p + k, d, n); return k + n;
}
#ifdef VECTORS
// Reads lines of: name, packet in hex, then "error N" or "ok TUNNEL HAS UP FLOW PAYLOAD-LENGTH". The payload is the packet's end.
int main(int argc, char **argv) {
    FILE *f = fopen(argv[argc - 1], "r"); char name[64], hex[512], kind[8]; int bad = 0;
    while (fscanf(f, "%63s %511s %7s", name, hex, kind) == 3) {
        size_t n = strcmp(hex, "-") ? strlen(hex) / 2 : 0; uint8_t *p = malloc(n ? n : 1);
        for (size_t i = 0; i < n; i++) { unsigned x; sscanf(hex + 2 * i, "%2x", &x); p[i] = x; }
        outcome want = {0}, got; unsigned t;
        if (!strcmp(kind, "error")) { if (fscanf(f, "%d", &want.error) != 1) return 3; }
        else { if (fscanf(f, "%x %d %d %d %zu", &t, &want.has_flow, &want.up, &want.flow, &want.len) != 5) return 3; want.tunnel = t; want.payload = p + n - want.len; }
        run_decoder(p, n, &got); look(&got);
        if (!same(&want, &got)) { printf("FAILED %s\n", name); bad = 1; }
        free(p);
    }
    return bad;
}
#else
int LLVMFuzzerTestOneInput(const uint8_t *data, size_t len) {
    outcome got, want; run_decoder(data, len, &got); look(&got);
#if MODE == 2
    if (len >= 6) {
        uint32_t t; memcpy(&t, data, 4); int five = data[4] & 1, up = data[4] >> 1 & 1, flow = data[5] & 63; size_t n = len - 6;
        uint8_t *p = malloc(n + 16); size_t k = encode(t, five, up, flow, data + 6, n, p); uint8_t *q = malloc(k); memcpy(q, p, k);
        run_decoder(q, k, &got); look(&got);
        want = (outcome){0, t, five, up, flow, data + 6, n};
        if (!same(&want, &got)) fail("round trip");
        free(p); free(q);
    }
#elif MODE == 3
    run_reference(data, len, &want); if (!same(&want, &got)) fail("difference");
#endif
    (void)want; return 0;
}
#endif
