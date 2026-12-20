#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#define MAX_ERROR 6
// What each language's decoder gives, for the shared harness.
typedef struct { int32_t error; uint32_t tunnel; int32_t has_flow, up, flow; const uint8_t *payload; size_t len; } outcome;
void run_decoder(const uint8_t *data, size_t len, outcome *out);
void run_reference(const uint8_t *data, size_t len, outcome *out);
