#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
snap_decode.py — decode a Snap recording's preview channel streams.

Clean-room implementation of the format documented in FORMAT.md,
derived independently from observable behaviour of Snap's public Data Viewer.
No third-party code is used or included.

What it decodes
    snap.br1 -> channel 0 = Airflow, channel 1 = SpO2 (%)
    snap.bs1 -> channel 2 = HR (BPM), channel 3 = Effort
    Samples are signed 16-bit little-endian. Each output point is the mean of
    4 consecutive samples (integer division, matching the viewer). Within each
    file the stream is interleaved in blocks of two channels, 5 points each:
        [chA: 5 points x 4 samples][chB: 5 points x 4 samples] ...
    An averaged value of 127 is the missing/invalid sentinel. The time base is
    210 points per minute.

PHI note
    .br1/.bs1 and any decoded output are PHI. This tool (code) lives in the
    repo; it refuses to write decoded output inside the repo. Point real output
    at a directory outside this repository. The self-test uses only synthetic data.

Usage
    python3 -I snap_decode.py selftest
    python3 -I snap_decode.py synth  <outdir>          # make a test bundle
    python3 -I snap_decode.py summary <br1> <bs1>
    python3 -I snap_decode.py csv <br1> <bs1> <out.csv>
"""

import argparse
import os
import struct
import sys

POINTS_PER_MINUTE = 210.0      # viewer "divisor"
SAMPLES_PER_POINT = 4          # averaged per output point
POINTS_PER_BLOCK = 5           # per channel, per interleave block
SENTINEL = 127                 # averaged value meaning "missing/invalid"
CHANNELS = ("Airflow", "SpO2", "HR", "Effort")   # 0,1 in br1; 2,3 in bs1


def _le_int16(raw):
    """Bytes -> list of signed 16-bit little-endian samples (trailing odd byte ignored)."""
    n = len(raw) // 2
    return list(struct.unpack("<%dh" % n, raw[:n * 2]))


def deinterleave(samples):
    """Decode one file's samples into its two channels' averaged points.

    Returns (chA_points, chB_points). Each point is the integer mean of 4
    consecutive samples. Only whole 40-sample blocks are decoded (the viewer
    stops at the first short read); a trailing partial block is ignored.
    """
    block = SAMPLES_PER_POINT * POINTS_PER_BLOCK   # 20 samples per channel
    full = block * 2                               # 40 samples per block
    a, b = [], []
    for off in range(0, len(samples) - full + 1, full):
        blk = samples[off:off + full]
        for p in range(POINTS_PER_BLOCK):
            s = blk[p * 4:p * 4 + 4]
            a.append(sum(s) // 4)
        for p in range(POINTS_PER_BLOCK):
            s = blk[block + p * 4:block + p * 4 + 4]
            b.append(sum(s) // 4)
    return a, b


def decode_bundle(br1_bytes, bs1_bytes):
    """Decode both files into a dict of channel-name -> list of points."""
    airflow, spo2 = deinterleave(_le_int16(br1_bytes))
    hr, effort = deinterleave(_le_int16(bs1_bytes))
    return {"Airflow": airflow, "SpO2": spo2, "HR": hr, "Effort": effort}


def minutes_for(index):
    return index / POINTS_PER_MINUTE


def channel_stats(points):
    """min/max/mean over valid points (excluding the 127 sentinel), and counts."""
    valid = [v for v in points if v != SENTINEL]
    n = len(points)
    if not valid:
        return {"points": n, "valid": 0, "missing": n, "min": None,
                "max": None, "mean": None}
    return {
        "points": n,
        "valid": len(valid),
        "missing": n - len(valid),
        "min": min(valid),
        "max": max(valid),
        "mean": round(sum(valid) / len(valid), 2),
    }


# --------------------------------------------------------------------------
def _refuse_in_repo(path):
    repo = os.path.dirname(os.path.abspath(__file__))
    if os.path.abspath(path).startswith(repo + os.sep):
        sys.exit("refusing to write decoded data inside the code repo: %s\n"
                 "write under a directory outside this repository instead." % path)


def _read(path):
    with open(path, "rb") as fh:
        return fh.read()


def make_synth(n_points=25):
    """Build a synthetic, PHI-free br1/bs1 pair with known values, for testing.

    Each output point is encoded as 4 identical samples so the averaged value
    equals the sample value exactly. Returns (br1_bytes, bs1_bytes, expected).
    """
    import math
    airflow = [int(100 * math.sin(i / 3.0)) for i in range(n_points)]
    spo2 = [96 for _ in range(n_points)]
    hr = [60 + (i % 5) for i in range(n_points)]
    effort = [int(50 * math.cos(i / 4.0)) for i in range(n_points)]
    spo2[3] = SENTINEL          # one missing point, to exercise the sentinel
    expected = {"Airflow": airflow, "SpO2": spo2, "HR": hr, "Effort": effort}

    def encode(chA, chB):
        block = SAMPLES_PER_POINT * POINTS_PER_BLOCK
        out = []
        whole = (len(chA) // POINTS_PER_BLOCK) * POINTS_PER_BLOCK
        for base in range(0, whole, POINTS_PER_BLOCK):
            for p in range(POINTS_PER_BLOCK):
                out += [chA[base + p]] * 4
            for p in range(POINTS_PER_BLOCK):
                out += [chB[base + p]] * 4
        return struct.pack("<%dh" % len(out), *out), whole

    br1, whole = encode(airflow, spo2)
    bs1, _ = encode(hr, effort)
    # only whole blocks survive a round-trip
    for k in expected:
        expected[k] = expected[k][:whole]
    return br1, bs1, expected


def selftest():
    br1, bs1, expected = make_synth(23)   # 23 -> 20 whole-block points
    got = decode_bundle(br1, bs1)
    for name in CHANNELS:
        assert got[name] == expected[name], (
            "channel %s mismatch:\n got %r\n exp %r" % (name, got[name], expected[name]))
    # sentinel handling
    st = channel_stats(got["SpO2"])
    assert st["missing"] == 1, st
    assert SENTINEL not in [got["SpO2"][i] for i in range(len(got["SpO2"]))
                            if got["SpO2"][i] != SENTINEL]
    assert st["min"] == 96 and st["max"] == 96, st
    # time base
    assert abs(minutes_for(210) - 1.0) < 1e-9
    # odd trailing byte and partial block are ignored, not crash
    assert decode_bundle(br1 + b"\x01", bs1[:-7]) is not None
    # empty input
    assert decode_bundle(b"", b"") == {"Airflow": [], "SpO2": [], "HR": [], "Effort": []}
    print("selftest OK")
    return 0


def cmd_summary(br1, bs1):
    data = decode_bundle(_read(br1), _read(bs1))
    npts = max((len(v) for v in data.values()), default=0)
    print("duration: %.2f min (%d points/channel, %.0f points/min)"
          % (minutes_for(npts), npts, POINTS_PER_MINUTE))
    print("%-8s %7s %7s %7s %7s %8s" % ("channel", "points", "valid", "min", "max", "mean"))
    for name in CHANNELS:
        s = channel_stats(data[name])
        unit = {"SpO2": "%", "HR": "BPM"}.get(name, "")
        print("%-8s %7d %7d %7s %7s %8s %s"
              % (name, s["points"], s["valid"], s["min"], s["max"], s["mean"], unit))
    return 0


def cmd_csv(br1, bs1, out):
    _refuse_in_repo(out)
    import csv
    data = decode_bundle(_read(br1), _read(bs1))
    npts = max((len(v) for v in data.values()), default=0)
    with open(out, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["minute"] + list(CHANNELS))
        for i in range(npts):
            row = [round(minutes_for(i), 5)]
            for name in CHANNELS:
                v = data[name][i] if i < len(data[name]) else ""
                row.append("" if v == SENTINEL else v)
            w.writerow(row)
    print("wrote %d rows to %s" % (npts, out))
    return 0


def cmd_synth(outdir):
    os.makedirs(outdir, exist_ok=True)
    br1, bs1, _ = make_synth(25)
    with open(os.path.join(outdir, "snap.br1"), "wb") as fh:
        fh.write(br1)
    with open(os.path.join(outdir, "snap.bs1"), "wb") as fh:
        fh.write(bs1)
    print("wrote synthetic snap.br1 / snap.bs1 to %s" % outdir)
    return 0


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("selftest", help="offline tests on synthetic data")
    ps = sub.add_parser("synth", help="write a synthetic snap.br1/bs1 test pair")
    ps.add_argument("outdir")
    pm = sub.add_parser("summary", help="per-channel stats")
    pm.add_argument("br1"); pm.add_argument("bs1")
    pc = sub.add_parser("csv", help="decode to CSV (refused inside the repo)")
    pc.add_argument("br1"); pc.add_argument("bs1"); pc.add_argument("out")
    args = ap.parse_args(argv)
    if args.cmd == "selftest":
        return selftest()
    if args.cmd == "synth":
        return cmd_synth(args.outdir)
    if args.cmd == "summary":
        return cmd_summary(args.br1, args.bs1)
    if args.cmd == "csv":
        return cmd_csv(args.br1, args.bs1, args.out)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
