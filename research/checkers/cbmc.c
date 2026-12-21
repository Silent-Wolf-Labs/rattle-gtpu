// For CBMC: every input of up to MAX bytes. With -DSAFETY it asks only that the decoder never reads out of bounds,
// overflows or runs forever, which CBMC's own checks look for. Without it, it also asks that the decoder gives what
// spec.c says: the same error, or the same tunnel, direction, flow and data.
#include "decoder.h"
#ifndef MAX
#define MAX 24
#endif
void spec_decode(const uint8_t *input, size_t len, outcome *out);

// CBMC treats a function with no body that starts with nondet_ as any value at all.
uint8_t nondet_byte(void);
size_t nondet_size(void);

int main(void)
{
    uint8_t input[MAX];
    for (size_t i = 0; i < MAX; i++)
        input[i] = nondet_byte();
    size_t len = nondet_size();
    __CPROVER_assume(len <= MAX);
    outcome got;
    run_decoder(input, len, &got);
#ifndef SAFETY
    outcome want;
    spec_decode(input, len, &want);
    __CPROVER_assert(got.error == want.error, "the same error, or none");
    if (want.error == 0) {
        __CPROVER_assert(got.tunnel == want.tunnel, "the same tunnel");
        __CPROVER_assert(got.has_flow == want.has_flow, "a flow if and only if the spec has one");
        if (want.has_flow) {
            __CPROVER_assert(got.up == want.up, "the same direction");
            __CPROVER_assert(got.flow == want.flow, "the same flow");
        }
        __CPROVER_assert(got.payload == want.payload && got.len == want.len, "the same data");
    }
#endif
    return 0;
}
