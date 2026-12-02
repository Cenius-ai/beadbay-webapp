# Using BeadBay

Every command has the shape `python3 beadbay.py [--store PATH] <group> <command> [options]`.
`--help` works at every level, results go to stdout, and a failure is exactly one line on
stderr with a non-zero exit code.

Set `B=$PWD/beadbay.py` once if you like shorter commands; the examples below spell it out.

## 1. Seed bead inventory

```console
$ python3 beadbay.py --store /tmp/demo.json inventory add 'Red' --count 100
Added Red — no code, count 100.

$ python3 beadbay.py --store /tmp/demo.json inventory add 'Matte Black' --code MB-01 --count 220
Added Matte Black — code MB-01, count 220.

$ python3 beadbay.py --store /tmp/demo.json inventory list
NAME         CODE   COUNT
─────────────────────────
Matte Black  MB-01    220
Red                   100
```

Adjust when you use some up, and remove a color when it is gone:

```console
$ python3 beadbay.py --store /tmp/demo.json inventory adjust 'Matte Black' --delta -40
Matte Black: 220 -> 180

$ python3 beadbay.py --store /tmp/demo.json inventory remove 'Red'
Removed Red (count 100).
```

Things BeadBay refuses, and why:

```console
$ python3 beadbay.py --store /tmp/demo.json inventory add 'red' --count 5
beadbay.py: Red is already in the inventory (count 100) — use 'inventory adjust' to change it.
$ echo $?
1

$ python3 beadbay.py --store /tmp/demo.json inventory adjust 'Matte Black' --delta -300
beadbay.py: That would take Matte Black below zero: a delta of -300 on 180 gives -120; the count is still 180.
$ echo $?
1

$ python3 beadbay.py --store /tmp/demo.json inventory add 'Gold' --count abc
beadbay.py: The count must be a whole number (got 'abc').
$ echo $?
2
```

Names are matched case-insensitively but stored exactly as first entered, so `Red` stays
`Red` no matter how you type it later. The code is optional and stored as an empty string
when you omit `--code`.

## 2. Pattern row progress

```console
$ python3 beadbay.py --store /tmp/demo.json pattern start 'Scarf' --rows 40
Started Scarf — row 0 of 40 (0%)

$ python3 beadbay.py --store /tmp/demo.json pattern done Scarf
Scarf — row 1 of 40 (2%)

$ python3 beadbay.py --store /tmp/demo.json pattern start 'Belt' --rows 12
Started Belt — row 0 of 12 (0%)

$ python3 beadbay.py --store /tmp/demo.json pattern list
Scarf — row 1 of 40 (2%)
Belt — row 0 of 12 (0%)
```

`pattern done` always needs the name, so it can never advance the wrong pattern. Progress
is `floor(done_rows / total_rows * 100)`. A complete pattern is marked and refuses to
advance:

```console
$ python3 beadbay.py --store /tmp/demo.json pattern list
Scarf — row 2 of 40 (5%)
Belt — row 0 of 12 (0%)
Coaster — row 2 of 2 (100%) ✓ complete

$ python3 beadbay.py --store /tmp/demo.json pattern done Coaster
beadbay.py: Coaster is already complete (row 2 of 2, 100%) — nothing to advance.
$ echo $?
1
```

An unknown name (exit 1) or a missing name (exit 2) both list the patterns you do have:

```console
$ python3 beadbay.py --store /tmp/demo.json pattern done Nope
beadbay.py: The pattern 'Nope' is unknown. Known patterns: Scarf, Belt.

$ python3 beadbay.py --store /tmp/demo.json pattern done
beadbay.py: A pattern name is needed, e.g. pattern done Scarf. Known patterns: Scarf, Belt.
```

## 3. Thread length estimator

```console
$ python3 beadbay.py thread estimate --beads 120 --per-bead 0.6 --waste 15
Thread estimate for 120 beads
──────────────────────────────────────────────
formula : thread_cm = beads × per-bead × (1 + waste / 100)
values  : 120 × 0.6 cm × (1 + 15 / 100)
result  : 82.8 cm
```

`--per-bead` defaults to `1.0` cm and `--waste` to `0`, so `--beads 40` alone gives
`40.0 cm`. With no options at all you get the formula, the defaults and an example:

```console
$ python3 beadbay.py thread estimate
Thread length estimator
──────────────────────────────────────────────
formula  : thread_cm = beads × per-bead × (1 + waste / 100)
defaults : --per-bead 1.0 cm, --waste 0%
example  : python3 beadbay.py thread estimate --beads 40 --per-bead 1.0 --waste 10
           → 44.0 cm of thread for 40 beads
```

The estimate is printed, never stored — the estimator does not touch the store file at all.

## Scripting it

Exit codes are stable, so shell logic can branch on them:

| Code | Meaning |
| --- | --- |
| `0` | success |
| `1` | conflict or unknown name (duplicate, unknown color/pattern, adjust below zero, already complete) |
| `2` | usage or number error (missing value, non-numeric, negative, row total below 1) |
| `3` | the store file could not be read or written |

```bash
if python3 beadbay.py pattern done Scarf > /dev/null; then
    echo "one more row done"
else
    echo "Scarf is finished — pick up Belt instead"
fi
```

## Coloring

The `✓ complete` marker is drawn in the accent colour (`#1a9064`) only when stdout is a
terminal. Pipes, redirects and `NO_COLOR=1` get plain text, so recorded output and diffs
stay stable.
