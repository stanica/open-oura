# Phase 1 - BLE transport + auth

## GATT (from `ourakit.internal.Constants`)
- Scan filter: **manufacturer ID 690**. The ring uses a rotating RPA - connect to the **scanned device
  object**, not a cached MAC, or Android silently drops GATT callbacks.
- Service `98ED0001-A541-11E4-B6A0-0002A5D5C51B`
- **Write** char `98ED0002-…` (app → ring commands)
- **Notify** char `98ED0003-…` (ring → app); CCCD `00002902`
- Frame format (both directions): `[tag:1][len:1][payload:len]`, total `2 + len`.

## Per-connection auth (plain AES, no PKI)
1. **GetAuthNonce**: write `[0x2F, 0x01, 0x2B]` → ring returns `[0x2F, 0x10, 0x2C, nonce(15)]`.
2. Compute `AES-128/ECB/PKCS5Padding(nonce, authKey)` in **encrypt** mode → 16-byte ciphertext.
3. **Authenticate**: write `[0x2F, 0x11, 0x2D, ciphertext(16)]` → ring replies SUCCESS / error.
   Error codes: `1 = AUTHENTICATION_ERROR`, `2 = IN_FACTORY_RESET`, `3 = NOT_ORIGINAL_ONBOARDED_DEVICE`.

Implementation order on connect: scan → connect to scanned device → discover services → enable
notifications on `98ED0003` (write CCCD) → on descriptor-write, send GetAuthNonce → on nonce, send
Authenticate → on SUCCESS you're READY. Then sync the clock (`SyncTime`) - but mind the clock caveats in the clock phase.

## Getting the 16-byte key (`DbRingConfiguration.auth_key`)
The key is **generated on the phone** at first pairing and written to the ring; it is then
**cloud-escrowed** (restored to any phone you log into the same account on) and **never changes**.

**Path A - extract once (existing ring):**
- Frida-hook `DbRingConfiguration.getAuthKey()` / `javax.crypto.spec.SecretKeySpec`, or read the
  encrypted Realm with root.
- **Prove it**: reproduce the app's exact `Authenticate` ciphertext in independent Python AES from a
  captured nonce. When your ciphertext equals the captured one, auth is verified end-to-end.

**Path B - self-pair a FRESH / factory-reset ring (fully Oura-free, root-free):**
- Generate your own key the way Oura does: `UUID.randomUUID()` → 16 bytes little-endian (most-sig long
  then least-sig long).
- **SetAuthKey**: write `[0x24, 0x10, key(16)]` (18 bytes) → resp `[0x25, len, result]`
  (`0` = SUCCESS, `5` = PRODUCTION_TESTS_MISSING, else rejected).
- Send it on the **unauthenticated** connection - a virgin ring has no key to authenticate against, so
  do *not* run the GetAuthNonce handshake first. After SUCCESS, persist the key, reconnect normally,
  and authenticate with it to verify.
- ⚠️ A ring that already has a key **rejects** `SetAuthKey` (result ≠ 0), both pre- and post-auth
  (verified). You **cannot** re-key a provisioned ring in place - factory-reset it first.

## Operational gotcha (you will hit this)
The ring serves **one** BLE central at a time. The official app's background service holds the slot →
your scan finds nothing. `am force-stop com.ouraring.oura` before connecting, or don't install Oura.
After the official app uses the ring it may not re-advertise to you for a few minutes.
