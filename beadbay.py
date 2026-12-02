#!/usr/bin/env python3
"""BeadBay — seed-bead inventory, pattern row progress and thread estimation.

One file, standard library only. Run it as:

    python3 beadbay.py <group> <command> [options]
    python3 beadbay.py inventory add 'Red' --count 100
    python3 beadbay.py pattern done Scarf
    python3 beadbay.py thread estimate --beads 120 --per-bead 0.6 --waste 15

State lives in one readable JSON document (default ~/.beadbay/store.json,
override with the global --store PATH option) that is written atomically.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any, NoReturn, Sequence

VERSION = "1.0.0"
STORE_VERSION = 1
PROGRAM = "beadbay.py"
DEFAULT_STORE_PATH = Path.home() / ".beadbay" / "store.json"

EXIT_OK = 0
EXIT_CONFLICT = 1
EXIT_USAGE = 2
EXIT_STORE = 3

RULE = "─" * 46
ACCENT = "\x1b[38;2;26;144;100m"  # the committed accent, #1a9064
RESET = "\x1b[0m"


class BeadBayError(Exception):
    """A failure with a plain-language message and an exit code."""

    def __init__(self, message: str, code: int) -> None:
        super().__init__(message)
        self.message = message
        self.code = code


def usage_error(message: str) -> NoReturn:
    raise BeadBayError(message, EXIT_USAGE)


def conflict_error(message: str) -> NoReturn:
    raise BeadBayError(message, EXIT_CONFLICT)


def store_error(message: str) -> NoReturn:
    raise BeadBayError(message, EXIT_STORE)


# --------------------------------------------------------------------------
# output helpers
# --------------------------------------------------------------------------


def _color_enabled(stream: Any) -> bool:
    """Colour only on a real terminal, and never when NO_COLOR is set."""
    if os.environ.get("NO_COLOR", "") != "":
        return False
    return bool(getattr(stream, "isatty", lambda: False)())


def accent(text: str) -> str:
    return f"{ACCENT}{text}{RESET}" if _color_enabled(sys.stdout) else text


def say(line: str = "") -> None:
    print(line)


# --------------------------------------------------------------------------
# number parsing — one place, one message style, one exit code
# --------------------------------------------------------------------------


def whole_number(raw: str, what: str) -> int:
    try:
        return int(raw.strip())
    except ValueError:
        usage_error(f"The {what} must be a whole number (got '{raw}').")


def decimal_number(raw: str, what: str) -> Decimal:
    try:
        value = Decimal(raw.strip())
    except InvalidOperation:
        usage_error(f"The {what} must be a number (got '{raw}').")
    if not value.is_finite():
        usage_error(f"The {what} must be a number (got '{raw}').")
    return value


def color_count(raw: str) -> int:
    count = whole_number(raw, "count")
    if count < 0:
        usage_error(f"A count cannot be negative (got {count}).")
    return count


def row_total(raw: str) -> int:
    rows = whole_number(raw, "row total")
    if rows < 1:
        usage_error(f"The row total must be at least 1 (got {rows}).")
    return rows


def bead_count(raw: str) -> int:
    beads = whole_number(raw, "bead count")
    if beads < 0:
        usage_error(f"The bead count cannot be negative (got {beads}).")
    if beads == 0:
        usage_error("The bead count must be greater than zero.")
    return beads


def non_negative_decimal(raw: str, what: str) -> Decimal:
    value = decimal_number(raw, what)
    if value < 0:
        usage_error(f"The {what} cannot be negative (got {raw.strip()}).")
    return value


# --------------------------------------------------------------------------
# store
# --------------------------------------------------------------------------


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def new_store() -> dict[str, Any]:
    return {"version": STORE_VERSION, "colors": [], "patterns": []}


def _require(condition: bool, path: Path, detail: str) -> None:
    if not condition:
        store_error(
            f"Could not read the store at {path}: {detail}. "
            "Fix the file or delete it to start over."
        )


def load_store(path: Path) -> dict[str, Any]:
    """Read the store, creating an empty one on first run."""
    if not path.exists():
        store = new_store()
        save_store(path, store)
        return store

    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        store_error(
            f"Could not read the store at {path} ({exc.strerror or exc}). "
            "Check the path and its permissions."
        )

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        store_error(
            f"Could not read the store at {path}: it is not valid JSON "
            f"(line {exc.lineno}, column {exc.colno}). "
            "Fix the file or delete it to start over."
        )

    _require(isinstance(data, dict), path, "it is not a JSON object")
    colors = data.get("colors", [])
    patterns = data.get("patterns", [])
    _require(isinstance(colors, list), path, "'colors' is not a list")
    _require(isinstance(patterns, list), path, "'patterns' is not a list")

    clean_colors: list[dict[str, Any]] = []
    for entry in colors:
        _require(isinstance(entry, dict), path, "a colour entry is not an object")
        name = entry.get("name")
        _require(isinstance(name, str) and name != "", path, "a colour has no name")
        code = entry.get("code", "")
        count = entry.get("count")
        _require(isinstance(code, str), path, f"colour '{name}' has a non-text code")
        _require(
            isinstance(count, int) and not isinstance(count, bool),
            path,
            f"colour '{name}' has a non-integer count",
        )
        clean_colors.append(
            {
                "name": name,
                "code": code,
                "count": count,
                "updated_at": str(entry.get("updated_at", "")),
            }
        )

    clean_patterns: list[dict[str, Any]] = []
    for entry in patterns:
        _require(isinstance(entry, dict), path, "a pattern entry is not an object")
        name = entry.get("name")
        total = entry.get("total_rows")
        done = entry.get("done_rows", 0)
        _require(isinstance(name, str) and name != "", path, "a pattern has no name")
        _require(
            isinstance(total, int) and not isinstance(total, bool) and total >= 1,
            path,
            f"pattern '{name}' has an invalid row total",
        )
        _require(
            isinstance(done, int) and not isinstance(done, bool) and 0 <= done <= total,
            path,
            f"pattern '{name}' has an invalid row count",
        )
        clean_patterns.append(
            {
                "name": name,
                "total_rows": total,
                "done_rows": done,
                "updated_at": str(entry.get("updated_at", "")),
            }
        )

    version = data.get("version", STORE_VERSION)
    _require(
        isinstance(version, int) and not isinstance(version, bool),
        path,
        "'version' is not an integer",
    )
    _require(
        version <= STORE_VERSION,
        path,
        f"it was written by a newer BeadBay (store version {version})",
    )

    return {"version": STORE_VERSION, "colors": clean_colors, "patterns": clean_patterns}


def save_store(path: Path, store: dict[str, Any]) -> None:
    """Write the whole document atomically: temp file in the same directory, then replace."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        store_error(
            f"Could not create the store folder {path.parent} "
            f"({exc.strerror or exc})."
        )

    handle = None
    tmp_name = ""
    try:
        fd, tmp_name = tempfile.mkstemp(
            dir=str(path.parent), prefix=".store-", suffix=".tmp"
        )
        handle = os.fdopen(fd, "w", encoding="utf-8")
        json.dump(store, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
        handle.close()
        handle = None
        os.replace(tmp_name, path)
    except OSError as exc:
        store_error(
            f"Could not save the store at {path} ({exc.strerror or exc})."
        )
    finally:
        if handle is not None:
            handle.close()
        if tmp_name and os.path.exists(tmp_name):
            try:
                os.unlink(tmp_name)
            except OSError:
                pass


# --------------------------------------------------------------------------
# lookups
# --------------------------------------------------------------------------


def find_color(store: dict[str, Any], name: str) -> dict[str, Any] | None:
    wanted = name.casefold()
    for color in store["colors"]:
        if color["name"].casefold() == wanted:
            return color
    return None


def find_pattern(store: dict[str, Any], name: str) -> dict[str, Any] | None:
    wanted = name.casefold()
    for pattern in store["patterns"]:
        if pattern["name"].casefold() == wanted:
            return pattern
    return None


def known_colors(store: dict[str, Any]) -> str:
    names = sorted(color["name"] for color in store["colors"])
    if not names:
        return " The inventory is empty — add one with: inventory add 'Red' --count 100"
    return " Known colors: " + ", ".join(names) + "."


def known_patterns(store: dict[str, Any]) -> str:
    names = [pattern["name"] for pattern in store["patterns"]]
    if not names:
        return " No patterns have been started yet — try: pattern start 'Scarf' --rows 40"
    return " Known patterns: " + ", ".join(names) + "."


def required_name(raw: str, what: str) -> str:
    name = raw.strip()
    if not name:
        usage_error(f"A {what} name is needed, e.g. inventory add 'Red' --count 100.")
    return name


def progress(done: int, total: int) -> int:
    """Whole-percent progress, rounded down."""
    return (done * 100) // total


def progress_line(pattern: dict[str, Any], *, with_marker: bool = True) -> str:
    done = pattern["done_rows"]
    total = pattern["total_rows"]
    line = (
        f"{pattern['name']} — row {done} of {total} "
        f"({progress(done, total)}%)"
    )
    if with_marker and done >= total:
        line += " " + accent("✓ complete")
    return line


# --------------------------------------------------------------------------
# inventory commands
# --------------------------------------------------------------------------


def handle_inventory_add(
    args: argparse.Namespace, store: dict[str, Any], path: Path
) -> int:
    name = required_name(args.name, "color")
    count = color_count(args.count)
    code = (args.code or "").strip()

    existing = find_color(store, name)
    if existing is not None:
        conflict_error(
            f"{existing['name']} is already in the inventory "
            f"(count {existing['count']}) — use 'inventory adjust' to change it."
        )

    store["colors"].append(
        {"name": name, "code": code, "count": count, "updated_at": now_iso()}
    )
    save_store(path, store)

    if code:
        say(f"Added {name} — code {code}, count {count}.")
    else:
        say(f"Added {name} — no code, count {count}.")
    return EXIT_OK


def handle_inventory_list(
    args: argparse.Namespace, store: dict[str, Any], path: Path
) -> int:
    colors = sorted(store["colors"], key=lambda color: color["name"].casefold())
    if not colors:
        say("No colors yet — add one with: inventory add 'Red' --count 100")
        return EXIT_OK

    name_width = max([len("NAME")] + [len(color["name"]) for color in colors])
    code_width = max([len("CODE")] + [len(color["code"]) for color in colors])
    count_width = max([len("COUNT")] + [len(str(color["count"])) for color in colors])

    say(
        f"{'NAME':<{name_width}}  {'CODE':<{code_width}}  "
        f"{'COUNT':>{count_width}}"
    )
    say(RULE[: name_width + code_width + count_width + 4])
    for color in colors:
        say(
            f"{color['name']:<{name_width}}  {color['code']:<{code_width}}  "
            f"{str(color['count']):>{count_width}}"
        )
    return EXIT_OK


def handle_inventory_adjust(
    args: argparse.Namespace, store: dict[str, Any], path: Path
) -> int:
    name = required_name(args.name, "color")
    delta = whole_number(args.delta, "delta")

    color = find_color(store, name)
    if color is None:
        conflict_error(f"No color named '{name}' in the inventory.{known_colors(store)}")

    old = color["count"]
    new = old + delta
    if new < 0:
        conflict_error(
            f"That would take {color['name']} below zero: "
            f"a delta of {delta} on {old} gives {new}; the count is still {old}."
        )

    color["count"] = new
    color["updated_at"] = now_iso()
    save_store(path, store)
    say(f"{color['name']}: {old} -> {new}")
    return EXIT_OK


def handle_inventory_remove(
    args: argparse.Namespace, store: dict[str, Any], path: Path
) -> int:
    name = required_name(args.name, "color")
    color = find_color(store, name)
    if color is None:
        conflict_error(f"No color named '{name}' in the inventory.{known_colors(store)}")

    store["colors"] = [entry for entry in store["colors"] if entry is not color]
    save_store(path, store)
    say(f"Removed {color['name']} (count {color['count']}).")
    return EXIT_OK


# --------------------------------------------------------------------------
# pattern commands
# --------------------------------------------------------------------------


def handle_pattern_start(
    args: argparse.Namespace, store: dict[str, Any], path: Path
) -> int:
    name = required_name(args.name, "pattern")
    rows = row_total(args.rows)

    existing = find_pattern(store, name)
    if existing is not None:
        conflict_error(
            f"{existing['name']} is already in the patterns "
            f"(row {existing['done_rows']} of {existing['total_rows']}) — "
            f"use 'pattern done {existing['name']}' to advance it."
        )

    pattern = {
        "name": name,
        "total_rows": rows,
        "done_rows": 0,
        "updated_at": now_iso(),
    }
    store["patterns"].append(pattern)
    save_store(path, store)
    say(f"Started {name} — row 0 of {rows} (0%)")
    return EXIT_OK


def handle_pattern_list(
    args: argparse.Namespace, store: dict[str, Any], path: Path
) -> int:
    if not store["patterns"]:
        say("No patterns yet — start one with: pattern start 'Scarf' --rows 40")
        return EXIT_OK
    for pattern in store["patterns"]:
        say(progress_line(pattern))
    return EXIT_OK


def handle_pattern_done(
    args: argparse.Namespace, store: dict[str, Any], path: Path
) -> int:
    raw = (args.name or "").strip()
    if not raw:
        usage_error(
            "A pattern name is needed, e.g. pattern done Scarf." + known_patterns(store)
        )

    pattern = find_pattern(store, raw)
    if pattern is None:
        conflict_error(f"The pattern '{raw}' is unknown.{known_patterns(store)}")

    total = pattern["total_rows"]
    done = pattern["done_rows"]
    if done >= total:
        conflict_error(
            f"{pattern['name']} is already complete "
            f"(row {done} of {total}, {progress(done, total)}%) — nothing to advance."
        )

    pattern["done_rows"] = done + 1
    pattern["updated_at"] = now_iso()
    save_store(path, store)
    say(progress_line(pattern, with_marker=False))
    return EXIT_OK


# --------------------------------------------------------------------------
# thread command (pure: never touches the store)
# --------------------------------------------------------------------------

FORMULA = "thread_cm = beads × per-bead × (1 + waste / 100)"


def handle_thread_estimate(args: argparse.Namespace) -> int:
    if args.beads is None:
        say("Thread length estimator")
        say(RULE)
        say(f"formula  : {FORMULA}")
        say("defaults : --per-bead 1.0 cm, --waste 0%")
        say(
            "example  : python3 beadbay.py thread estimate "
            "--beads 40 --per-bead 1.0 --waste 10"
        )
        say("           → 44.0 cm of thread for 40 beads")
        return EXIT_OK

    beads = bead_count(args.beads)
    per_bead = (
        Decimal("1.0")
        if args.per_bead is None
        else non_negative_decimal(args.per_bead, "per-bead allowance")
    )
    waste = (
        Decimal("0")
        if args.waste is None
        else non_negative_decimal(args.waste, "waste percentage")
    )

    factor = Decimal(1) + waste / Decimal(100)
    result = (Decimal(beads) * per_bead * factor).quantize(
        Decimal("0.1"), rounding=ROUND_HALF_UP
    )

    say(f"Thread estimate for {beads} beads")
    say(RULE)
    say(f"formula : {FORMULA}")
    say(f"values  : {beads} × {per_bead} cm × (1 + {waste} / 100)")
    say(f"result  : {result} cm")
    return EXIT_OK


# --------------------------------------------------------------------------
# argument parsing
# --------------------------------------------------------------------------


class BeadBayParser(argparse.ArgumentParser):
    """argparse with one-line errors on stderr and the documented exit 2."""

    def error(self, message: str) -> NoReturn:  # type: ignore[override]
        print(f"{PROGRAM}: {message} (try '{PROGRAM} --help')", file=sys.stderr)
        raise SystemExit(EXIT_USAGE)


EPILOG = """\
examples:
  python3 beadbay.py inventory add 'Red' --count 100
  python3 beadbay.py inventory add 'Matte Black' --code MB-01 --count 220
  python3 beadbay.py inventory list
  python3 beadbay.py inventory adjust 'Matte Black' --delta 30
  python3 beadbay.py inventory remove 'Red'
  python3 beadbay.py pattern start 'Scarf' --rows 40
  python3 beadbay.py pattern done Scarf
  python3 beadbay.py pattern list
  python3 beadbay.py thread estimate --beads 120 --per-bead 0.6 --waste 15

exit codes:
  0 success   1 conflict or unknown name   2 usage or number error
  3 the store file could not be read or written
"""


def _add_store_option(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--store",
        metavar="PATH",
        default=argparse.SUPPRESS,
        help="store file to use (default: ~/.beadbay/store.json)",
    )


def build_parser() -> BeadBayParser:
    parser = BeadBayParser(
        prog=PROGRAM,
        description="BeadBay — seed-bead inventory, pattern progress and thread estimates.",
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--version", action="version", version=f"BeadBay {VERSION}"
    )
    _add_store_option(parser)

    groups = parser.add_subparsers(dest="group", metavar="<group>", title="command groups")

    # inventory -------------------------------------------------------------
    inventory = groups.add_parser(
        "inventory",
        help="track bead colors and how many you have",
        description="Track named bead colors, their manufacturer code and their count.",
        epilog="example: python3 beadbay.py inventory add 'Matte Black' --code MB-01 --count 220",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    inventory_sub = inventory.add_subparsers(
        dest="command", metavar="<command>", title="inventory commands"
    )
    inventory.set_defaults(group_parser=inventory)

    add = inventory_sub.add_parser("add", help="add a color", description="Add a bead color.")
    add.add_argument("name", help="color name, stored as first entered (matched case-insensitively)")
    add.add_argument("--code", default="", help="optional manufacturer code, e.g. MB-01")
    add.add_argument("--count", required=True, help="how many you have; a whole number, 0 or more")
    add.set_defaults(handler=handle_inventory_add)
    _add_store_option(add)

    list_command = inventory_sub.add_parser(
        "list", help="list colors", description="List every stored color, one per line."
    )
    list_command.set_defaults(handler=handle_inventory_list)
    _add_store_option(list_command)

    adjust = inventory_sub.add_parser(
        "adjust",
        help="change a count by a delta",
        description="Change a stored count by a positive or negative delta.",
        epilog="example: python3 beadbay.py inventory adjust 'Matte Black' --delta -30",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    adjust.add_argument("name", help="color name (matched case-insensitively)")
    adjust.add_argument("--delta", required=True, help="amount to add or subtract, e.g. 30 or -30")
    adjust.set_defaults(handler=handle_inventory_adjust)
    _add_store_option(adjust)

    remove = inventory_sub.add_parser(
        "remove", help="remove a color", description="Remove a stored color by name."
    )
    remove.add_argument("name", help="color name (matched case-insensitively)")
    remove.set_defaults(handler=handle_inventory_remove)
    _add_store_option(remove)

    # pattern ---------------------------------------------------------------
    pattern = groups.add_parser(
        "pattern",
        help="track row progress through a named pattern",
        description="Track named patterns row by row and see progress as row N of M (P%).",
        epilog="example: python3 beadbay.py pattern done Scarf",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    pattern_sub = pattern.add_subparsers(
        dest="command", metavar="<command>", title="pattern commands"
    )
    pattern.set_defaults(group_parser=pattern)

    start = pattern_sub.add_parser(
        "start", help="start a pattern", description="Start a named pattern with its total row count."
    )
    start.add_argument("name", help="pattern name, stored as first entered")
    start.add_argument("--rows", required=True, help="total rows in the pattern; a whole number, 1 or more")
    start.set_defaults(handler=handle_pattern_start)
    _add_store_option(start)

    pattern_list = pattern_sub.add_parser(
        "list", help="list patterns", description="List every pattern with its row progress."
    )
    pattern_list.set_defaults(handler=handle_pattern_list)
    _add_store_option(pattern_list)

    done = pattern_sub.add_parser(
        "done",
        help="mark the next row done",
        description="Advance one named pattern by exactly one row.",
        epilog="example: python3 beadbay.py pattern done Scarf",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    done.add_argument("name", nargs="?", help="pattern name (matched case-insensitively)")
    done.set_defaults(handler=handle_pattern_done)
    _add_store_option(done)

    # thread ----------------------------------------------------------------
    thread = groups.add_parser(
        "thread",
        help="estimate how much thread a bead count needs",
        description="Estimate thread length in centimetres: beads × per-bead × (1 + waste / 100).",
        epilog="example: python3 beadbay.py thread estimate --beads 120 --per-bead 0.6 --waste 15",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    thread_sub = thread.add_subparsers(
        dest="command", metavar="<command>", title="thread commands"
    )
    thread.set_defaults(group_parser=thread)

    estimate = thread_sub.add_parser(
        "estimate",
        help="estimate thread length",
        description=(
            "Estimate thread length in centimetres. Without --beads it prints the "
            "formula, the defaults and an example."
        ),
    )
    estimate.add_argument("--beads", help="bead count; a whole number greater than zero")
    estimate.add_argument(
        "--per-bead", dest="per_bead", help="centimetres of thread per bead (default: 1.0)"
    )
    estimate.add_argument(
        "--waste", help="extra thread for knots and tails, as a percentage (default: 0)"
    )
    estimate.set_defaults(handler=handle_thread_estimate)
    _add_store_option(estimate)

    return parser


def resolve_store_path(raw: str | None) -> Path:
    if not raw:
        return DEFAULT_STORE_PATH
    return Path(raw).expanduser()


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    group = getattr(args, "group", None)
    command = getattr(args, "command", None)

    if command is None:
        if group is None:
            parser.print_help()
            return EXIT_OK
        print(
            f"{PROGRAM}: a command is needed, e.g. '{group} list' "
            f"— see '{PROGRAM} {group} --help'.",
            file=sys.stderr,
        )
        return EXIT_USAGE

    try:
        if group == "thread":
            return args.handler(args)
        store_path = resolve_store_path(getattr(args, "store", None))
        store = load_store(store_path)
        return args.handler(args, store, store_path)
    except BeadBayError as exc:
        print(f"{PROGRAM}: {exc.message}", file=sys.stderr)
        return exc.code
    except BrokenPipeError:
        return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
