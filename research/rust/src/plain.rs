pub enum EncodeError { TooLong, InvalidFlow }
#[derive(Clone, Copy)]
pub enum Direction { Downlink, Uplink }


pub fn encode_4g(tunnel: u32, payload: &[u8], out: &mut Vec<u8>) -> Result<(), EncodeError> {
    if payload.len() > 65535 {
        return Err(EncodeError::TooLong);
    }
    let n = (payload.len() as u16).to_be_bytes();
    let t = tunnel.to_be_bytes();
    out.reserve(8 + payload.len());
    out.extend_from_slice(&[0x30, 0xff, n[0], n[1], t[0], t[1], t[2], t[3]]);
    out.extend_from_slice(payload);
    Ok(())
}


pub fn encode_5g(tunnel: u32, direction: Direction, flow: u8, payload: &[u8], out: &mut Vec<u8>) -> Result<(), EncodeError> {
    if flow > 63 {
        return Err(EncodeError::InvalidFlow);
    }
    if payload.len() > 65527 {
        return Err(EncodeError::TooLong);
    }
    let n = (payload.len() as u16 + 8).to_be_bytes();
    let t = tunnel.to_be_bytes();
    let kind = match direction {
        Direction::Downlink => 0x00,
        Direction::Uplink => 0x10,
    };
    out.reserve(16 + payload.len());
    out.extend_from_slice(&[0x34, 0xff, n[0], n[1], t[0], t[1], t[2], t[3], 0, 0, 0, 0x85, 1, kind, flow, 0]);
    out.extend_from_slice(payload);
    Ok(())
}
