// The rule for the C decoder's loop, for CBMC: every_size.py puts LOOP_RULE and LOOP_STEP on the loop. The spec reads
// the packet in step with the decoder, one extension each turn, and the rule says that at the start of each turn both
// are at the same place and know the same. It is gtpu/proofs/Invariants.antt's rule, in CBMC's words.
#pragma once
#include "decoder.h"

// Where the spec is, if it is still reading: the arguments of its next `up_to`.
typedef struct {
    bool reading;
    size_t most;
    uint32_t tunnel;
    unsigned type;
    int has, up, flow;
    const uint8_t *input;
    size_t len;
} place;
extern place spec;
extern outcome want;
void spec_step(void);

// clang-format off
#define LOOP_RULE \
    __CPROVER_assigns(next, flow, rest, spec, want) \
    __CPROVER_loop_invariant(spec.reading && spec.tunnel == tunnel && spec.type == next) \
    __CPROVER_loop_invariant((spec.has == 0 || spec.has == 1) && spec.has == (int)flow.known) \
    __CPROVER_loop_invariant(!flow.known || (spec.up == flow.to && spec.flow == flow.id)) \
    __CPROVER_loop_invariant(rest.len <= input.len && spec.len == rest.len && spec.most >= rest.len) \
    __CPROVER_loop_invariant(rest.data == input.data + (input.len - rest.len) && spec.input == rest.data) \
    __CPROVER_decreases(rest.len)
// The rule says that the pointers are equal, and this checks it. Setting them only tells CBMC what they point into.
#define LOOP_STEP \
    const uint8_t *here = input.data + (input.len - rest.len); \
    __CPROVER_assert(rest.data == here && spec.input == here, "both are at this place"); \
    rest.data = here; \
    spec.input = here; \
    spec_step();
// clang-format on
