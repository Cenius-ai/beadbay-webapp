"""End-to-end tests for BeadBay.

Every test drives the real command line in a subprocess, so the exit codes, the
stdout/stderr split and the JSON store are all exercised exactly as a user
would exercise them.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "beadbay.py"

EMPTY_INVENTORY = "No colors yet — add one with: inventory add 'Red' --count 100"
EMPTY_PATTERNS = "No patterns yet — start one with: pattern start 'Scarf' --rows 40"


def run(store: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ, NO_COLOR="1", PYTHONIOENCODING="utf-8")
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--store", str(store), *args],
        capture_output=True,
        text=True,
        cwd=str(ROOT),
        env=env,
    )


def one_error_line(result: subprocess.CompletedProcess[str]) -> str:
    """A failure prints nothing on stdout and exactly one line on stderr."""
    assert result.stdout == ""
    assert result.stderr.count("\n") == 1, result.stderr
    return result.stderr.strip()


@pytest.fixture()
def store(tmp_path: Path) -> Path:
    return tmp_path / "store.json"


# --------------------------------------------------------------------------
# T1 — skeleton, dispatch and the atomic JSON store
# --------------------------------------------------------------------------


def test_help_lists_all_three_command_groups() -> None:
    env = dict(os.environ, NO_COLOR="1")
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--help"],
        capture_output=True,
        text=True,
        cwd=str(ROOT),
        env=env,
    )
    assert result.returncode == 0
    for group in ("inventory", "pattern", "thread"):
        assert group in result.stdout


def test_version_flag() -> None:
    env = dict(os.environ, NO_COLOR="1")
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--version"],
        capture_output=True,
        text=True,
        cwd=str(ROOT),
        env=env,
    )
    assert result.returncode == 0
    assert "BeadBay" in result.stdout


def test_every_subcommand_has_help() -> None:
    for args in (
        ("inventory", "--help"),
        ("inventory", "add", "--help"),
        ("pattern", "done", "--help"),
        ("thread", "estimate", "--help"),
    ):
        result = run(Path("/tmp/beadbay-help-check.json"), *args)
        assert result.returncode == 0, args
        assert "usage" in result.stdout.lower()


def test_store_is_created_on_first_run(store: Path) -> None:
    assert not store.exists()
    result = run(store, "inventory", "list")
    assert result.returncode == 0
    assert result.stdout.strip() == EMPTY_INVENTORY
    data = json.loads(store.read_text(encoding="utf-8"))
    assert data == {"version": 1, "colors": [], "patterns": []}


def test_store_directory_is_created(tmp_path: Path) -> None:
    nested = tmp_path / "deep" / "nested" / "store.json"
    result = run(nested, "inventory", "list")
    assert result.returncode == 0
    assert nested.exists()


def test_unreadable_store_exits_three(store: Path) -> None:
    store.write_text("{ this is not json", encoding="utf-8")
    result = run(store, "inventory", "list")
    assert result.returncode == 3
    line = one_error_line(result)
    assert "could not read the store" in line.lower()


def test_store_with_wrong_shape_exits_three(store: Path) -> None:
    store.write_text(json.dumps({"version": 1, "colors": "nope"}), encoding="utf-8")
    result = run(store, "inventory", "list")
    assert result.returncode == 3
    assert "could not read the store" in one_error_line(result).lower()


def test_writes_leave_no_temp_files_behind(tmp_path: Path) -> None:
    store = tmp_path / "store.json"
    assert run(store, "inventory", "add", "Red", "--count", "100").returncode == 0
    assert run(store, "pattern", "start", "Scarf", "--rows", "40").returncode == 0
    assert sorted(p.name for p in tmp_path.iterdir()) == ["store.json"]


def test_store_option_also_works_after_the_command(store: Path) -> None:
    env = dict(os.environ, NO_COLOR="1")
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "inventory", "add", "Red", "--count", "5", "--store", str(store)],
        capture_output=True,
        text=True,
        cwd=str(ROOT),
        env=env,
    )
    assert result.returncode == 0
    assert json.loads(store.read_text(encoding="utf-8"))["colors"][0]["name"] == "Red"


# --------------------------------------------------------------------------
# T2 — inventory
# --------------------------------------------------------------------------


def test_add_without_code_lists_blank_code(store: Path) -> None:
    added = run(store, "inventory", "add", "Red", "--count", "100")
    assert added.returncode == 0
    assert added.stdout.strip() == "Added Red — no code, count 100."

    listed = run(store, "inventory", "list")
    assert listed.returncode == 0
    lines = listed.stdout.splitlines()
    red = next(line for line in lines if line.startswith("Red"))
    assert red.split() == ["Red", "100"]
    assert json.loads(store.read_text(encoding="utf-8"))["colors"][0]["code"] == ""


def test_add_with_code_keeps_both_colors(store: Path) -> None:
    assert run(store, "inventory", "add", "Red", "--count", "100").returncode == 0
    added = run(store, "inventory", "add", "Matte Black", "--code", "MB-01", "--count", "220")
    assert added.returncode == 0
    assert "MB-01" in added.stdout

    listed = run(store, "inventory", "list")
    assert listed.returncode == 0
    assert "Matte Black" in listed.stdout and "MB-01" in listed.stdout and "220" in listed.stdout
    assert "Red" in listed.stdout and "100" in listed.stdout


def test_duplicate_name_is_case_insensitive_conflict(store: Path) -> None:
    run(store, "inventory", "add", "Red", "--count", "100")
    before = store.read_text(encoding="utf-8")

    duplicate = run(store, "inventory", "add", "red", "--count", "5")
    assert duplicate.returncode == 1
    assert "already in the inventory" in one_error_line(duplicate)
    assert store.read_text(encoding="utf-8") == before

    listed = run(store, "inventory", "list")
    assert listed.stdout.count("Red") == 1
    assert "5" not in listed.stdout.replace("100", "")


def test_adjust_reports_old_and_new(store: Path) -> None:
    run(store, "inventory", "add", "Matte Black", "--count", "220")
    result = run(store, "inventory", "adjust", "Matte Black", "--delta", "30")
    assert result.returncode == 0
    assert result.stdout.strip() == "Matte Black: 220 -> 250"
    assert "250" in run(store, "inventory", "list").stdout


def test_adjust_below_zero_is_refused(store: Path) -> None:
    run(store, "inventory", "add", "Matte Black", "--count", "250")
    result = run(store, "inventory", "adjust", "Matte Black", "--delta", "-300")
    assert result.returncode == 1
    line = one_error_line(result)
    assert "below zero" in line and "Matte Black" in line
    assert "250" in run(store, "inventory", "list").stdout


def test_negative_count_is_a_usage_error(store: Path) -> None:
    result = run(store, "inventory", "add", "Teal", "--count", "-1")
    assert result.returncode == 2
    assert "cannot be negative" in one_error_line(result)
    assert "Teal" not in run(store, "inventory", "list").stdout


def test_non_numeric_count_is_a_usage_error(store: Path) -> None:
    run(store, "inventory", "add", "Matte Black", "--count", "250")
    before = store.read_text(encoding="utf-8")
    result = run(store, "inventory", "add", "Gold", "--count", "abc")
    assert result.returncode == 2
    assert "must be a whole number" in one_error_line(result)
    assert store.read_text(encoding="utf-8") == before
    listed = run(store, "inventory", "list").stdout
    assert "Gold" not in listed
    assert listed.splitlines()[0].split() == ["NAME", "CODE", "COUNT"]


def test_missing_count_option_is_a_usage_error(store: Path) -> None:
    result = run(store, "inventory", "add", "Red")
    assert result.returncode == 2
    assert "--count" in one_error_line(result)


def test_remove_deletes_the_color(store: Path) -> None:
    run(store, "inventory", "add", "Red", "--count", "100")
    removed = run(store, "inventory", "remove", "Red")
    assert removed.returncode == 0
    assert "Red" in removed.stdout
    assert run(store, "inventory", "list").stdout.strip() == EMPTY_INVENTORY


def test_remove_unknown_name_lists_known_colors(store: Path) -> None:
    run(store, "inventory", "add", "Red", "--count", "100")
    run(store, "inventory", "add", "Teal", "--count", "40")
    result = run(store, "inventory", "remove", "Nope")
    assert result.returncode == 1
    line = one_error_line(result)
    assert "Nope" in line and "Red" in line and "Teal" in line


def test_adjust_unknown_name_is_a_conflict(store: Path) -> None:
    result = run(store, "inventory", "adjust", "Nope", "--delta", "10")
    assert result.returncode == 1
    assert "No color named 'Nope'" in one_error_line(result)


def test_empty_inventory_message(store: Path) -> None:
    result = run(store, "inventory", "list")
    assert result.returncode == 0
    assert result.stdout.strip() == EMPTY_INVENTORY


def test_name_is_stored_as_first_entered(store: Path) -> None:
    run(store, "inventory", "add", "Dusty Rose", "--count", "12")
    run(store, "inventory", "adjust", "dusty rose", "--delta", "3")
    colors = json.loads(store.read_text(encoding="utf-8"))["colors"]
    assert colors == [
        {
            "name": "Dusty Rose",
            "code": "",
            "count": 15,
            "updated_at": colors[0]["updated_at"],
        }
    ]
    assert colors[0]["updated_at"].endswith("+00:00")


# --------------------------------------------------------------------------
# T3 — pattern progress
# --------------------------------------------------------------------------


def test_pattern_empty_state(store: Path) -> None:
    result = run(store, "pattern", "list")
    assert result.returncode == 0
    assert result.stdout.strip() == EMPTY_PATTERNS


def test_pattern_start_prints_row_zero(store: Path) -> None:
    started = run(store, "pattern", "start", "Scarf", "--rows", "40")
    assert started.returncode == 0
    assert started.stdout.strip() == "Started Scarf — row 0 of 40 (0%)"
    assert run(store, "pattern", "list").stdout.strip() == "Scarf — row 0 of 40 (0%)"


def test_pattern_duplicate_is_case_insensitive(store: Path) -> None:
    run(store, "pattern", "start", "Scarf", "--rows", "40")
    before = store.read_text(encoding="utf-8")
    duplicate = run(store, "pattern", "start", "scarf", "--rows", "10")
    assert duplicate.returncode == 1
    assert "already in the patterns" in one_error_line(duplicate)
    assert store.read_text(encoding="utf-8") == before
    assert run(store, "pattern", "list").stdout.strip() == "Scarf — row 0 of 40 (0%)"


@pytest.mark.parametrize("rows", ["0", "-5"])
def test_pattern_row_total_must_be_at_least_one(store: Path, rows: str) -> None:
    result = run(store, "pattern", "start", "Belt", "--rows", rows)
    assert result.returncode == 2
    assert "must be at least 1" in one_error_line(result)
    assert run(store, "pattern", "list").stdout.strip() == EMPTY_PATTERNS


def test_pattern_non_numeric_rows_is_a_usage_error(store: Path) -> None:
    result = run(store, "pattern", "start", "Belt", "--rows", "forty")
    assert result.returncode == 2
    assert "must be a whole number" in one_error_line(result)


def test_pattern_list_shows_every_pattern(store: Path) -> None:
    run(store, "pattern", "start", "Scarf", "--rows", "40")
    run(store, "pattern", "start", "Belt", "--rows", "12")
    result = run(store, "pattern", "list")
    assert result.returncode == 0
    assert result.stdout.splitlines() == [
        "Scarf — row 0 of 40 (0%)",
        "Belt — row 0 of 12 (0%)",
    ]


def test_pattern_done_advances_only_the_named_pattern(store: Path) -> None:
    run(store, "pattern", "start", "Scarf", "--rows", "40")
    run(store, "pattern", "start", "Belt", "--rows", "12")
    done = run(store, "pattern", "done", "Scarf")
    assert done.returncode == 0
    assert done.stdout.strip() == "Scarf — row 1 of 40 (2%)"
    assert run(store, "pattern", "list").stdout.splitlines() == [
        "Scarf — row 1 of 40 (2%)",
        "Belt — row 0 of 12 (0%)",
    ]


def test_pattern_done_unknown_name_lists_known_patterns(store: Path) -> None:
    run(store, "pattern", "start", "Scarf", "--rows", "40")
    run(store, "pattern", "start", "Belt", "--rows", "12")
    result = run(store, "pattern", "done", "Nope")
    assert result.returncode == 1
    line = one_error_line(result)
    assert "Nope" in line and "Scarf" in line and "Belt" in line


def test_pattern_done_without_a_name_is_a_usage_error_listing_known(store: Path) -> None:
    run(store, "pattern", "start", "Scarf", "--rows", "40")
    result = run(store, "pattern", "done")
    assert result.returncode == 2
    line = one_error_line(result)
    assert "pattern name is needed" in line and "Scarf" in line


def test_complete_pattern_cannot_be_advanced(store: Path) -> None:
    run(store, "pattern", "start", "Coaster", "--rows", "2")
    assert run(store, "pattern", "done", "Coaster").stdout.strip() == "Coaster — row 1 of 2 (50%)"
    assert run(store, "pattern", "done", "Coaster").stdout.strip() == "Coaster — row 2 of 2 (100%)"

    blocked = run(store, "pattern", "done", "Coaster")
    assert blocked.returncode == 1
    line = one_error_line(blocked)
    assert "already complete" in line and "row 2 of 2" in line and "100%" in line


def test_complete_pattern_is_marked_in_the_list(store: Path) -> None:
    run(store, "pattern", "start", "Coaster", "--rows", "2")
    run(store, "pattern", "done", "Coaster")
    run(store, "pattern", "done", "Coaster")
    listed = run(store, "pattern", "list").stdout.strip()
    assert listed.startswith("Coaster — row 2 of 2 (100%)")
    assert "complete" in listed


def test_progress_percent_is_floored(store: Path) -> None:
    run(store, "pattern", "start", "Band", "--rows", "3")
    assert run(store, "pattern", "done", "Band").stdout.strip() == "Band — row 1 of 3 (33%)"
    assert run(store, "pattern", "done", "Band").stdout.strip() == "Band — row 2 of 3 (66%)"


# --------------------------------------------------------------------------
# T4 — thread estimator
# --------------------------------------------------------------------------


def test_thread_help_state(store: Path) -> None:
    result = run(store, "thread", "estimate")
    assert result.returncode == 0
    assert "formula" in result.stdout
    assert "1.0 cm" in result.stdout
    assert "0%" in result.stdout
    assert "thread estimate --beads 40" in result.stdout
    assert not store.exists()  # the estimator never touches the store


def test_thread_defaults_to_one_centimetre_per_bead(store: Path) -> None:
    result = run(store, "thread", "estimate", "--beads", "40")
    assert result.returncode == 0
    assert "formula" in result.stdout
    assert "40.0 cm" in result.stdout


def test_thread_with_per_bead_and_waste(store: Path) -> None:
    result = run(
        store, "thread", "estimate", "--beads", "120", "--per-bead", "0.6", "--waste", "15"
    )
    assert result.returncode == 0
    assert "formula" in result.stdout
    assert "82.8 cm" in result.stdout


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        (("--beads", "0"), "greater than zero"),
        (("--beads", "-5"), "cannot be negative"),
        (("--beads", "abc"), "must be a whole number"),
        (("--beads", "40", "--waste", "-1"), "waste percentage cannot be negative"),
        (("--beads", "40", "--per-bead", "-0.5"), "per-bead allowance cannot be negative"),
        (("--beads", "40", "--per-bead", "thin"), "must be a number"),
    ],
)
def test_thread_validation_errors(
    store: Path, args: tuple[str, ...], expected: str
) -> None:
    result = run(store, "thread", "estimate", *args)
    assert result.returncode == 2
    assert expected in one_error_line(result)


# --------------------------------------------------------------------------
# T5 — documentation and the recorded demo stay honest
# --------------------------------------------------------------------------


def readme_lines() -> list[str]:
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    marked = text.split("<!-- quickstart:start -->", 1)[1].split("<!-- quickstart:end -->", 1)[0]
    block = marked.split("```bash", 1)[1].split("```", 1)[0]
    return [
        line.strip()
        for line in block.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]


def test_readme_quickstart_runs_end_to_end(tmp_path: Path) -> None:
    store = tmp_path / "quickstart.json"
    script = "set -e\n" + "\n".join(readme_lines())
    env = dict(os.environ, NO_COLOR="1", PYTHONIOENCODING="utf-8", STORE=str(store))
    result = subprocess.run(
        ["bash", "-c", script],
        capture_output=True,
        text=True,
        cwd=str(ROOT),
        env=env,
    )
    assert result.returncode == 0, result.stderr
    assert "Red" in result.stdout
    assert "Matte Black" in result.stdout
    assert "Scarf — row 40 of 40 (100%)" in result.stdout
    assert "82.8 cm" in result.stdout

    data = json.loads(store.read_text(encoding="utf-8"))
    assert [color["name"] for color in data["colors"]] == ["Red", "Matte Black"]
    scarf = next(pattern for pattern in data["patterns"] if pattern["name"] == "Scarf")
    assert (scarf["done_rows"], scarf["total_rows"]) == (40, 40)


def test_recorded_session_matches_the_demo_script() -> None:
    recorded = (ROOT / "demo" / "session.txt").read_text(encoding="utf-8")
    result = subprocess.run(
        ["sh", "demo.sh"],
        capture_output=True,
        text=True,
        cwd=str(ROOT),
        env=dict(os.environ, NO_COLOR="1", PYTHONIOENCODING="utf-8"),
    )
    assert result.returncode == 0, result.stderr
    combined = result.stdout + result.stderr
    assert combined == recorded


def test_recorded_session_has_no_placeholder_text() -> None:
    recorded = (ROOT / "demo" / "session.txt").read_text(encoding="utf-8")
    lowered = recorded.lower()
    for banned in ("todo", "placeholder", "lorem", "fixme", "xxx"):
        assert banned not in lowered
    assert "Matte Black" in recorded
    assert "82.8 cm" in recorded
    assert "$ python3 beadbay.py" in recorded


def test_demo_script_is_a_real_end_to_end_run() -> None:
    result = subprocess.run(
        ["sh", "demo.sh"],
        capture_output=True,
        text=True,
        cwd=str(ROOT),
        env=dict(os.environ, NO_COLOR="1", PYTHONIOENCODING="utf-8"),
    )
    assert result.returncode == 0
    assert "exit 1" in result.stdout  # conflict cases demonstrated
    assert "exit 2" in result.stdout  # usage cases demonstrated
    assert "✓ complete" in result.stdout
