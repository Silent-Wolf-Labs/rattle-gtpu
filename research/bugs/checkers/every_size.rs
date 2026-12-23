// For Kani: every input of every size, with a rule for the decoder's loop. every_size.py puts this after the decoder
// and spec.rs, and puts the rule, `at_the_same_place`, on the loop. The spec reads the packet in step with the decoder,
// one extension each turn: where it would read on, it calls `again`. The rule is gtpu/proofs/Invariants.antt's.

// Where the spec is, if it is still reading: the arguments of its next `up_to`.
#[derive(Clone, Copy)]
struct Place {
    reading: bool,
    most: usize,
    tunnel: u32,
    kind: u32,
    flow: (bool, i32, u8),
    at: *const u8,
    len: usize,
}
// What a decoder gave, as plain values.
#[derive(Clone, Copy)]
struct Answer {
    error: i32,
    tunnel: u32,
    flow: (bool, i32, u8),
    at: *const u8,
    len: usize,
}
const NOWHERE: *const u8 = std::ptr::null();
static mut SPEC: Place =
    Place { reading: false, most: 0, tunnel: 0, kind: 0, flow: (false, 0, 0), at: NOWHERE, len: 0 };
// The spec's `most` at the start of the last turn. The rule says that it is smaller now, so the loop must end. Kani's own
// check for that, loop_decreases, refuses `rest.len()` here, though CBMC proves it for the same loop in C.
static mut BEFORE: usize = usize::MAX;
static mut WANT: Answer = Answer { error: 0, tunnel: 0, flow: (false, 0, 0), at: NOWHERE, len: 0 };

fn parts(flow: &Option<(Direction, u8)>) -> (bool, i32, u8) {
    match flow {
        None => (false, 0, 0),
        Some((direction, id)) => (true, *direction as i32, *id),
    }
}

fn answer(got: &Result<Packet<'_>, DecodeError>) -> Answer {
    match got {
        Err(error) => Answer { error: *error as i32, tunnel: 0, flow: (false, 0, 0), at: NOWHERE, len: 0 },
        Ok(p) => Answer {
            error: 0,
            tunnel: p.tunnel,
            flow: parts(&p.flow),
            at: p.payload.as_ptr(),
            len: p.payload.len(),
        },
    }
}

// In place of the spec's next call to itself: keeps where it would read on from. Nothing uses the error it gives.
fn again(
    most: usize,
    tunnel: u32,
    kind: u32,
    flow: Option<(Direction, u8)>,
    input: &[u8],
) -> Result<Packet<'_>, DecodeError> {
    let place = Place { reading: true, most, tunnel, kind, flow: parts(&flow), at: input.as_ptr(), len: input.len() };
    unsafe { SPEC = place };
    Err(DecodeError::Truncated)
}

// The spec reads one more extension, or finishes.
fn spec_step(input: &[u8]) {
    unsafe {
        let p = SPEC;
        SPEC.reading = false;
        BEFORE = p.most;
        let direction = if p.flow.1 == 1 { Direction::Uplink } else { Direction::Downlink };
        let flow = if p.flow.0 { Some((direction, p.flow.2)) } else { None };
        WANT = answer(&spec::up_to(p.most, p.tunnel, p.kind, flow, &input[input.len() - p.len..]));
    }
}

// The rule: at the start of each turn, the decoder and the spec are at the same place, and know the same.
fn at_the_same_place(input: &[u8], tunnel: u32, next: u8, flow: &Option<(Direction, u8)>, rest: &[u8]) -> bool {
    let s = unsafe { SPEC };
    s.reading
        && s.tunnel == tunnel
        && s.kind == next as u32
        && (s.flow.1 == 0 || s.flow.1 == 1)
        && s.flow == parts(flow)
        && rest.len() <= input.len()
        && s.len == rest.len()
        && s.most >= rest.len()
        && s.most < unsafe { BEFORE }
        && rest.as_ptr() == input.as_ptr().wrapping_add(input.len() - rest.len())
        && s.at == rest.as_ptr()
}

#[kani::proof]
#[kani::unwind(2)]
fn every_size() {
    // No allocation in Rust is larger than isize::MAX.
    let len: usize = kani::any_where(|len| *len <= isize::MAX as usize);
    let input: &[u8] = if len == 0 {
        &[]
    } else {
        unsafe {
            let data = std::alloc::alloc(std::alloc::Layout::array::<u8>(len).unwrap());
            kani::assume(!data.is_null());
            std::slice::from_raw_parts(data, len)
        }
    };
    // With loop rules, Kani starts statics with any value.
    unsafe {
        SPEC.reading = false;
        BEFORE = usize::MAX;
    }
    let first = answer(&spec::decode(input));
    unsafe { WANT = first };
    let got = answer(&decode(input));
    unsafe {
        if SPEC.reading {
            spec_step(input);
        }
        assert!(!SPEC.reading, "the spec has finished too");
        let want = WANT;
        assert!(got.error == want.error, "the same error, or none");
        assert!(got.tunnel == want.tunnel, "the same tunnel");
        assert!(got.flow == want.flow, "the same direction and flow, or none");
        assert!(got.at == want.at && got.len == want.len, "the same data");
    }
}
