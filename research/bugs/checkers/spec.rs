// gtpu/specs/Lib.antt's `decode`, in Rust, for Kani: what a decoder must give for each input. It follows the spec rule
// by rule, not the decoder, and is as slow and plain as the spec. Each function has the name of the rule it is.
// checkers.py puts it after the decoder, with its types, and then the two checks below.
mod spec {
    use super::{DecodeError, Direction, Packet};
    type Flow = Option<(Direction, u8)>;

    // `byte`: the byte at this place, or 0 past the end.
    fn byte(input: &[u8], at: usize) -> u32 {
        if at < input.len() { input[at] as u32 } else { 0 }
    }
    fn half(input: &[u8], at: usize) -> u32 {
        256 * byte(input, at) + byte(input, at + 1)
    }
    fn size(input: &[u8]) -> usize {
        byte(input, 0) as usize * 4
    }

    fn container(input: &[u8]) -> Result<Flow, DecodeError> {
        if byte(input, 1) / 16 == 0 {
            return Ok(Some((Direction::Downlink, (byte(input, 2) % 64) as u8)));
        }
        if byte(input, 1) / 16 == 1 {
            return Ok(Some((Direction::Uplink, (byte(input, 2) % 64) as u8)));
        }
        Err(DecodeError::UnsupportedExtension)
    }

    fn learned(kind: u32, flow: Flow, input: &[u8]) -> Result<Flow, DecodeError> {
        if kind == 133 {
            return container(input);
        }
        if kind < 128 {
            return Ok(flow);
        }
        Err(DecodeError::UnsupportedExtension)
    }

    fn extension(kind: u32, flow: Flow, input: &[u8]) -> Result<Flow, DecodeError> {
        if input.is_empty() {
            return Err(DecodeError::Truncated);
        }
        if size(input) == 0 {
            return Err(DecodeError::EmptyExtension);
        }
        if input.len() < size(input) {
            return Err(DecodeError::Truncated);
        }
        learned(kind, flow, input)
    }

    fn up_to(most: usize, tunnel: u32, kind: u32, flow: Flow, input: &[u8]) -> Result<Packet<'_>, DecodeError> {
        if kind == 0 {
            return Ok(Packet { tunnel, flow, payload: input });
        }
        if most == 0 {
            return Err(DecodeError::Truncated);
        }
        let flow = extension(kind, flow, input)?;
        let s = size(input);
        up_to(most - 1, tunnel, byte(input, s - 1), flow, &input[s..])
    }

    fn body(tunnel: u32, flags: u32, input: &[u8]) -> Result<Packet<'_>, DecodeError> {
        if flags % 8 == 0 {
            return Ok(Packet { tunnel, flow: None, payload: &input[8..] });
        }
        if input.len() < 12 {
            return Err(DecodeError::Truncated);
        }
        let kind = if flags / 4 % 2 == 1 { byte(input, 11) } else { 0 };
        up_to(input.len() - 12, tunnel, kind, None, &input[12..])
    }

    pub fn decode(input: &[u8]) -> Result<Packet<'_>, DecodeError> {
        if input.len() < 8 {
            return Err(DecodeError::Truncated);
        }
        if byte(input, 0) / 16 != 3 {
            return Err(DecodeError::UnsupportedVersion);
        }
        if byte(input, 1) != 255 {
            return Err(DecodeError::NotUserData);
        }
        if input.len() - 8 != half(input, 2) as usize {
            return Err(DecodeError::WrongLength);
        }
        body(half(input, 4) << 16 | half(input, 6), byte(input, 0), input)
    }
}

const MAX: usize = 24;

// Every input of up to MAX bytes: the decoder never reads out of bounds, overflows, panics or runs forever. Kani
// looks for those itself.
#[kani::proof]
#[kani::unwind(27)]
fn safety() {
    let input: [u8; MAX] = kani::any();
    let len: usize = kani::any_where(|len| *len <= MAX);
    let _ = decode(&input[..len]);
}

// And it gives what the spec says: the same error, or the same tunnel, direction, flow and data.
#[kani::proof]
#[kani::unwind(27)]
fn against_spec() {
    let input: [u8; MAX] = kani::any();
    let len: usize = kani::any_where(|len| *len <= MAX);
    let input = &input[..len];
    match (decode(input), spec::decode(input)) {
        (Err(got), Err(want)) => assert!(got as i32 == want as i32, "the same error"),
        (Ok(got), Ok(want)) => {
            assert!(got.tunnel == want.tunnel, "the same tunnel");
            let flow = |p: &Packet| p.flow.map(|(d, f)| (d as i32, f));
            assert!(flow(&got) == flow(&want), "the same direction and flow, or none");
            assert!(
                got.payload.as_ptr() == want.payload.as_ptr() && got.payload.len() == want.payload.len(),
                "the same data"
            );
        }
        _ => panic!("an error if and only if the spec has one"),
    }
}
