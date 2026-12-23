// The decoder that the Rust timing program times: gtpu/src/decoder.rt's, written in Rust, without its contracts.
// It is kept as decoder.rt writes it, so that the three languages run the same steps.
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

/// Why a packet was refused.
#[derive(Clone, Copy)]
pub enum DecodeError {
    Truncated = 1,
    UnsupportedVersion,
    NotUserData,
    WrongLength,
    EmptyExtension,
    UnsupportedExtension,
}

/// Reads one whole packet: the 8-byte header, then for 5G the 4 optional bytes and the extensions.
pub fn decode(input: &[u8]) -> Result<Packet<'_>, DecodeError> {
    if input.len() < 8 {
        return Err(DecodeError::Truncated);
    }
    let flags = input[0];
    if flags / 16 != 3 {
        return Err(DecodeError::UnsupportedVersion);
    }
    if input[1] != 255 {
        return Err(DecodeError::NotUserData);
    }
    if input.len() - 8 != u16::from_be_bytes([input[2], input[3]]) as usize {
        return Err(DecodeError::WrongLength);
    }
    let tunnel = u32::from_be_bytes([input[4], input[5], input[6], input[7]]);
    if flags % 8 == 0 {
        return Ok(Packet { tunnel, flow: None, payload: &input[8..] });
    }
    if input.len() < 12 {
        return Err(DecodeError::Truncated);
    }
    let first = if flags / 4 % 2 == 1 { input[11] } else { 0 };
    extensions(tunnel, first, &input[12..])
}

/// Reads the chain of extensions. Each starts with its size in 4-byte units and ends with the next one's type.
/// Type 0x85 is the PDU Session Container, which names the direction and flow.
fn extensions(tunnel: u32, first: u8, input: &[u8]) -> Result<Packet<'_>, DecodeError> {
    let mut next = first;
    let mut flow = None;
    let mut rest = input;
    while next != 0 {
        if rest.is_empty() {
            return Err(DecodeError::Truncated);
        }
        let size = rest[0] as usize * 4;
        if size == 0 {
            return Err(DecodeError::EmptyExtension);
        }
        if rest.len() < size {
            return Err(DecodeError::Truncated);
        }
        if next == 0x85 {
            let direction = match rest[1] / 16 {
                0 => Direction::Downlink,
                1 => Direction::Uplink,
                _ => return Err(DecodeError::UnsupportedExtension),
            };
            flow = Some((direction, rest[2] % 64));
        } else if next >= 128 {
            return Err(DecodeError::UnsupportedExtension);
        }
        next = rest[size - 1];
        rest = &rest[size..];
    }
    Ok(Packet { tunnel, flow, payload: rest })
}
