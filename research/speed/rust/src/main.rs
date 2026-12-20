//! usage: speed TRAFFIC same|real|none 4g|5g enc|dec|send time|dump IN_SHIFT OUT_PAD
//! With the `real` feature (as build.sh builds it), `real` times oxirush-gtp-u. Without it (as compare.py builds it), there is no `real`.
#[path = "../../encoder.rs"] mod encoder;
#[path = "../../decoder.rs"] mod decoder;
use encoder::Direction;
use std::{hint::black_box, io::Write, net::UdpSocket, time::Instant};
#[cfg(feature = "real")]
type Real<'a> = oxirush_gtp_u::Packet<&'a [u8]>;
struct Item<'a> { tunnel: u32, up: bool, flow: u8, data: &'a [u8] }

#[inline(never)]
fn enc_same(it: &Item, five: bool, out: &mut Vec<u8>) -> bool {
    if five { encoder::encode_5g(it.tunnel, if it.up { Direction::Uplink } else { Direction::Downlink }, it.flow, it.data, out).is_ok() }
    else { encoder::encode_4g(it.tunnel, it.data, out).is_ok() }
}
#[inline(never)]
fn enc_none(it: &Item, _five: bool, out: &mut Vec<u8>) -> bool { black_box(it); black_box(out); true }
#[cfg(feature = "real")]
#[inline(never)]
fn enc_real(it: &Item, five: bool, out: &mut Vec<u8>) -> bool {
    match (five, it.up) { (false, _) => Real::g_pdu(it.tunnel, it.data), (true, true) => Real::uplink(it.tunnel, it.flow, it.data), (true, false) => Real::downlink(it.tunnel, it.flow, it.data) }.encode_into(out).is_ok()
}
#[inline]
fn digest(tunnel: u32, has: u64, up: u64, flow: u8, len: usize) -> u64 { 1 + tunnel as u64 + (has << 32) + (up << 33) + ((flow as u64) << 34) + ((len as u64) << 40) }
#[inline(never)]
fn dec_same(input: &[u8]) -> u64 {
    match decoder::decode(input) {
        Err(_) => 0,
        Ok(p) => match p.flow { None => digest(p.tunnel, 0, 0, 0, p.payload.len()), Some((d, f)) => digest(p.tunnel, 1, d as u64, f, p.payload.len()) },
    }
}
#[inline(never)]
fn dec_none(input: &[u8]) -> u64 { black_box(input.as_ptr()); 1 + input.len() as u64 }
#[cfg(feature = "real")]
#[inline(never)]
fn dec_real(input: &[u8]) -> u64 {
    use oxirush_gtp_u::PduSessionContainer::Uplink;
    match oxirush_gtp_u::Packet::decode_borrowed(input) {
        Err(_) => 0,
        Ok(p) => match p.qfi() { None => digest(p.teid, 0, 0, 0, p.payload.len()), Some(f) => digest(p.teid, 1, matches!(p.pdu_session_container(), Some(Uplink(_))) as u64, f, p.payload.len()) },
    }
}
#[cfg(not(feature = "real"))]
fn enc_real(_: &Item, _: bool, _: &mut Vec<u8>) -> bool { std::process::exit(2) }
#[cfg(not(feature = "real"))]
fn dec_real(_: &[u8]) -> u64 { std::process::exit(2) }

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let (shift, pad): (usize, usize) = (a[6].parse().unwrap(), a[7].parse().unwrap());
    let mut all = vec![0u8; shift]; all.extend(std::fs::read(&a[1]).unwrap());
    let (mut items, mut rest) = (Vec::new(), &all[shift..]);
    while rest.len() >= 8 {
        let n = u16::from_le_bytes([rest[6], rest[7]]) as usize;
        items.push(Item { tunnel: u32::from_le_bytes(rest[..4].try_into().unwrap()), up: rest[4] == 1, flow: rest[5], data: &rest[8..8 + n] });
        rest = &rest[8 + n..];
    }
    let (real, none, five, dec, send, dump) = (a[2] == "real", a[2] == "none", a[3] == "5g", a[4] == "dec", a[4] == "send", a[5] == "dump");
    let (mut wire, mut ends) = (vec![0u8; shift], Vec::new());
    for it in &items { enc_same(it, five, &mut wire); ends.push(wire.len()); }
    let mut start = shift; let packets: Vec<&[u8]> = ends.iter().map(|&e| { let p = &wire[start..e]; start = e; p }).collect();
    let mut out: Vec<u8> = Vec::with_capacity(131072); out.resize(pad, 0);
    let socket = send.then(|| { let sink = UdpSocket::bind("127.0.0.1:0").unwrap(); let s = UdpSocket::bind("127.0.0.1:0").unwrap(); s.connect(sink.local_addr().unwrap()).unwrap(); (s, sink) });
    let mut total = 0u64; let mut rounds = 1; let mut sample = if dump { 4 } else { -1 };
    while sample < 5 {
        let start = Instant::now();
        for _ in 0..rounds {
            if dec { for &p in &packets {
                let got = if real { dec_real(p) } else if none { dec_none(p) } else { dec_same(p) };
                if got == 0 { std::process::exit(3) }
                total = total.wrapping_add(got);
                if dump { println!("{got}") }
            } } else { for it in &items {
                out.truncate(pad);
                if !(if real { enc_real(it, five, &mut out) } else if none { enc_none(it, five, &mut out) } else { enc_same(it, five, &mut out) }) { std::process::exit(3) }
                let bytes = black_box(&out[pad..]);
                if let Some((s, _)) = &socket && s.send(bytes).ok() != Some(bytes.len()) { std::process::exit(4) }
                if dump { std::io::stdout().write_all(bytes).unwrap() }
            } }
        }
        black_box(total);
        let took = start.elapsed().as_nanos() as f64;
        if sample < 0 && took < 4e6 { rounds *= 2; continue }
        if sample >= 0 && !dump { println!("{:.3}", took / rounds as f64 / items.len() as f64) }
        sample += 1;
    }
}
