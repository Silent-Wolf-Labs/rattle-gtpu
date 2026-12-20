#![crate_type = "staticlib"]
#[derive(Clone, Copy)]
pub enum Direction { Downlink, Uplink }
#[derive(Clone, Copy)]
pub struct Packet<'a> { pub tunnel: u32, pub flow: Option<(Direction, u8)>, pub payload: &'a [u8] }
#[derive(Clone, Copy)]
pub enum DecodeError { Truncated = 1, UnsupportedVersion, NotUserData, WrongLength, EmptyExtension, UnsupportedExtension }

#[repr(C)]
pub struct Outcome { error: i32, tunnel: u32, has_flow: i32, up: i32, flow: i32, payload: *const u8, len: usize }

/// # Safety
/// The harness passes a valid buffer.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn run_decoder(data: *const u8, len: usize, out: *mut Outcome) {
    let input: &[u8] = if len == 0 { &[] } else { unsafe { std::slice::from_raw_parts(data, len) } };
    let outcome = match decode(input) {
        Err(error) => Outcome { error: error as i32, tunnel: 0, has_flow: 0, up: 0, flow: 0, payload: std::ptr::null(), len: 0 },
        Ok(p) => {
            let (has_flow, up, flow) = match p.flow { None => (0, 0, 0), Some((d, f)) => (1, d as i32, f as i32) };
            Outcome { error: 0, tunnel: p.tunnel, has_flow, up, flow, payload: p.payload.as_ptr(), len: p.payload.len() }
        }
    };
    unsafe { *out = outcome };
}

