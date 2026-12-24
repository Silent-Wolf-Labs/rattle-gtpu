//! programs/decode/src/main.rt in Rust, for the demos: reads one GTP-U packet from standard input, with
//! research/decoders/decoder.rs. Writes its data to standard output, and the rest to standard error.

#[path = "../decoders/decoder.rs"]
mod decoder;

use decoder::{DecodeError, Direction};
use std::io::{self, Read, Write};
use std::process::ExitCode;

fn main() -> ExitCode {
    let mut input = Vec::new();
    if io::stdin().read_to_end(&mut input).is_err() {
        eprintln!("can't read the input");
        return ExitCode::from(2);
    }
    let packet = match decoder::decode(&input) {
        Ok(packet) => packet,
        Err(error) => {
            let reason = match error {
                DecodeError::Truncated => "truncated",
                DecodeError::UnsupportedVersion => "unsupported version",
                DecodeError::NotUserData => "not user data",
                DecodeError::WrongLength => "wrong length",
                DecodeError::EmptyExtension => "empty extension",
                DecodeError::UnsupportedExtension => "unsupported extension",
            };
            eprintln!("error: {reason}");
            return ExitCode::from(1);
        }
    };
    match packet.flow {
        None => eprintln!("tunnel={}", packet.tunnel),
        Some((Direction::Downlink, flow)) => eprintln!("tunnel={} down flow={flow}", packet.tunnel),
        Some((Direction::Uplink, flow)) => eprintln!("tunnel={} up flow={flow}", packet.tunnel),
    }
    let mut out = io::stdout();
    if out.write_all(packet.payload).and_then(|()| out.flush()).is_err() {
        eprintln!("can't write the data");
        return ExitCode::from(2);
    }
    ExitCode::SUCCESS
}
