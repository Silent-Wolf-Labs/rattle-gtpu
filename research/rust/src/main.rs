//! Times GTP-U encoders in Rust. usage: bench TRAFFIC plain|oxirush 4g|5g time|dump
mod plain;
use oxirush_gtp_u::Packet;
use std::{hint::black_box, io::Write, time::Instant};

struct Item<'a> { tunnel: u32, up: bool, flow: u8, data: &'a [u8] }

#[inline(never)]
fn oxirush(it: &Item, is_5g: bool, out: &mut Vec<u8>) -> bool {
    let packet = match (is_5g, it.up) {
        (false, _) => Packet::g_pdu(it.tunnel, it.data),
        (true, true) => Packet::uplink(it.tunnel, it.flow, it.data),
        (true, false) => Packet::downlink(it.tunnel, it.flow, it.data),
    };
    packet.encode_into(out).is_ok()
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let all = std::fs::read(&a[1]).unwrap();
    let mut items = Vec::new();
    let mut rest = &all[..];
    while rest.len() >= 8 {
        let n = u16::from_le_bytes([rest[6], rest[7]]) as usize;
        items.push(Item { tunnel: u32::from_le_bytes(rest[..4].try_into().unwrap()), up: rest[4] == 1, flow: rest[5], data: &rest[8..8 + n] });
        rest = &rest[8 + n..];
    }
    let (real, is_5g, dump) = (a[2] == "oxirush", a[3] == "5g", a[4] == "dump");
    let mut out: Vec<u8> = Vec::with_capacity(2048);
    let mut rounds = 1;
    let mut sample = if dump { 14 } else { -1 };
    while sample < 15 {
        let start = Instant::now();
        for _ in 0..rounds {
            for it in &items {
                out.clear();
                let ok = if real { oxirush(it, is_5g, &mut out) } else if is_5g {
                    plain::encode_5g(it.tunnel, if it.up { plain::Direction::Uplink } else { plain::Direction::Downlink }, it.flow, it.data, &mut out).is_ok()
                } else { plain::encode_4g(it.tunnel, it.data, &mut out).is_ok() };
                if !ok { std::process::exit(3) }
                black_box(out.as_slice());
                if dump { std::io::stdout().write_all(&out).unwrap() }
            }
        }
        let took = start.elapsed().as_nanos() as f64;
        if sample < 0 { if took < 2e7 { rounds *= 2; continue } }
        else if !dump { println!("{:.3}", took / rounds as f64 / items.len() as f64) }
        sample += 1;
    }
}
