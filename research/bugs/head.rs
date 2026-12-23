#![crate_type = "staticlib"]
// What comes before the Rust decoder in the bug experiment. research/bugs/mutants.py writes the decoder itself from
// gtpu/src/decoder.rt, less its contracts, and makes the bugs in that. This adds its types, and links it to decoder.h.
//
// decoder.rt writes `flags % 8 == 0`, and `%` is one of the places where bugs are made, so it stays as it is.
#![allow(clippy::manual_is_multiple_of)]

#[derive(Clone, Copy)]
pub enum Direction {
    Downlink,
    Uplink,
}

/// A decoded packet. The payload points into the packet: it is never copied.
#[derive(Clone, Copy)]
pub struct Packet<'a> {
    pub tunnel: u32,
    pub flow: Option<(Direction, u8)>,
    pub payload: &'a [u8],
}

/// Why a packet was refused. The numbers are decoder.h's.
#[derive(Clone, Copy)]
pub enum DecodeError {
    Truncated = 1,
    UnsupportedVersion,
    NotUserData,
    WrongLength,
    EmptyExtension,
    UnsupportedExtension,
}

/// decoder.h's `outcome`, with the same layout.
#[repr(C)]
pub struct Outcome {
    error: i32,
    tunnel: u32,
    has_flow: i32,
    up: i32,
    flow: i32,
    payload: *const u8,
    len: usize,
}

/// decoder.h's `run_decoder`: decodes `len` bytes at `data`, and writes what it makes of them to `out`.
///
/// # Safety
/// `data` must point to `len` readable bytes (or `len` must be 0), and `out` to an `outcome` it may write.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn run_decoder(data: *const u8, len: usize, out: *mut Outcome) {
    let input: &[u8] = if len == 0 { &[] } else { unsafe { std::slice::from_raw_parts(data, len) } };
    let outcome = match decode(input) {
        Err(error) => {
            Outcome { error: error as i32, tunnel: 0, has_flow: 0, up: 0, flow: 0, payload: std::ptr::null(), len: 0 }
        }
        Ok(p) => {
            let (has_flow, up, flow) = match p.flow {
                None => (0, 0, 0),
                Some((d, f)) => (1, d as i32, f as i32),
            };
            Outcome {
                error: 0,
                tunnel: p.tunnel,
                has_flow,
                up,
                flow,
                payload: p.payload.as_ptr(),
                len: p.payload.len(),
            }
        }
    };
    unsafe { *out = outcome };
}
