// Made from rattle-gtpu's lib.rt, without its contracts.
#[derive(Clone, Copy)]
pub enum Direction { Downlink, Uplink }
#[derive(Clone, Copy)]
pub struct Packet<'a> { pub tunnel: u32, pub flow: Option<(Direction, u8)>, pub payload: &'a [u8] }
#[derive(Clone, Copy)]
pub enum DecodeError { Truncated = 1, UnsupportedVersion, NotUserData, WrongLength, EmptyExtension, UnsupportedExtension }

pub fn decode(input: &[u8]) -> Result<Packet<'_>, DecodeError>
{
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
        return Ok(Packet {
            tunnel,
            flow: None,
            payload: &input[8..],
        });
    }
    if input.len() < 12 {
        return Err(DecodeError::Truncated);
    }
    let first = if flags / 4 % 2 == 1 { input[11] } else { 0 };
    extensions(tunnel, first, &input[12..])
}

fn extensions(tunnel: u32, first: u8, input: &[u8]) -> Result<Packet<'_>, DecodeError>
{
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
    Ok(Packet {
        tunnel,
        flow,
        payload: rest,
    })
}
