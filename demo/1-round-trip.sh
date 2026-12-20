#!/usr/bin/env bash
# Wraps some data in a 5G packet, and unwraps it again. Run `tests/ci.sh results` once first.
# shellcheck source-path=SCRIPTDIR
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
need gtpuencode gtpudecode

say "Wrap some data for a 5G network."
run "printf hello | gtpuencode 305419896 up 9 > $work/good.gtpu"
run "od -An -tx1 $work/good.gtpu"

say "Unwrap it again."
run "gtpudecode < $work/good.gtpu; echo"
