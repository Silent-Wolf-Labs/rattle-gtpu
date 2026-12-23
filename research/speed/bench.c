// Times the C decoder and encoder. The Rust and Rattle timing programs take the same arguments and do the same work.
//
// usage: bench TRAFFIC same|real|none 4g|5g enc|dec|send time|dump IN_SHIFT OUT_PAD
//   TRAFFIC    a file that research/speed/traffic.py wrote
//   same       times our decoder or encoder, the same code as Rust's and Rattle's
//   real       times Open5GS instead. Only when built with -DOPEN5GS, by build.sh; compare.py builds it without
//   none       times an empty function, to measure the loop around the work
//   4g|5g      packets without, or with, the 5G extension that names a flow
//   enc        encodes each packet; dec decodes each; send encodes each and sends it over loopback
//   time       prints 5 numbers: ns per packet, each the mean of one timed pass
//   dump       prints what was decoded or encoded, once, so that compare.py can check the three agree
//   IN_SHIFT   bytes to move the input by, and OUT_PAD bytes to move the output by, so that each round of the
//              study sees a different alignment in memory
#include <arpa/inet.h>
#include <netinet/in.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>
#ifdef OPEN5GS
#include "ogs-gtp.h"
// Open5GS's own logger drops a trace message by its level. This does too, and at once.
__attribute__((noinline)) void ogs_log_printf(ogs_log_level_e l, int id, ogs_err_t e, const char *f, int n,
                                              const char *fn, int c, const char *fmt, ...)
{
    if (l >= OGS_LOG_DEBUG)
        return;
    (void)id;
    (void)e;
    (void)f;
    (void)n;
    (void)fn;
    (void)c;
    fprintf(stderr, "%s\n", fmt);
}
void ogs_abort(void)
{
    abort();
}
#else
// Only so that this file builds without Open5GS. Nothing uses it then.
typedef struct {
    uint8_t *head, *end, *data, *tail;
    size_t len;
} ogs_pkbuf_t;
#endif

// The decoder and encoder are research/decoders' own, included so that they can be inlined as Rust's and Rattle's are.
#define NAME unused
#include "../decoders/decoder.c"
#undef NAME
#include "../decoders/encoder.c"

// One packet to encode, as research/speed/traffic.py wrote it.
typedef struct {
    uint32_t tunnel;
    uint8_t up, flow;
    slice data;
} item;

// Makes the compiler forget what it knows of p, so it can't leave out work whose result is never used.
#define OPAQUE(p) __asm__ volatile("" : : "r"(p) : "memory")

// The timed functions are noinline, so that each language's loop around them is the same.
__attribute__((noinline)) int enc_same(const item *it, int five, buffer *out)
{
    slice d = it->data;
    return five ? encode_5g(it->tunnel, it->up, it->flow, d.data, d.len, out)
                : encode_4g(it->tunnel, d.data, d.len, out);
}

__attribute__((noinline)) int enc_none(const item *it, int five, buffer *out)
{
    OPAQUE(it);
    OPAQUE(out);
    (void)five;
    return 0;
}
#ifdef OPEN5GS
// Open5GS adds the header in place, in front of the data. It sets the tunnel when it sends.
__attribute__((noinline)) int enc_real(const item *it, int five, ogs_pkbuf_t *p, size_t room)
{
    p->data = p->tail = p->head + room;
    p->len = 0;
    memcpy(ogs_pkbuf_put(p, it->data.len), it->data.data, it->data.len);
    ogs_gtp2_header_desc_t d;
    memset(&d, 0, sizeof d);
    d.type = OGS_GTPU_MSGTYPE_GPDU;
    if (five) {
        d.pdu_type = it->up;
        d.qos_flow_identifier = it->flow;
    }
    ogs_gtp2_encapsulate_header(&d, p);
    ((ogs_gtp2_header_t *)p->data)->teid = htobe32(it->tunnel);
    return 0;
}
#endif
// Each timed decoder gives one number made of all that it read, so that no language's way to return a struct is timed.
// 0 is an error.
static inline uint64_t digest(uint32_t tunnel, int has, int up, int flow, size_t len)
{
    return 1 + (uint64_t)tunnel + ((uint64_t)has << 32) + ((uint64_t)up << 33) + ((uint64_t)flow << 34) +
           ((uint64_t)len << 40);
}

__attribute__((noinline)) uint64_t dec_same(const uint8_t *data, size_t len)
{
    result r = decode((slice){data, len});
    if (r.error)
        return 0;
    return r.flow.known ? digest(r.tunnel, 1, r.flow.to, r.flow.id, r.payload.len)
                        : digest(r.tunnel, 0, 0, 0, r.payload.len);
}

__attribute__((noinline)) uint64_t dec_none(const uint8_t *data, size_t len)
{
    OPAQUE(data);
    return 1 + len;
}
#ifdef OPEN5GS
// Open5GS gives the header's length, and the caller moves past it.
__attribute__((noinline)) uint64_t dec_real(const uint8_t *data, size_t len, ogs_pkbuf_t *p)
{
    ogs_gtp2_header_desc_t d;
    p->data = (uint8_t *)data;
    p->len = len;
    int n = ogs_gtpu_parse_header(&d, p);
    if (n < 0)
        return 0;
    ogs_pkbuf_pull(p, n);
    return d.flags & OGS_GTPU_FLAGS_E ? digest(d.teid, 1, d.pdu_type, d.qos_flow_identifier, p->len)
                                      : digest(d.teid, 0, 0, 0, p->len);
}
#else
// Without Open5GS there is no `real`: asking for it is an error.
static uint64_t dec_real(const uint8_t *data, size_t len, ogs_pkbuf_t *p)
{
    (void)data;
    (void)len;
    (void)p;
    exit(2);
}

