# Snap recording format — findings

What we have derived about Snap's proprietary recording format and its
analysis model. **Source of these findings:** static inspection (class names,
string constants, method names) of Snap's publicly served Java "Data Viewer"
(`viewer.jar`, fetched without login from `https://snapdiagnostics.org/viewer.jar`;
SHA-256 `fca5f9f1…`, 66 351 bytes). That archive is Snap's proprietary code
and is kept **outside this repository**; only our own
independently-expressed findings live here. No decompiled source is copied in,
and no PHI/serial appears here. Byte-level offsets are marked PENDING until a
clean-room read of the parser confirms them.

This viewer is a **preview** tool — by its own text it shows "the first 5
minutes of each hour" of "the last data uploaded from your model 7 Snap
recorder." So it reflects an older model's uploaded preview, not necessarily
the SAM 9-10000's full on-device layout. Treat it as strong evidence for the
*family* format, to be confirmed against real SAM data.

## File set (the recording is a bundle of files)

The viewer reads a set of files from a working dir (it unpacks to a
`snapscratch/` dir under the system temp dir):

| File | Apparent content |
|---|---|
| `snap.br1` | a signal channel stream (16-bit samples) |
| `snap.bs1` | a signal channel stream (16-bit samples) |
| `snap.ser` | recorder serial number (shown next to the name) |
| `snap.dte` | date/time of collection (start of data collection) |
| `pt_info.dat` | patient info |

(The exact mapping of `br1`/`bs1` to specific channels is PENDING; names
suggest breathing-related streams.)

## Channels and units (as charted)

Four channels are plotted against "Elapsed time in minutes":

| Channel | Unit label |
|---|---|
| Airflow | (arbitrary) |
| SpO2 | % |
| HR | BPM |
| Effort | (arbitrary) |

(Compare the FDA-stated logged channels: airflow, effort, SpO2, pulse,
position, audio. The viewer preview charts four of these; position and audio
are not shown in this preview.)

## Binary layout of the preview streams (confirmed from the decoder)

The two binary files each carry **two** of the four channels, interleaved in
fixed-size blocks. The decoder reads them like this:

- **`snap.br1`** holds channel 0 = **Airflow** and channel 1 = **SpO2**.
- **`snap.bs1`** holds channel 2 = **HR** and channel 3 = **Effort**.
- Samples are **signed 16-bit little-endian** (the code reads a big-endian
  `short` then byte-swaps it, so on disk the low byte comes first).
- Each **displayed point is the mean of 4 consecutive 16-bit samples**, so the
  stream is 4× oversampled relative to the plotted series.
- The value **127 is a missing/invalid sentinel** — such points are plotted
  but excluded from statistics.
- **Interleave pattern**, repeated to end of file, per file:
  `[channel A: 5 points] [channel B: 5 points]`, where each point is 4×int16.
  So one block = 5 points × 4 samples × 2 channels = 40 int16 = **80 bytes**
  per file per block; `br1` and `bs1` advance in lockstep.
- **Time base:** the x-axis is minutes and advances by `1/divisor` per point
  with **`divisor = 210.0`**, i.e. **210 points per minute** (~3.5 Hz after the
  4-sample averaging). The preview retains the first 5 minutes of each hour
  (≈1050 points/channel/hour).
- **Display ranges** (hard-coded, informative for units): SpO2 **50–105 %**,
  HR **25–150 BPM**; Airflow and Effort are auto-scaled to mean ± 4.5·σ.

## Metadata files (confirmed)

- `snap.ser` — recorder serial number, as text.
- `snap.dte` — collection date/time, as text.
- `pt_info.dat` — patient info; the viewer reads the **name from a 16-character
  field at byte offset 2** (`name.substring(2, 18)`). (This file is PHI —
  never store a real one in this repo.)
- `check()` computes `len = snap.br1.length / 16` purely for a progress bar.

### Caveats

This is the **preview** decoder from an older ("model 7") viewer: the
4-sample averaging, the 5-min/hour decimation, and the 210-points/minute base
are *viewer/preview* conventions, not necessarily the SAM's full on-device
layout. What is solid and likely to carry over: little-endian int16 channel
streams, the 4-channel set with these units, the 127 sentinel, and the
channel grouping. Confirm against real SAM data if it is ever obtained.

## Analysis / scoring model (from the event-annotation class)

The viewer's annotation layer recognises these event types:

- **Apnea**
- **Central Apnea**
- **Hypopnea**
- **Desaturation**
- **Snore**

Supporting quantities it computes: event duration in seconds, minimum SpO2
(with an "use end points for min O2" option), desaturation detection, a
per-page and total event count, and a total wake-time-in-minutes figure.
Durations are handled in minutes-and-seconds. This matches standard HSAT
scoring (apnea / hypopnea / ODI).

## Scope

This describes the *file* format for already-exported Snap recordings — what
`snap_decode.py` reads. It does **not** cover retrieving files from the recorder
hardware; that is a separate vendor tool and is out of scope here.
