# snap-sleep-decoder

A small, dependency-free **Python decoder for Snap Diagnostics sleep-study
recording files** — the `snap.br1` / `snap.bs1` channel streams — plus a
clean-room spec of that format ([`FORMAT.md`](FORMAT.md)).

If you have your exported Snap recording files, this turns them into the
**Airflow, SpO2, HR, and Effort** channels as numbers or CSV, without the
vendor's software.

> Not affiliated with Snap Diagnostics, Beacon Biosignals, Wellue, or Viatom.
> Not medical software. No personal health data is included in this repository.

## What it does

- Reads a `snap.br1` + `snap.bs1` pair and decodes four channels:
  **Airflow**, **SpO2 (%)**, **HR (BPM)**, **Effort**.
- Signed 16-bit little-endian samples; each point is the mean of 4 samples;
  `127` is the missing-data sentinel; 210 points/minute. Details in
  [`FORMAT.md`](FORMAT.md).
- Outputs per-channel stats or a tidy CSV (one row per minute).

## Quick start

Pure Python standard library — no dependencies. Run isolated with `-I`:

```bash
# prove it works on synthetic data
python3 -I snap_decode.py selftest

# write a synthetic test pair, then summarize it
python3 -I snap_decode.py synth ./sample
python3 -I snap_decode.py summary ./sample/snap.br1 ./sample/snap.bs1

# decode a real pair to CSV (writes outside this repo by design)
python3 -I snap_decode.py csv snap.br1 snap.bs1 /path/outside/repo/out.csv
```

## Status & caveat

The format was recovered **clean-room** from Snap's publicly served Java "Data
Viewer" — no vendor code is reproduced or redistributed here. It reflects the
viewer's **preview** format and is validated on synthetic data; it is **not yet
validated against a real, current recording file**. Treat it as a solid starting
point, and please open an issue/PR if you can confirm or correct it against a
real file.

## Scope

This decodes **already-exported files**. It does not communicate with the
recorder hardware — getting files off the device is a separate vendor tool and
is out of scope here.

## Files

```
snap_decode.py   the decoder (start here)
FORMAT.md        clean-room spec of the Snap recording format
LICENSE          MIT
```

## For the OSCAR / ApneaBoard community

If you found this from **OSCAR** or **ApneaBoard**: this is a starting point for
reading **Snap Diagnostics** home sleep apnea test (HSAT) recordings without the
vendor software. The format is in [`FORMAT.md`](FORMAT.md); the decoder emits
per-minute CSV you can chart. It still needs validation against a real exported
file — **if you have Snap recordings, please try it and open an issue or PR** with
what matches or doesn't.

_Keywords: Snap Diagnostics, SAM, Model 9-10000, home sleep apnea test, HSAT,
SpO2, pulse oximetry, respiratory effort, airflow, sleep study, OSCAR,
ApneaBoard, snap.br1, snap.bs1._

## License

MIT — see [LICENSE](LICENSE). Use freely; keep the copyright notice.
