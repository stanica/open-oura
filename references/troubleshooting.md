# Troubleshooting - symptom -> cause -> fix

A failure-driven index. Find your symptom, jump to the cause.

## Contents
- Connection / scanning
- Auth
- Pairing
- Event decode
- Timeline / wall-clock
- Staging accuracy
- Capture / tooling

## Connection / scanning
- **Scan finds nothing / ring won't advertise.** The ring serves one BLE central at a time and the
  official app's background service is holding it. Fix: force-stop that app (or uninstall it). After it
  releases, the ring may take a few minutes to re-advertise.
- **Connected but callbacks never fire.** You connected via a cached MAC; the ring uses a rotating RPA.
  Fix: connect to the *scanned* device object.
- **GATT status 8 / weak link, drops mid-sync.** Low RSSI. Charge the ring, bring it close, retry.

## Auth
- **Auth returns code 1 (AUTHENTICATION_ERROR).** Wrong key, wrong nonce bytes, or wrong cipher
  padding/mode. Fix: validate with `scripts/verify_auth.py` against a captured nonce+ciphertext; when
  it prints MATCH your crypto is correct.
- **Auth returns code 2 (IN_FACTORY_RESET).** The ring is unprovisioned (no key). You must self-pair
  (write a key) before you can authenticate.
- **Auth returns code 3 (NOT_ORIGINAL_ONBOARDED_DEVICE).** The ring is bound to a different
  onboarding identity. Expected on a ring provisioned elsewhere.

## Pairing
- **SetAuthKey is rejected (result != 0) on a provisioned ring.** Expected - you cannot re-key a ring
  that already has a key, pre- or post-auth. Factory-reset it first, then self-pair.

## Event decode
- **Framing throws / payloads look misaligned.** You split the stream wrong. Use the
  `[tag][len][ts:u32][payload]` rule (frame = `2 + len` bytes); `scripts/event_scaffold.py` does the
  split and flags truncation.
- **One metric decodes, others are garbage.** Good - temperature (`0x46`) is the only plain int16
  (centi-C, channel 0); HR/IBI/HRV/SpO2/ACM are packed. Read the matching Ghidra `parse_api_*` for
  each; don't guess offsets.
- **Stages look swapped (e.g. REM where LIGHT should be).** You guessed the stage map. Pin it from the
  parser enum (ring events: DEEP=0/LIGHT=1/REM=2/AWAKE=3); model output is 1-4.
- **IBI series has minutes of drift vs the reference.** You sorted beats by timestamp before clamping.
  Rebuild in *frame order* with a cross-frame monotonic clamp.

## Timeline / wall-clock
- **Hypnogram shape is right but the time-of-day is wrong / data lands on the wrong date.** The event
  timestamp is a runtime counter that pauses when the ring is off; a naive "now = newest event" anchor
  drifts. Fix: anchor on `0x42` time-sync events, nearest-anchor with a multi-day guard.
- **"Today" steps/calories jump around during sync.** Rolling-window or sliding offset. Use a
  calendar-day cut anchored via the offset; compute the total once after the sync drains.

## Staging accuracy
- **No REM at all on-device.** Either you read REM from the ring (it stages coarse deep/light/awake -
  REM comes from *your* ported model), or the ring is freshly revived/reset and lost its baseline. Run
  your own model.
- **Deep under-called / awake over-called vs Oura's app.** That's the server-side refinement, not in
  the APK. The on-device NSSA you reproduce is the ceiling; don't invent smoothing rules to match it
  (validated across many nights: it's a model-calibration gap, not a post-process you can infer).
- **Stages render at the wrong place on the chart.** Unit mix-up: model grid is in ms; the ring's
  `0x5A` stages are in ring-seconds. Keep them in one space.

## Capture / tooling
- **The spoofed official app crashes ~1 min in.** You force-enabled every feature flag; one aborts on
  a background dispatcher. Only spoof the build flavor + subscription.
- **`scripts/inspect_pt.py` says "not a readable zip".** You pointed it at the `.pt.enc` (encrypted),
  not the decrypted `.pt`. Dump/decrypt first.
- **`parse_btsnoop.py` shows 0 PDUs.** HCI snoop wasn't enabled during the capture, the log is a
  different datalink, or your `--handle` filter is wrong. Re-run without `--handle`.
