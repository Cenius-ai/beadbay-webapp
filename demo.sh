#!/bin/sh
# BeadBay end-to-end demo.
#
# Runs the whole tool against a throwaway store so it is safe to re-run:
# inventory -> pattern progress -> thread estimate, including the error
# cases and their exit codes. Non-interactive; exits 0.
#
#   sh demo.sh            # print the transcript
#   sh demo.sh > out.txt  # record it

set -u
cd "$(dirname "$0")" || exit 1

STORE=".demo/store.json"
RULE="──────────────────────────────────────────────"

rm -rf .demo

section() {
    printf '\n%s\n%s\n\n' "$1" "$RULE"
}

run() {
    printf '$ python3 beadbay.py --store %s' "$STORE"
    for arg in "$@"; do
        case "$arg" in
            *" "*) printf " '%s'" "$arg" ;;
            *) printf ' %s' "$arg" ;;
        esac
    done
    printf '\n'
    python3 beadbay.py --store "$STORE" "$@" 2>&1
    printf 'exit %s\n\n' "$?"
}

printf 'BeadBay demo — inventory, pattern progress, thread estimate\n'
printf '%s\n' "$RULE"
printf 'store for this run: %s (throwaway, recreated each time)\n' "$STORE"

section "1. Seed bead inventory"
run inventory list
run inventory add 'Red' --count 100
run inventory add 'Matte Black' --code MB-01 --count 220
run inventory add 'Teal' --code TL-07 --count 40
run inventory list
run inventory adjust 'Matte Black' --delta 30
run inventory add 'red' --count 5
run inventory adjust 'Red' --delta -300
run inventory add 'Gold' --count abc
run inventory remove 'Teal'
run inventory list

section "2. Pattern row progress"
run pattern list
run pattern start 'Scarf' --rows 40
run pattern start 'Belt' --rows 12
run pattern list
run pattern done Scarf
run pattern done Scarf
run pattern done Nope
run pattern start 'Coaster' --rows 2
run pattern done Coaster
run pattern done Coaster
run pattern done Coaster
run pattern list

section "3. Thread length estimator"
run thread estimate
run thread estimate --beads 40
run thread estimate --beads 120 --per-bead 0.6 --waste 15
run thread estimate --beads 0
run thread estimate --beads 40 --waste -1

section "4. The store is plain, readable JSON"
printf '$ cat %s\n' "$STORE"
sed 's/"updated_at": "[^"]*"/"updated_at": "<when it last changed>"/' "$STORE"
printf '\nDone. Every run above was local, offline and non-interactive.\n'
