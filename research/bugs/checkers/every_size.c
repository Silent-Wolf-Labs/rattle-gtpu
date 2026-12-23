// For CBMC: every input of every size, with the rule in loop_rule.h for the decoder's loop. It asks what cbmc.c asks.
// every_size.py makes spec_step.c from spec.c: the same text, but where the spec would read on, it calls `again`.
#include "loop_rule.h"
#include <stdlib.h>

#include "spec_step.c"

place spec;
outcome want;

// In place of the spec's next call to itself: keeps where it would read on from.
static int again(size_t most, uint32_t tunnel, unsigned type, flow_t flow, const uint8_t *input, size_t len,
                 outcome *out)
{
    (void)out;
    spec = (place){true, most, tunnel, type, flow.has, flow.up, flow.flow, input, len};
    return OK;
}

// The spec reads one more extension, or finishes.
void spec_step(void)
{
    place p = spec;
    spec.reading = false;
    up_to(p.most, p.tunnel, p.type, (flow_t){p.has, p.up, p.flow}, p.input, p.len, &want);
}

size_t nondet_size(void);

int main(void)
{
    size_t len = nondet_size();
    uint8_t *input = malloc(len);
    __CPROVER_assume(input != NULL);
    outcome got;
    spec.reading = false;
    spec_decode(input, len, &want);
    run_decoder(input, len, &got);
    if (spec.reading)
        spec_step();
    __CPROVER_assert(!spec.reading, "the spec has finished too");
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
    return 0;
}
