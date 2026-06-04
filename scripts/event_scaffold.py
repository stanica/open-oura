#!/usr/bin/env python3
"""Framing scaffold for the ring's history event stream + sanity validators.

This gives you the boring boilerplate for free (splitting the byte stream into frames and dispatching
by tag) and a set of physiological range checks, so you get a fast first signal that your framing is
right. The actual per-tag bit-decode is intentionally left as stubs (NotImplementedError) -- that is
the reverse-engineering exercise, and it's where the device-specific logic lives. Read the Ghidra
`parse_api_<type>_event` function for a tag, implement the matching `decode_*` below, and re-run.

Frame format (a public observation about this stream, documented in the event-stream reference):
    [tag: 1 byte (>=0x41)][len: 1 byte][timestamp: u32 little-endian][payload: len-4 bytes]
The whole frame is `2 + len` bytes. Feed this script a hex dump of concatenated frames.

Usage:
  python scripts/event_scaffold.py --hex 4604ab12...     # inline hex
  python scripts/event_scaffold.py frames.hex            # file of hex (whitespace ok)

Exit code: 0 = parsed, 2 = input error.
"""
import argparse
import struct
import sys

# Tag names are interface facts (which byte means which record), documented in the reference. The
# DECODE LOGIC behind each is yours to write.
TAG_NAMES = {
    0x46: "TEMPERATURE", 0x49: "SLEEP_SUMMARY_1", 0x4C: "SLEEP_SUMMARY_2",
    0x58: "SLEEP_SUMMARY_4", 0x5A: "SLEEP_PHASE_DATA", 0x60: "IBI", 0x72: "SLEEP_ACM_PERIOD",
}

# Plausibility gates -- if your decode returns values outside these, the decode (or framing) is wrong.
RANGES = {
    "temp_c": (20.0, 45.0),     # skin temperature, Celsius
    "ibi_ms": (300, 2000),      # inter-beat interval, milliseconds
    "stage": (0, 3),            # hypnogram stage code
}


def die(msg):
    """Print an error to stderr and exit 2 (distinct from argparse usage exit 2 and any 0/1 result)."""
    print(msg, file=sys.stderr)
    raise SystemExit(2)


def split_frames(buf):
    """Yield (tag, timestamp, payload) for each [tag][len][ts:u32][payload] frame. Raises on truncation."""
    i = 0
    while i < len(buf):
        if i + 2 > len(buf):
            raise ValueError(f"truncated header at offset {i}")
        tag, length = buf[i], buf[i + 1]
        end = i + 2 + length
        if end > len(buf):
            raise ValueError(f"frame at offset {i} claims len {length} but stream is too short")
        body = buf[i + 2:end]            # length covers [ts:u32][payload]
        if len(body) < 4:
            raise ValueError(f"frame at offset {i} too short for a u32 timestamp")
        ts = struct.unpack_from("<I", body, 0)[0]
        yield tag, ts, body[4:]
        i = end


# --- decode stubs: implement these from the Ghidra parsers, then the validators below will check them ---

def decode_temperature(payload):
    """0x46 -> skin temperature in Celsius (channel 0). HINT: the one plain int16 metric."""
    raise NotImplementedError("implement decode_temperature, then re-run to validate")


def decode_ibi(payload):
    """0x60 -> list of inter-beat intervals in ms (6 packed, delta-encoded beats)."""
    raise NotImplementedError("implement decode_ibi")


def decode_hypnogram(payload):
    """0x5A -> list of 30s stage codes (2 bits/period, 4/byte)."""
    raise NotImplementedError("implement decode_hypnogram")


DECODERS = {0x46: decode_temperature, 0x60: decode_ibi, 0x5A: decode_hypnogram}


def in_range(name, value):
    lo, hi = RANGES[name]
    return lo <= value <= hi


def validate(tag, result):
    """Return a short PASS/FAIL note for a decoded result, using the plausibility gates."""
    if tag == 0x46:
        ok = isinstance(result, (int, float)) and in_range("temp_c", result)
        return f"temp={result} -> {'PASS' if ok else 'FAIL (outside 20-45 C)'}"
    if tag == 0x60:
        vals = list(result)
        ok = vals and all(in_range("ibi_ms", v) for v in vals)
        return f"{len(vals)} IBIs {vals[:6]}... -> {'PASS' if ok else 'FAIL (outside 300-2000 ms)'}"
    if tag == 0x5A:
        vals = list(result)
        ok = vals and all(in_range("stage", v) for v in vals)
        return f"{len(vals)} stages -> {'PASS' if ok else 'FAIL (codes not 0-3)'}"
    return "decoded"


def load_hex(args):
    raw = args.hex if args.hex else (open(args.file, encoding="utf-8").read() if args.file else None)
    if raw is None:
        die("error: provide --hex <bytes> or a file argument")
    raw = "".join(raw.split())
    try:
        return bytes.fromhex(raw)
    except ValueError:
        die("error: input is not valid hex")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="?", help="file of hex frames")
    ap.add_argument("--hex", help="inline hex string of concatenated frames")
    args = ap.parse_args()

    buf = load_hex(args)
    try:
        frames = list(split_frames(buf))
    except ValueError as e:
        die(f"error: framing failed - {e}")

    print(f"{len(frames)} frame(s):")
    for tag, ts, payload in frames:
        name = TAG_NAMES.get(tag, f"0x{tag:02x}")
        line = f"  tag={tag:#04x} {name:16} ts={ts:<12} payload={payload.hex()}"
        dec = DECODERS.get(tag)
        if dec:
            try:
                line += "   " + validate(tag, dec(payload))
            except NotImplementedError as e:
                line += f"   [stub: {e}]"
            except Exception as e:                       # your decode raised -> surface it, don't crash
                line += f"   [decode error: {e}]"
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
