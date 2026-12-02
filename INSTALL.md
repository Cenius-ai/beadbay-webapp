# Installing BeadBay

BeadBay is a single Python file with **no runtime dependencies**. Installation is only
about getting `pytest` for the test suite and, optionally, a `beadbay` command on your
`PATH`.

## Prerequisites

Listed here, never installed by `install.sh`:

| Requirement | Notes |
| --- | --- |
| Python 3.9 or newer | `python3 --version` must print 3.9+. No virtualenv is required. |
| pip | Ships with Python. Used for `pytest` and the optional `beadbay` command. |

Nothing else: no compiler, no database, no system services, no network at run time.

## Steps

1. **Install the project dependencies and the command**

   ```bash
   bash install.sh
   ```

   The script upgrades pip/setuptools/wheel, installs `requirements.txt` (pytest), installs
   the project itself with `pip install -e .` so the `beadbay` command lands on your
   `PATH`, runs a self-check, and exits. It never starts a server and needs no `sudo`,
   `apt-get` or `brew`. It is safe to re-run.

   Prefer no install at all? `python3 beadbay.py ...` works directly from the checkout —
   the console script is a convenience, not a requirement.

2. **Verify the tool runs (the demo step)**

   ```bash
   sh demo.sh
   ```

   `demo.sh` populates a throwaway store at `.demo/store.json` (recreated on each run) and
   walks through the inventory, pattern progress and thread estimate commands, including
   the error cases and their exit codes. This is the seed-and-smoke-test step for a CLI:
   there is no database to migrate and no server to boot.

3. **Run the test suite**

   ```bash
   python3 -m pytest
   ```

   The suite drives the real command line in subprocesses, executes the README quickstart
   and compares `demo.sh`'s output against the committed `demo/session.txt`.

4. **Start using it**

   ```bash
   python3 beadbay.py --help
   python3 beadbay.py inventory add 'Red' --count 100
   python3 beadbay.py inventory list
   ```

## Where your data lives

`~/.beadbay/store.json`, unless you pass the global `--store PATH` option (before or after
the command group). The file is created on first use, is plain readable JSON, and is
written atomically (temp file in the same directory, then `os.replace`) so an interrupted
run cannot truncate it.

## Uninstalling

```bash
python3 -m pip uninstall beadbay
rm -rf ~/.beadbay
```

Deleting `~/.beadbay/store.json` loses your inventory and pattern progress — export it by
copying the file if you care about it.
