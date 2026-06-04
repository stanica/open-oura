#!/usr/bin/env python3
"""Inspect a dumped TorchScript model (.pt) to navigate its embedded source.

A TorchScript `.pt` is a ZIP archive. Its real value for reverse engineering is `code/__torch__/*.py`,
which holds the **readable** feature-engineering source (the model graph) -- so you transliterate Python
rather than reverse assembly. This script lists the archive, surfaces those code modules, and tries to
print the `forward` signature so you can see the input contract at a glance.

It operates on YOUR OWN dump and prints structure only. It does not extract or redistribute weights;
keep the .pt itself local and out of any repo.

Usage:
  python scripts/inspect_pt.py model.pt                # overview: members + code modules
  python scripts/inspect_pt.py model.pt --cat forward  # print code files whose name matches a substring

Exit code: 0 = ok, 2 = input error.
"""
import argparse
import sys
import zipfile


def die(msg):
    """Print an error to stderr and exit 2 (distinct from argparse usage exit 2 and any 0/1 result)."""
    print(msg, file=sys.stderr)
    raise SystemExit(2)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pt", help="path to a TorchScript .pt (a ZIP)")
    ap.add_argument("--cat", help="print code/*.py files whose path contains this substring")
    args = ap.parse_args()

    try:
        zf = zipfile.ZipFile(args.pt)
    except (OSError, zipfile.BadZipFile) as e:
        die(f"error: not a readable zip ({e}). A TorchScript .pt should be a ZIP - is this the "
                 f"decrypted model, not the .pt.enc?")

    with zf:
        names = zf.namelist()
        code = [n for n in names if "/code/" in n and n.endswith(".py")]
        data_files = [n for n in names if "/data" in n or n.endswith(".pkl")]

        print(f"{args.pt}: {len(names)} members")
        print(f"  code modules (readable source): {len(code)}")
        print(f"  data/weight members:            {len(data_files)}")

        if args.cat:
            hits = [n for n in code if args.cat in n]
            if not hits:
                print(f"\nno code module path contains {args.cat!r}. Available:")
                for n in code:
                    print(f"  {n}")
                return 0
            for n in hits:
                print(f"\n===== {n} =====")
                sys.stdout.write(zf.read(n).decode("utf-8", "replace"))
            return 0

        print("\ncode modules:")
        for n in code:
            print(f"  {n}")
        # Surface forward signatures so the input contract is visible without --cat.
        print("\nforward() signatures found:")
        found = False
        for n in code:
            for line in zf.read(n).decode("utf-8", "replace").splitlines():
                s = line.strip()
                if s.startswith("def forward"):
                    print(f"  {n}: {s}")
                    found = True
        if not found:
            print("  (none matched 'def forward'; use --cat to print a module)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
