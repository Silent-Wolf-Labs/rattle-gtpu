//! programs/encode/src/main.rt in Rust, for the demos: wraps standard input in one GTP-U packet, with
//! research/decoders/encoder.rs, and writes it to standard output.

#[path = "../decoders/encoder.rs"]
mod encoder;

use encoder::{Direction, EncodeError};
use std::io::{self, Read, Write};
use std::process::ExitCode;

fn main() -> ExitCode {
    let arguments: Vec<String> = std::env::args().skip(1).collect();
    let Some((tunnel, flow)) = parse(&arguments) else {
        eprintln!("usage: gtpuencode-rust TUNNEL [up|down FLOW] < DATA > PACKET");
        return ExitCode::from(2);
    };
    let (mut data, mut packet) = (Vec::new(), Vec::new());
    if io::stdin().read_to_end(&mut data).is_err() {
        eprintln!("can't read the input");
        return ExitCode::from(2);
    }
    let result = match flow {
        None => encoder::encode_4g(tunnel, &data, &mut packet),
        Some((direction, flow)) => encoder::encode_5g(tunnel, direction, flow, &data, &mut packet),
    };
    if let Err(error) = result {
        eprintln!(
            "error: {}",
            match error {
                EncodeError::TooLong => "too much data for one packet",
                EncodeError::InvalidFlow => "a flow is from 0 to 63",
            }
        );
        return ExitCode::from(1);
    }
    let mut out = io::stdout();
    if out.write_all(&packet).and_then(|()| out.flush()).is_err() {
        eprintln!("can't write the packet");
        return ExitCode::from(2);
    }
    ExitCode::SUCCESS
}

/// The tunnel and the flow are decimal numbers.
fn parse(arguments: &[String]) -> Option<(u32, Option<(Direction, u8)>)> {
    match arguments {
        [tunnel] => Some((tunnel.parse().ok()?, None)),
        [tunnel, direction, flow] => {
            let direction = match direction.as_str() {
                "up" => Direction::Uplink,
                "down" => Direction::Downlink,
                _ => return None,
            };
            Some((tunnel.parse().ok()?, Some((direction, flow.parse().ok()?))))
        }
        _ => None,
    }
}
