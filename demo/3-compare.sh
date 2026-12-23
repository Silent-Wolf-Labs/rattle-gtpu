#!/usr/bin/env bash
# Puts the same decoder in C, Rust and Rattle through the same tests, side by side. Run `tests/ci.sh results` once first.
# usage: demo/3-compare.sh [TEST...]   for example `demo/3-compare.sh 3`, or nothing for all seven
# shellcheck source-path=SCRIPTDIR
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
need gtpudecode gcc rustc bazel python3
exec research/compare.py "$@"
