// Times GTP-U encoders in C: `plain` does what the Rattle encoder does, and `open5gs` is Open5GS's own code.
// usage: bench TRAFFIC plain|open5gs 4g|5g time|dump
#include "ogs-gtp.h"
#include <stdio.h>
#include <time.h>

typedef struct { uint32_t tunnel; uint8_t up, flow; uint16_t len; const uint8_t *data; } item;
typedef struct { uint8_t *bytes; size_t len, capacity; } buffer;

// Open5GS's headers refer to these. Nothing that is timed reaches them.
void ogs_log_printf(ogs_log_level_e l, int id, ogs_err_t e, const char *f, int n, const char *fn, int c, const char *fmt, ...) { (void)l; (void)id; (void)e; (void)f; (void)n; (void)fn; (void)c; fprintf(stderr, "%s\n", fmt); }
void ogs_abort(void) { abort(); }

static inline int reserve(buffer *out, size_t more) {
    if (out->capacity - out->len >= more) return 0;
    size_t capacity = out->capacity * 2 > out->len + more ? out->capacity * 2 : out->len + more;
    uint8_t *bytes = realloc(out->bytes, capacity);
    if (!bytes) return -1;
    out->bytes = bytes; out->capacity = capacity;
    return 0;
}

__attribute__((noinline)) int encode_4g(uint32_t tunnel, const uint8_t *data, size_t len, buffer *out) {
    if (len > 65535) return -1;
    if (reserve(out, 8 + len)) return -2;
    uint8_t *p = out->bytes + out->len;
    uint8_t h[8] = {0x30, 0xff, len >> 8, len, tunnel >> 24, tunnel >> 16, tunnel >> 8, tunnel};
    memcpy(p, h, 8); memcpy(p + 8, data, len);
    out->len += 8 + len;
    return 0;
}

__attribute__((noinline)) int encode_5g(uint32_t tunnel, int up, uint8_t flow, const uint8_t *data, size_t len, buffer *out) {
    if (flow > 63) return -3;
    if (len > 65527) return -1;
    if (reserve(out, 16 + len)) return -2;
    uint8_t *p = out->bytes + out->len;
    size_t n = len + 8;
    uint8_t h[16] = {0x34, 0xff, n >> 8, n, tunnel >> 24, tunnel >> 16, tunnel >> 8, tunnel, 0, 0, 0, 0x85, 1, up ? 0x10 : 0, flow, 0};
    memcpy(p, h, 16); memcpy(p + 16, data, len);
    out->len += 16 + len;
    return 0;
}

// Open5GS builds in place: the data goes in with room before it, then its own code adds the header.
// It sets the tunnel just before it sends, in `ogs_gtp_send_with_teid`.
__attribute__((noinline)) void open5gs(const item *it, int is_5g, ogs_pkbuf_t *pkbuf) {
    pkbuf->data = pkbuf->tail = pkbuf->head + 64; pkbuf->len = 0;
    memcpy(ogs_pkbuf_put(pkbuf, it->len), it->data, it->len);
    ogs_gtp2_header_desc_t desc;
    memset(&desc, 0, sizeof desc);
    desc.type = OGS_GTPU_MSGTYPE_GPDU;
    if (is_5g) { desc.pdu_type = it->up; desc.qos_flow_identifier = it->flow; }
    ogs_gtp2_encapsulate_header(&desc, pkbuf);
    ((ogs_gtp2_header_t *)pkbuf->data)->teid = htobe32(it->tunnel);
}

static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1e9 + t.tv_nsec; }

int main(int argc, char **argv) {
    if (argc != 5) return 2;
    FILE *f = fopen(argv[1], "rb"); if (!f) return 2;
    fseek(f, 0, SEEK_END); size_t size = ftell(f); rewind(f);
    uint8_t *all = malloc(size); if (!all || fread(all, 1, size, f) != size) return 2;
    item *items = NULL; size_t count = 0;
    for (size_t at = 0; at + 8 <= size;) {
        items = realloc(items, (count + 1) * sizeof *items);
        item it = {all[at] | all[at+1] << 8 | all[at+2] << 16 | (uint32_t)all[at+3] << 24, all[at+4], all[at+5], all[at+6] | all[at+7] << 8, all + at + 8};
        items[count++] = it; at += 8 + it.len;
    }
    int real = !strcmp(argv[2], "open5gs"), is_5g = !strcmp(argv[3], "5g");
    buffer out = {malloc(2048), 0, 2048};
    static uint8_t room[70000];
    ogs_pkbuf_t pkbuf; memset(&pkbuf, 0, sizeof pkbuf); pkbuf.head = room; pkbuf.end = room + sizeof room;
    int dump = !strcmp(argv[4], "dump");
    size_t rounds = 1;
    for (int sample = dump ? 0 : -1; sample < (dump ? 1 : 15);) {
        double start = now();
        for (size_t r = 0; r < rounds; r++)
            for (size_t i = 0; i < count; i++) {
                const item *it = &items[i];
                const uint8_t *bytes; size_t len;
                if (real) { open5gs(it, is_5g, &pkbuf); bytes = pkbuf.data; len = pkbuf.len; }
                else {
                    out.len = 0;
                    if (is_5g ? encode_5g(it->tunnel, it->up, it->flow, it->data, it->len, &out) : encode_4g(it->tunnel, it->data, it->len, &out)) return 3;
                    bytes = out.bytes; len = out.len;
                }
                __asm__ volatile("" : : "r"(bytes), "r"(len) : "memory");
                if (dump) fwrite(bytes, 1, len, stdout);
            }
        double took = now() - start;
        if (sample < 0) { if (took < 2e7) { rounds *= 2; continue; } }
        else if (!dump) printf("%.3f\n", took / rounds / count);
        sample++;
    }
    return 0;
}
