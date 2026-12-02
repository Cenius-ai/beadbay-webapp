#!/usr/bin/env bash
# BeadBay setup — installs project-level Python dependencies only.
# No system packages, no sudo, no services. Idempotent; exits without starting anything.
set -euo pipefail
cd "$(dirname "$0")"

python3 -m pip install --upgrade pip setuptools wheel --quiet
python3 -m pip install -r requirements.txt --quiet
python3 -m pip install -e . --quiet

# Fail loudly here rather than at first use if anything above is incomplete.
python3 -c 'import beadbay; raise SystemExit(beadbay.main(["thread", "estimate", "--beads", "40"]))' > /dev/null

echo "BeadBay is ready."
echo "  Try it    : python3 beadbay.py --help"
echo "  See it run: sh demo.sh"
echo "  Test it   : python3 -m pytest"
