#!/usr/bin/env python3
"""Verify your Oura ring BLE auth implementation against a live capture.

The per-connection handshake is: ring sends a 15-byte nonce; the app replies
with AES-128/ECB/PKCS5Padding(nonce, authKey) in ENCRYPT mode. This script
recomputes that ciphertext locally and compares it to the one the official app actually sent. When it
prints MATCH, your key + crypto are proven correct end-to-end and you can self-authenticate.

PKCS5Padding == PKCS7 for a block cipher: a 15-byte nonce pads to one 16-byte block (pad byte 0x01),
so the ciphertext is exactly 16 bytes.

Inputs are all hex (no spaces / no 0x):
  --key    32 hex chars (16-byte auth key; the per-ring secret - keep it local)
  --nonce  30 hex chars (15-byte nonce from the GetAuthNonce response, bytes [3:18])
  --expect 32 hex chars (optional: the app's captured Authenticate ciphertext, bytes [3:19])

Exit code: 0 = match (or no --expect given), 1 = mismatch, 2 = usage/input error.

Dependency: `pip install cryptography`
"""
import argparse
import sys

NONCE_LEN = 15          # GetAuthNonce returns a 15-byte challenge
KEY_LEN = 16            # AES-128
BLOCK = 16              # AES block size; 15-byte nonce -> one padded block


def die(msg):
    """Print an error to stderr and exit 2 (distinct from argparse usage exit 2 and any 0/1 result)."""
    print(msg, file=sys.stderr)
    raise SystemExit(2)


def _hex(label, s, nbytes):
    """Parse exactly nbytes of hex, or exit(2) with a clear message."""
    s = s.strip().lower().removeprefix("0x")
    try:
        b = bytes.fromhex(s)
    except ValueError:
        die(f"error: --{label} is not valid hex: {s!r}")
    if len(b) != nbytes:
        die(f"error: --{label} must be {nbytes} bytes ({nbytes * 2} hex chars), got {len(b)}")
    return b


def pkcs7_pad(data, block=BLOCK):
    pad = block - (len(data) % block)
    return data + bytes([pad]) * pad


def encrypt_nonce(nonce, key):
    """AES-128/ECB/PKCS5Padding(nonce, key), encrypt mode - exactly what the ring expects."""
    try:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    except ImportError:
        die("error: missing dependency. Run: pip install cryptography")
    enc = Cipher(algorithms.AES(key), modes.ECB()).encryptor()
    return enc.update(pkcs7_pad(nonce)) + enc.finalize()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--key", required=True, help="16-byte auth key (32 hex)")
    ap.add_argument("--nonce", required=True, help="15-byte nonce (30 hex)")
    ap.add_argument("--expect", help="optional captured Authenticate ciphertext (32 hex) to compare")
    args = ap.parse_args()

    key = _hex("key", args.key, KEY_LEN)
    nonce = _hex("nonce", args.nonce, NONCE_LEN)
    ct = encrypt_nonce(nonce, key)

    print(f"computed ciphertext : {ct.hex()}")

    if not args.expect:
        print("no --expect given; nothing to compare (computed value shown above).")
        return 0

    expect = _hex("expect", args.expect, BLOCK)
    if ct == expect:
        print("result              : MATCH (your key + AES are correct - self-auth is proven)")
        return 0
    print(f"expected ciphertext : {expect.hex()}")
    print("result              : MISMATCH (wrong key, wrong nonce bytes, or wrong padding/mode)")
    return 1


if __name__ == "__main__":
    sys.exit(main())
