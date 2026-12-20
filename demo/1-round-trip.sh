#!/usr/bin/env bash
# Wraps some data in a 4G packet and a 5G packet, and unwraps each again. Run `tests/ci.sh results` once first.
# shellcheck source-path=SCRIPTDIR
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
need gtpuencode gtpudecode

say "4G: wrap some data in tunnel 305419896."
run "printf hello | gtpuencode 305419896 > $work/4g.gtpu"
run "od -An -tx1 $work/4g.gtpu"

say "Unwrap it again."
run "gtpudecode < $work/4g.gtpu; echo"

say "5G: the same, and the packet also says the direction (up) and the flow (9)."
run "printf hello | gtpuencode 305419896 up 9 > $work/good.gtpu"
run "od -An -tx1 $work/good.gtpu"

say "Unwrap it again."
run "gtpudecode < $work/good.gtpu; echo"
