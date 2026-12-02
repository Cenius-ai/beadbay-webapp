# BeadBay — complete Full-stack app command-line tool example app

This repository contains the complete source for **BeadBay**, an open-source command-line tool built with Full-stack app. BeadBay is a small, single-file Python CLI for seed-bead crafters: it keeps a bead color inventory with counts, tracks how many rows of a pattern are done, and estimates the thread length a bead count will need. Everything BeadBay needs to run is here — code, seed data, install scripts. Apache-2.0-licensed — use BeadBay commercially, self-host it, or [remix BeadBay on cenius.ai](https://cenius.ai/marketplace/p/beadbay?ref=gh&utm_campaign=beadbay-webapp) to make it yours.


[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE) ![Stack](https://img.shields.io/badge/Stack-Full--stack%20app-3b82f6) [![Built with cenius.ai](https://img.shields.io/badge/Built%20with-cenius.ai-8b5cf6)](https://cenius.ai)

[![Open in cenius.ai](https://img.shields.io/badge/▶%20Open%20%26%20edit%20in-cenius.ai-8b5cf6?style=for-the-badge)](https://cenius.ai/marketplace/p/beadbay?ref=gh&utm_campaign=beadbay-webapp)

> **▶ [Open & edit in cenius.ai](https://cenius.ai/marketplace/p/beadbay?ref=gh&utm_campaign=beadbay-webapp)** — one click to an editable workspace: describe changes in plain English, get an instant preview, one-click deploy and host. Modifications made on the platform come with full rebrand & relicense rights.

_Local clone? See [Quick start](#quick-start) below. cenius.ai is the zero-setup path._

## Demo

![BeadBay demo — command-line tool built with Full-stack app](.github/media/hero.gif)

📽 **[Watch the walkthrough](https://cenius.ai/marketplace/p/beadbay?ref=gh&utm_campaign=beadbay-webapp)** — plays on cenius.ai · [MP4 file](.github/media/demo.mp4)

## Screenshots

<img src=".github/media/shot-1.png" width="32%" alt="BeadBay command-line tool screenshot 1"/> <img src=".github/media/shot-2.png" width="32%" alt="BeadBay command-line tool screenshot 2"/>

## Features

- Bead color inventory
- Pattern row progress marker
- Thread length estimator

## Architecture

Open the repo and you'll find a complete Full-stack app application (25 files). Top-level layout: `demo/`, `tests/`. The setup script (`install.sh`) installs runtime dependencies and loads a starter dataset so the app is immediately usable. See [`INSTALL.md`](INSTALL.md) for complete setup instructions.

## Quick start

```bash
./install.sh   # installs dependencies + seeds demo data
```

See [`INSTALL.md`](INSTALL.md) for full setup and usage instructions.

## Usage guide

Every command has the shape `python3 beadbay.py [--store PATH] <group> <command> [options]`.
`--help` works at every level, results go to stdout, and a failure is exactly one line on
stderr with a non-zero exit code.

Set `B=$PWD/beadbay.py` once if you like shorter commands; the examples below spell it out.

### 1. Seed bead inventory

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

_Full guide: [`USAGE.md`](USAGE.md)_

## FAQ

### What's the quickest way to self-host BeadBay?

Clone this repository and run `./install.sh`, then start the app as described in [`INSTALL.md`](INSTALL.md). BeadBay is fully self-hostable — no external services are required to try it.

### How can I customize BeadBay without editing code?

Non-developers can use [cenius.ai](https://cenius.ai/marketplace/p/beadbay?ref=gh&utm_campaign=beadbay-webapp) to make changes. Describe your goal in everyday language and the platform delivers an updated, ready-to-run project — zero coding on your part.

### What is BeadBay built with?

Full-stack app. The full source in this repository is exactly what the app runs. Highlights include pattern row progress marker.

### Can I use BeadBay in a commercial project?

It is. Apache-2.0 licensing means you can build a product on it, sell it, or use it inside a company with no fees. Details: [LICENSE](LICENSE).

### Can I remove the BeadBay name and use my own?

Rebranding is straightforward under the MIT license — change what you want in the source. Or [open it on cenius.ai](https://cenius.ai/marketplace/p/beadbay?ref=gh&utm_campaign=beadbay-webapp): the platform handles the changes and grants full rebrand rights on the result.

## License & rebranding

Released under the [Apache License 2.0](LICENSE) (© 2026 Cenius AI) — free for personal and commercial use. The Cenius name/logo are trademarks (see NOTICE).

**Need a customized version?** [Remix this app on cenius.ai](https://cenius.ai/marketplace/p/beadbay?ref=gh&utm_campaign=beadbay-webapp) — modifications made on the platform come with **full rebrand & relicense rights** over your derivative.

## Built with cenius.ai

This entire application — code, design, seeded demo data — was generated on **[cenius.ai](https://cenius.ai)** from a plain-English description.

- 🚀 [Build your own app on cenius.ai](https://cenius.ai)
- 🎛️ [Remix BeadBay on the marketplace](https://cenius.ai/marketplace/p/beadbay?ref=gh&utm_campaign=beadbay-webapp) — open it in a workspace, prompt for changes, and ship your own version.

More open-source apps: [the Cenius-ai catalog](https://github.com/Cenius-ai) · [showcase index](https://github.com/Cenius-ai/showcase)
