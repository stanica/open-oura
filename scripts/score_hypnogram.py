#!/usr/bin/env python3
"""Score your sleep hypnogram against a captured Oura hypnogram (the Phase 7 feedback loop).

Reads two per-30s-epoch hypnograms, finds the best whole-night alignment offset, then reports epoch
agreement, a confusion matrix, and per-stage minutes. Use it as a validator: run -> see where you
disagree with Oura -> fix the pipeline -> re-run.

Stage codes (the common sleep-staging convention): 1=DEEP 2=LIGHT 3=REM 4=AWAKE. Each epoch
is 30 s. Any integers are accepted; 1-4 are labelled, others shown as their number.

Input file format (either works):
  - a run of digits, e.g.  "1122233344..."   (one digit per epoch; only valid for codes 0-9)
  - whitespace/comma-separated integers, e.g.  "1 1 2 2 3 ..."

Usage:  python scripts/score_hypnogram.py ours.txt oura.txt
        python scripts/score_hypnogram.py ours.txt oura.txt --max-offset 60

Exit code: 0 = scored, 2 = input error.
"""
import argparse
import sys

EPOCH_MIN = 0.5                       # 30 s per epoch
AWAKE = 4                             # stage code for AWAKE (used for sleep/wake alignment)
STAGE_NAMES = {1: "DEEP", 2: "LIGHT", 3: "REM", 4: "AWAKE"}
DEFAULT_MAX_OFFSET = 40               # search +/- this many epochs (=20 min) for best alignment


def die(msg):
    """Print an error to stderr and exit 2 (distinct from argparse usage exit 2 and any 0/1 result)."""
    print(msg, file=sys.stderr)
    raise SystemExit(2)


def load(path):
    """Parse a hypnogram file into a list[int]. Accepts a digit string or separated ints."""
    try:
        raw = open(path, encoding="utf-8").read().strip()
    except OSError as e:
        die(f"error: cannot read {path}: {e}")
    if not raw:
        die(f"error: {path} is empty")
    # Separated integers if there's any whitespace or comma; otherwise treat as a digit string.
    if any(c.isspace() or c == "," for c in raw):
        toks = raw.replace(",", " ").split()
    else:
        toks = list(raw)
    try:
        return [int(t) for t in toks]
    except ValueError:
        die(f"error: {path} contains a non-integer token")


def best_offset(a, b, max_offset):
    """Offset (applied to b) that maximizes sleep/wake agreement on the overlap. Sleep = stage != AWAKE."""
    sa = [s != AWAKE for s in a]
    sb = [s != AWAKE for s in b]
    best_off, best_key = 0, None
    for off in range(-max_offset, max_offset + 1):
        agree = total = 0
        for i in range(len(a)):
            j = i + off
            if 0 <= j < len(b):
                total += 1
                if sa[i] == sb[j]:
                    agree += 1
        if not total:
            continue
        # Maximize the NUMBER of sleep/wake matches (classic cross-correlation), tie-break toward
        # offset 0 -- so a small high-ratio tail can't beat the true full-overlap alignment.
        key = (agree, -abs(off))
        if best_key is None or key > best_key:
            best_off, best_key = off, key
    return best_off


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ours", help="your hypnogram file")
    ap.add_argument("oura", help="captured Oura hypnogram file")
    ap.add_argument("--max-offset", type=int, default=DEFAULT_MAX_OFFSET,
                    help=f"alignment search range in epochs (default {DEFAULT_MAX_OFFSET})")
    args = ap.parse_args()

    ours, oura = load(args.ours), load(args.oura)
    print(f"ours: {len(ours)} epochs ({len(ours) * EPOCH_MIN:.0f} min)   "
          f"oura: {len(oura)} epochs ({len(oura) * EPOCH_MIN:.0f} min)")

    off = best_offset(ours, oura, args.max_offset)
    print(f"best alignment offset: {off:+d} epochs ({off * EPOCH_MIN:+.1f} min)")

    # Build aligned pairs over the overlap.
    pairs = [(ours[i], oura[i + off]) for i in range(len(ours)) if 0 <= i + off < len(oura)]
    if not pairs:
        die("error: no overlap after alignment - check the inputs")

    agree = sum(o == u for o, u in pairs)
    print(f"overlap: {len(pairs)} epochs   epoch agreement: {agree / len(pairs) * 100:.1f}% "
          f"({agree}/{len(pairs)})")

    stages = sorted({s for p in pairs for s in p})
    label = lambda s: STAGE_NAMES.get(s, str(s))

    # Per-stage minutes on the overlap.
    print("\nper-stage minutes (overlap):")
    print(f"  {'stage':6} {'ours':>7} {'oura':>7}")
    for s in stages:
        om = sum(1 for u, _ in pairs if u == s) * EPOCH_MIN
        am = sum(1 for _, o in pairs if o == s) * EPOCH_MIN
        print(f"  {label(s):6} {om:7.1f} {am:7.1f}")

    # Confusion matrix: rows = ours, cols = oura.
    print("\nconfusion matrix (rows=ours, cols=oura):")
    header = "ours\\oura".ljust(10) + "".join(f"{label(s):>7}" for s in stages)
    print("  " + header)
    for u in stages:
        row = f"{label(u):10}" + "".join(
            f"{sum(1 for uu, oo in pairs if uu == u and oo == s):7d}" for s in stages)
        print("  " + row)
    return 0


if __name__ == "__main__":
    sys.exit(main())
