#!/usr/bin/env python3
"""Diff your reimplementation's output against captured golden vectors (the validate-before-port loop).

The discipline that saves the most time: capture the real model's inputs + outputs once, reproduce them
exactly on PC, and only then port to your target language. This harness does the comparison half. Point
it at two JSON files with the same shape; it reports element-wise max/mean absolute difference per key
and an overall PASS/FAIL against a tolerance.

JSON shape (both files): a flat object of named numeric arrays (nesting is flattened with dotted keys),
e.g.  {"stages": [1,1,2,...], "features": [[...],[...]], "ref_ts": 1696000000000}

Usage:
  python scripts/diff_golden.py golden.json mine.json
  python scripts/diff_golden.py golden.json mine.json --tol 1e-4 --key stages

Exit code: 0 = all compared keys within tolerance, 1 = a key exceeded tolerance, 2 = input error.
"""
import argparse
import json
import math
import sys


def die(msg):
    """Print an error to stderr and exit 2 (distinct from argparse usage exit 2 and any 0/1 result)."""
    print(msg, file=sys.stderr)
    raise SystemExit(2)


def flatten(obj, prefix=""):
    """Flatten nested dicts/lists of numbers into {dotted_key: [floats]}."""
    out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.update(flatten(v, f"{prefix}.{k}" if prefix else str(k)))
    elif isinstance(obj, (list, tuple)):
        nums, nested = [], False
        for i, v in enumerate(obj):
            if isinstance(v, (list, tuple, dict)):
                nested = True
                out.update(flatten(v, f"{prefix}[{i}]"))
            elif isinstance(v, bool):
                nums.append(float(v))
            elif isinstance(v, (int, float)):
                nums.append(float(v))
        if nums and not nested:
            out[prefix] = nums
    elif isinstance(obj, (int, float)) and not isinstance(obj, bool):
        out[prefix] = [float(obj)]
    return out


def load(path):
    try:
        return flatten(json.load(open(path, encoding="utf-8")))
    except OSError as e:
        die(f"error: cannot read {path}: {e}")
    except json.JSONDecodeError as e:
        die(f"error: {path} is not valid JSON: {e}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("golden", help="reference JSON (the captured truth)")
    ap.add_argument("mine", help="your reimplementation's JSON output")
    ap.add_argument("--tol", type=float, default=1e-4, help="max allowed abs diff (default 1e-4)")
    ap.add_argument("--key", action="append", help="only compare these keys (repeatable)")
    args = ap.parse_args()

    g, m = load(args.golden), load(args.mine)
    keys = sorted(set(g) & set(m))
    if args.key:
        keys = [k for k in keys if k in args.key]
    only_g, only_m = sorted(set(g) - set(m)), sorted(set(m) - set(g))
    if only_g:
        print(f"warning: in golden but not yours: {only_g}", file=sys.stderr)
    if only_m:
        print(f"warning: in yours but not golden: {only_m}", file=sys.stderr)
    if not keys:
        die("error: no common numeric keys to compare")

    worst = 0.0
    failed = False
    print(f"{'key':28} {'n':>6} {'max|d|':>12} {'mean|d|':>12}  result")
    for k in keys:
        a, b = g[k], m[k]
        n = min(len(a), len(b))
        if len(a) != len(b):
            print(f"{k:28} {n:6} {'-':>12} {'-':>12}  LENGTH MISMATCH ({len(a)} vs {len(b)})")
            failed = True
            continue
        diffs = [abs(x - y) for x, y in zip(a, b)]
        mx = max(diffs) if diffs else 0.0
        mean = sum(diffs) / len(diffs) if diffs else 0.0
        worst = max(worst, mx)
        ok = mx <= args.tol or (math.isnan(mx) is False and mx <= args.tol)
        if not ok:
            failed = True
        print(f"{k:28} {n:6} {mx:12.3e} {mean:12.3e}  {'PASS' if ok else 'FAIL'}")

    print(f"\nworst max|d| across compared keys: {worst:.3e}  (tol {args.tol:.0e})")
    print("RESULT: " + ("FAIL - see keys above" if failed else "PASS - reimplementation matches golden"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
