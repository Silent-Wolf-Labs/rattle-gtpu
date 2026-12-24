#!/usr/bin/env bash
# Wraps some data in a 4G packet and a 5G packet, and unwraps each again, in C, Rust and Rattle. Fails if the three make
# different packets, or if anything comes back changed. Run `tests/ci.sh results` once first. Needs gcc and rustc.
# shellcheck source-path=SCRIPTDIR
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
need gtpuencode gtpudecode gcc rustc
build_c_and_rust encode decode

round_trip() { # NAME ARGUMENTS WANTED: what each decoder must say of the packet that its encoder made
  local name=$1 arguments=$2 wanted=$3 language
  for language in -c -rust ""; do
    run "printf hello | gtpuencode$language $arguments > $work/$name$language.gtpu"
    run "od -An -w21 -tx1 $work/$name$language.gtpu"
  done
  for language in -c -rust; do
    cmp "$work/$name$language.gtpu" "$work/$name.gtpu" || fail "gtpuencode$language and gtpuencode made different packets"
  done
  echo "Checked: C, Rust and Rattle made the same packet, byte for byte."

  say "Unwrap each again, in the language that made it."
  for language in -c -rust ""; do
    run "gtpudecode$language < $work/$name$language.gtpu && echo"
    "gtpudecode$language" < "$work/$name$language.gtpu" 2> "$work/said" > "$work/data"
    [ "$(cat "$work/said")" = "$wanted" ] || fail "gtpudecode$language should say: $wanted"
    printf hello | cmp - "$work/data" || fail "gtpudecode$language gave back other data"
  done
  echo "Checked: each gave back what went in."
}

say "4G: wrap some data in tunnel 305419896, in C, in Rust and in Rattle."
round_trip 4g "305419896" "tunnel=305419896"

say "5G: the same, and the packet also says the direction (up) and the flow (9)."
round_trip 5g "305419896 up 9" "tunnel=305419896 up flow=9"
