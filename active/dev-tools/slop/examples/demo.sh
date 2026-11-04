#!/usr/bin/env bash
# End-to-end demonstration of the slop enforcement loop.
#
#   nix-shell -p python3 --run "bash examples/demo.sh"
#
# Set PYTHON to a python3 binary if it is not on PATH.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
python="${PYTHON:-python3}"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

slop() { PYTHONPATH="$root/src" "$python" -m slop "$@"; }

cp "$root"/examples/*.py "$work"/
cd "$work"

echo "== seal: record the derivation of every description"
slop seal tally.py
echo "store entries: $(find .slop/store -name '*.json' | wc -l)"

echo
echo "== the description tree is readable without the code"
slop strip tally.py
cat .slop/skeletons/tally.py.slop

echo
echo "== regenerate the code from descriptions alone"
slop rebuild .slop/skeletons/tally.py.slop
diff -u tally.py .slop/skeletons/tally.py && echo "round trip: byte identical"

echo
echo "== same description, same code, in two unrelated files"
slop seal shared_a.py shared_b.py
echo "store entries: $(find .slop/store -name '*.json' | wc -l)"

echo
echo "== a description that drifts from its derivation is a collision"
{
  echo "# slop: lang=python n=2"
  echo "def clamp(value, low, high):"
  echo "    return min(high, max(low, value))"
  echo "#: keep value inside the inclusive low..high range"
} > drift.py
if slop seal drift.py; then
  echo "unexpected: collision was not detected"
  exit 1
fi