static int enc_real(const item *it, int five, ogs_pkbuf_t *p, size_t room)
{
    (void)it;
    (void)five;
    (void)p;
    (void)room;
    exit(2);
}
#endif

// Nanoseconds on a clock that only goes forward.
static double now(void)
{
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1e9 + t.tv_nsec;
}

int main(int argc, char **a)
{
    // Exit codes: 2 bad arguments or input, 3 a packet that the code refused, 4 a failed send.
    if (argc != 8)
        return 2;
    size_t shift = atoi(a[6]), pad = atoi(a[7]);

    // Reads the whole traffic file, IN_SHIFT bytes into a buffer.
    FILE *f = fopen(a[1], "rb");
    if (!f)
        return 2;
    fseek(f, 0, SEEK_END);
    size_t size = ftell(f);
    rewind(f);
    uint8_t *all = malloc(size + shift);
    if (fread(all + shift, 1, size, f) != size)
        return 2;
    int real = !strcmp(a[2], "real"), none = !strcmp(a[2], "none"), five = !strcmp(a[3], "5g"),
        dec = !strcmp(a[4], "dec"), send_it = !strcmp(a[4], "send"), dump = !strcmp(a[5], "dump");

    // Each record: tunnel (4 bytes), direction (1), flow (1), length (2), all little-endian, then the data.
    item *items = NULL;
    size_t count = 0;
    for (size_t at = shift; at + 8 <= size + shift; count++) {
        items = realloc(items, (count + 1) * sizeof *items);
        uint8_t *p = all + at;
        size_t n = p[6] | p[7] << 8;
        items[count] = (item){p[0] | p[1] << 8 | p[2] << 16 | (uint32_t)p[3] << 24, p[4], p[5], {p + 8, n}};
        at += 8 + n;
    }

    // Encodes every packet once, untimed, for the decoder to read.
    buffer wire = {malloc(size + shift + 16 * count), shift, size + shift + 16 * count};
    slice *packets = malloc(count * sizeof *packets);
    for (size_t i = 0; i < count; i++) {
        size_t at = wire.len;
        enc_same(&items[i], five, &wire);
        packets[i] = (slice){wire.bytes + at, wire.len - at};
    }

    // Where encoded packets go: our encoder writes into out, Open5GS into room.
    buffer out = {malloc(131072), pad, 131072};
    static uint8_t room[140000];
    ogs_pkbuf_t pk;
    memset(&pk, 0, sizeof pk);
    pk.head = room;
    pk.end = room + sizeof room;

    // For send: a socket bound on loopback to receive, and one connected to it to send from.
    int sink = -1, sock = -1;
    if (send_it) {
        struct sockaddr_in to = {.sin_family = AF_INET, .sin_addr.s_addr = htonl(INADDR_LOOPBACK)};
        socklen_t n = sizeof to;
        sink = socket(AF_INET, SOCK_DGRAM, 0);
        if (bind(sink, (void *)&to, n) || getsockname(sink, (void *)&to, &n))
            return 2;
        sock = socket(AF_INET, SOCK_DGRAM, 0);
        if (connect(sock, (void *)&to, n))
            return 2;
    }

    // First doubles the number of rounds until one timed pass takes at least 4 ms, then times 5 passes.
    // With dump, it makes one pass and prints instead.
    size_t rounds = 1;
    uint64_t total = 0;
    for (int sample = dump ? 4 : -1; sample < 5;) {
        double start = now();
        for (size_t r = 0; r < rounds; r++)
            for (size_t i = 0; i < count; i++) {
                if (dec) {
                    const uint8_t *data = packets[i].data;
                    size_t n = packets[i].len;
                    uint64_t got = real ? dec_real(data, n, &pk) : none ? dec_none(data, n) : dec_same(data, n);
                    if (!got)
                        return 3;
                    total += got;
                    if (dump)
                        printf("%lu\n", got);
                } else {
                    const uint8_t *bytes;
                    size_t n;
                    if (real) {
                        if (enc_real(&items[i], five, &pk, 64 + pad))
                            return 3;
                        bytes = pk.data;
                        n = pk.len;
                    } else {
                        out.len = pad;
                        if (none ? enc_none(&items[i], five, &out) : enc_same(&items[i], five, &out))
                            return 3;
                        bytes = out.bytes + pad;
                        n = out.len - pad;
                    }
                    OPAQUE(bytes);
                    OPAQUE(n);
                    if (send_it && send(sock, bytes, n, 0) != (ssize_t)n)
                        return 4;
                    if (dump)
                        fwrite(bytes, 1, n, stdout);
                }
            }
        OPAQUE(total);
        double took = now() - start;
        if (sample < 0 && took < 4e6) {
            rounds *= 2;
            continue;
        }
        if (sample >= 0 && !dump)
            printf("%.3f\n", took / rounds / count);
        sample++;
    }
    return 0;
}
