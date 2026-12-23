#!/usr/bin/env bash
# Downloads the outside decoders that the recorded speed results were measured against,
# at the exact commits used, into research/speed/third_party (not part of this repository).
# compare.py doesn't need them.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p third_party
get() { # folder url commit
  [ -d "third_party/$1" ] && { echo "third_party/$1 is already there"; return; }
  git init -q "third_party/$1"
  git -C "third_party/$1" fetch -q --depth 1 "$2" "$3"
  git -C "third_party/$1" checkout -q FETCH_HEAD
}
get open5gs https://github.com/open5gs/open5gs.git 157f611a530e292e40ec50f9d23f0ef5d4fcd6a6   # v2.8.0, AGPL-3.0
get oxirush-gtp-u https://github.com/linouxis9/oxirush-gtp-u.git 92507b5669f6ddcfe209b71f183e9ca5b0664134
