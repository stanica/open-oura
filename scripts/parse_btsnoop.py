#!/usr/bin/env python3
"""Extract BLE GATT traffic from an Android btsnoop_hci.log.

Captures the wire protocol without Frida: enable "Bluetooth HCI snoop log" in Developer Options, use
the ring, then pull /sdcard/.../btsnoop_hci.log (or grab it via a bug report). This script walks the
btsnoop records, decodes the HCI -> ACL -> L2CAP(ATT) layers, and prints every ATT write / notification
as `handle value(hex)` with a direction arrow. That stream is exactly the `[tag][len][payload]` frames
you then decode (see the event-stream reference).

Scope: assumes one ATT PDU per ACL packet (true at the default BLE MTU, which is what you want for
decoding anyway). It does NOT reassemble fragmented ACL. Nothing here is device-specific: btsnoop, HCI
H4, L2CAP, and ATT are public Bluetooth formats. Use --handle to filter to your ring's char once you
know it (from a `discoverServices` dump or the BLE reference); by default it prints all ATT data PDUs.

Usage:
  python scripts/parse_btsnoop.py btsnoop_hci.log
  python scripts/parse_btsnoop.py btsnoop_hci.log --handle 0x0012      # only that attribute handle
  python scripts/parse_btsnoop.py btsnoop_hci.log --min-len 3          # skip tiny/empty PDUs

Exit code: 0 = parsed, 2 = input/format error.
"""
import argparse
import struct
import sys

BTSNOOP_MAGIC = b"btsnoop\x00"
DATALINK_H4 = 1002              # HCI UART (H4): each packet is prefixed with a 1-byte HCI type
HCI_TYPE_ACL = 0x02
L2CAP_CID_ATT = 0x0004
# ATT opcodes that carry a (handle, value) pair worth seeing on the wire:
ATT_DATA_PDUS = {
    0x1B: "notify",      # Handle Value Notification (ring -> app)
    0x1D: "indicate",    # Handle Value Indication
    0x52: "write-cmd",   # Write Command (app -> ring)
    0x12: "write-req",   # Write Request (app -> ring)
    0x1E: "confirm",     # Handle Value Confirmation (no value)
}


def die(msg):
    """Print an error to stderr and exit 2 (distinct from argparse usage exit 2 and any 0/1 result)."""
    print(msg, file=sys.stderr)
    raise SystemExit(2)


def read_records(data):
    """Yield (flags, packet_bytes) from a btsnoop file body, after validating the header."""
    if data[:8] != BTSNOOP_MAGIC:
        die("error: not a btsnoop file (bad magic)")
    version, datalink = struct.unpack(">II", data[8:16])
    if version != 1:
        die(f"error: unsupported btsnoop version {version}")
    if datalink != DATALINK_H4:
        print(f"warning: datalink {datalink} != H4 (1002); parsing may be off", file=sys.stderr)
    off = 16
    rec_hdr = struct.Struct(">IIIIq")  # orig_len, incl_len, flags, drops, timestamp
    while off + rec_hdr.size <= len(data):
        _orig, incl, flags, _drops, _ts = rec_hdr.unpack_from(data, off)
        off += rec_hdr.size
        pkt = data[off:off + incl]
        off += incl
        if len(pkt) == incl:
            yield flags, pkt


def att_from_packet(pkt):
    """Return (att_opcode, handle, value) for an ATT data PDU in this H4 packet, else None."""
    if len(pkt) < 1 or pkt[0] != HCI_TYPE_ACL:
        return None
    acl = pkt[1:]
    if len(acl) < 4:
        return None
    # ACL header: [handle+flags u16][total_len u16], then L2CAP: [len u16][cid u16][payload]
    _h, acl_len = struct.unpack_from("<HH", acl, 0)
    l2cap = acl[4:4 + acl_len]
    if len(l2cap) < 4:
        return None
    _plen, cid = struct.unpack_from("<HH", l2cap, 0)
    if cid != L2CAP_CID_ATT:
        return None
    att = l2cap[4:]
    if len(att) < 3:
        return None
    op = att[0]
    if op not in ATT_DATA_PDUS or op == 0x1E:
        return None
    handle = struct.unpack_from("<H", att, 1)[0]
    return op, handle, att[3:]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("logfile", help="btsnoop_hci.log path")
    ap.add_argument("--handle", help="only show this attribute handle, e.g. 0x0012")
    ap.add_argument("--min-len", type=int, default=1, help="skip PDUs with value shorter than this")
    args = ap.parse_args()

    want = int(args.handle, 0) if args.handle else None
    try:
        data = open(args.logfile, "rb").read()
    except OSError as e:
        die(f"error: cannot read {args.logfile}: {e}")

    shown = 0
    for flags, pkt in read_records(data):
        parsed = att_from_packet(pkt)
        if not parsed:
            continue
        op, handle, value = parsed
        if want is not None and handle != want:
            continue
        if len(value) < args.min_len:
            continue
        # btsnoop record flag bit0: 0 = host->controller (app->ring), 1 = controller->host (ring->app)
        arrow = "ring->app" if (flags & 1) else "app->ring"
        print(f"{arrow}  h={handle:#06x}  {ATT_DATA_PDUS[op]:9}  {value.hex()}")
        shown += 1

    print(f"\n{shown} ATT data PDU(s) shown.", file=sys.stderr)
    if shown == 0:
        print("hint: try without --handle, or confirm HCI snoop was enabled during capture.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
