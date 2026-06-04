# Phase 0 - Acquire & open the binaries

## Hardware & access you need
- An **Oura Ring Gen3** you own, charged (Gen2x codename uses the same stack).
- Its **16-byte auth key** - obtain via extraction or self-pairing (the BLE/auth phase).
- An **Android phone** (BLE 5, Android 12+). Root (Magisk) makes extraction + Frida trivial; it is
  **not** required at runtime once you hold the key. The only root use is force-stopping the Oura app
  to free the single BLE slot - moot if Oura isn't installed.

## Pull the binaries
1. Pull the split APKs from the device: `base.apk`, `split_config.arm64_v8a.apk`,
   `split_oura_models.apk`, `split_ring_firmware.apk`.
   ⚠️ **Never write to the ring's firmware/DFU GATT service** `00060000-f8ce-11e4-abf4-0002a5d5c51b`
   (char `00060001-…`) - it's the Cypress PSoC OTA path and bricks the ring. Treat it as read-never.
2. **jadx** the base APK. The high-value, *unobfuscated* packages:
   - `com.ouraring.ourakit` - BLE protocol, operations, OBOR wire format, auth.
   - `com.ouraring.ringeventparser` - event-type enums (tag ↔ name ↔ field numbers).
   - `com.ouraring.core.realm.model.dist.android` - DB/cloud DTOs (e.g. `DbRingConfiguration`).
   Use **apktool** smali when you need an exact enum ordinal or a string constant jadx mangled.
3. Load the native libs into **Ghidra** (AArch64, **not stripped** - `libringeventparser.so` has ~99k
   symbols):
   - `libringeventparser.so` - event decode. Functions are named `parse_api_<type>_event`.
   - `libecore.so` / `libappecore.so` - IBI rr-correction + on-device sleep-score contributors.
   - `libalgos.so` - the staging GBDT (`nssaops::sleep_classifier`) + DSP custom ops.
   Connect Claude via the Ghidra MCP bridge by **project name**
   (`connect_instance("libringeventparser")`; TCP 127.0.0.1:8089). `list_instances` may return empty -
   connect by name. Note the image base (e.g. 0x100000) when converting addresses.

## How to work
The loop for every unknown: open the relevant `parse_api_*` (or algo) function in Ghidra, read the
bit math, re-implement it in your language, then **validate against a captured frame / live I/O**
(the validation phase). The function naming is your index into the whole protocol.
