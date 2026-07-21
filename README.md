# PLC Diagnostic Agent

A command-line diagnostic tool for CompactLogix-based PLC systems (developed
against a CompactLogix L18ER driving a 1734-OE2C analog output module and a
WEG CFW500 variable-frequency drive). It talks to the controller directly
over EtherNet/IP using [pylogix](https://github.com/dmroeder/pylogix) — no
Studio 5000 automation, screen scraping, or RSLinx required for data
collection.

## What it does

`plc_diagnostic.py` connects to a controller and can:

- **Identify** the controller (product name, vendor, serial number, firmware
  revision).
- **Scan** the local/POINT I/O rack slot-by-slot and build a module
  inventory, auto-flagging a 1734-OE2C if one is present.
- **Upload the tag list** and auto-categorize tag names into likely
  OE2C/analog-output tags and likely HMI speed-command tags, by keyword
  pattern.
- **Read live tag values** for a set of tags.
- **Monitor** a set of tags at a fixed interval for a fixed duration, useful
  for watching how an output responds when an HMI setpoint changes.
- **Diagnose** a specific HMI-speed-command vs. analog-output tag pair
  against a small set of known failure signatures (output stuck at zero,
  output pinned near full-scale while the command is low, etc.) and report
  a named case with a plain-English explanation.
- **Save a JSON report** of everything it found for later review.

It is read-only. Nothing in this tool writes to a controller, changes a
module configuration, or downloads a program.

## Install

Requires Python 3.9+.

```bash
pip install -r requirements.txt
```

This pins and installs [pylogix](https://pypi.org/project/pylogix/), the
only runtime dependency. pylogix is pure Python — no compiled extensions or
vendor SDK required.

If you'd rather install it directly instead of via `requirements.txt`:

```bash
pip install pylogix
```

## Usage

```
python plc_diagnostic.py --ip <controller-ip> [--slot N] [--scan] [--diagnose] [--monitor]
                          [--ao-tag TAG] [--hmi-tag TAG] [--tags TAG [TAG ...]]
                          [--monitor-duration SECONDS] [--report FILE]
```

| Flag | Purpose |
|---|---|
| `--ip` | Controller IP address (required) |
| `--slot` | Processor slot in the chassis (default `0`) |
| `--scan` | Scan I/O modules and upload the tag list |
| `--diagnose` | Run the diagnosis against `--ao-tag` / `--hmi-tag` |
| `--monitor` | Continuously read tags at an interval |
| `--ao-tag` | The analog-output tag to diagnose/monitor (e.g. `Local:3:O.Ch0Data`) |
| `--hmi-tag` | The HMI speed-command tag to diagnose/monitor |
| `--tags` | Extra tags to read alongside `--ao-tag`/`--hmi-tag` |
| `--monitor-duration` | How long to monitor, in seconds (default `30`) |
| `--report` | Where to write the JSON report (default `diagnostic_report.json`) |

### Example

Scan a controller first to find candidate tags, then run a diagnosis once
you know which tags to compare:

```bash
python plc_diagnostic.py --ip 192.168.1.10 --scan
python plc_diagnostic.py --ip 192.168.1.10 --diagnose --ao-tag "Local:3:O.Ch0Data" --hmi-tag "HMI_Speed_SP"
```

### Sample output

```
============================================================
  CONNECTING TO 192.168.1.10
============================================================

  [PASS] Connected to: 1769-L18ER-BB1B
         Vendor:  Rockwell Automation
         Serial:  00ABCDEF
         Rev:     33.11

============================================================
  DIAGNOSTIC ANALYSIS
============================================================

  HMI Speed Command (HMI_Speed_SP): 30.0
  OE2C Output Value (Local:3:O.Ch0Data): 32767

  DIAGNOSIS: CASE_C_SCALING
  OE2C output is at or near maximum while HMI commands a low percentage.
  The scaling math in ladder logic is wrong — the HMI value is being
  written as a near-full-scale raw count. Inspect the SCP/MUL/MOV
  instruction in Studio 5000.

  [SAVED] Report written to diagnostic_report.json
```

Reports land in `reports/` by default when you point `--report` there; see
`.gitignore` — that directory is intentionally excluded from version control
because a report can contain live tag values pulled from whatever real PLC
network the tool was run against.

## Other docs in this repo

- **LIMITATIONS.md** and **SKILL.md** are written for an AI agent operating
  this tool alongside Studio 5000 screen automation (a separate, secondary
  layer not implemented in `plc_diagnostic.py` itself). They document what
  that combined agent workflow can and cannot do, its fragility points, and
  its safety rules. Read them if you're building or driving an agent around
  this tool — they aren't necessary just to run the CLI by hand.

## Tests

```bash
pip install pytest
python -m pytest tests/
```

The test suite covers the pure diagnosis and categorization logic (tag-name
pattern matching, the diagnosis-case decision table, module-scan detection,
report serialization) with the pylogix connection mocked out. It does not
require a real controller. See `tests/` for details.

## License

MIT — see [LICENSE](LICENSE).
