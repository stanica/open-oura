---
name: open-oura
description: Use when rebuilding or reverse-engineering Oura Ring Gen3 sleep tracking on hardware you own - pairing and talking to the ring over BLE, decoding its sensor stream, correcting inter-beat intervals, and reproducing Oura's deep/light/REM/awake staging without the app, cloud, or subscription. Provides the required tools and a phase-by-phase process with detailed reference files.
---

# OpenOura - rebuild Oura Ring Gen3 sleep tracking

A clean-room guide for re-deriving the Oura Ring Gen3 sleep stack on a ring **you own**, using
Claude Code + Ghidra MCP + Frida. End state: an app that pairs/authenticates with the ring itself,
pulls raw sensor history, and computes deep/light/REM/awake to within a minute or two a night - no
Oura app, no cloud, no subscription.

This is interoperability RE on your own device. Re-derive algorithms as **your own code**; never ship
Oura's binaries, model weights, encryption keys, or any per-ring secret (see
[references/redistribution.md](references/redistribution.md)). Every fact below is a *map* - verify it
against the current app version, because Oura ships changes.

## Mental model (read this first)

Oura's sleep stack is layered, and **most of it runs on the phone, not the cloud**:

```
Ring firmware  ─BLE→  app transport/auth  →  event parser  →  IBI correction  →  NSSA staging model  →  stages
(sensors, 30s         (GATT + AES           (libring-         (libecore.so,        (sleepstaging_*.pt +
 buffers, coarse       challenge)            eventparser.so)   rr-correction)       libalgos GBDT, 182 feats)
 hypnogram)
```

The ring stores ~a few days of raw signals + a *coarse* on-device hypnogram. The phone runs the real
staging model over corrected inter-beat intervals + motion + temperature. The cloud only does a final
refinement that is **not in the APK** and that you cannot reproduce locally.

**Scope decision that saves weeks:** reproduce the **on-device** path and stop there. The on-device
NSSA model is the ceiling of clean-room parity (~94% epoch agreement, 0-2 min/stage on good nights).
Don't chase the server-side refinement.

## Tools required

| Tool | Purpose |
|---|---|
| **Ghidra** + **Ghidra MCP** | Decompile the native `.so` parsers/algorithms (not stripped); drive from Claude over TCP. |
| **jadx** | APK → readable Java/Kotlin (`com.ouraring.ourakit` is clean). |
| **apktool** | Smali + resources for enum ordinals / string constants. |
| **Frida** (+ frida-server, or **frida-gadget** if unrooted) | Capture ground truth: auth handshake, decrypted model bytes, Oura's own final hypnogram. |
| **adb** | Push/pull, logcat, marker files (set `MSYS_NO_PATHCONV=1` for `/sdcard` paths on MSYS). |
| **Android Studio / Gradle / Kotlin / NDK** | Build the app. |
| **Python 3 + PyTorch** | Load the dumped TorchScript model, read its embedded source, make golden vectors. |
| **Claude Code** | Orchestrate: read decompiled code → hypothesis → validate against a live capture. |

## Process

Work the phases in order; each links a detailed reference. **Do not skip Phase 3 (clock).**

1. **Acquire & open the binaries** → [references/setup.md](references/setup.md). Pull the split APKs;
   jadx the base; load `libringeventparser.so`, `libecore.so`, `libalgos.so` into Ghidra. ⚠️ Never
   write to the firmware/DFU service `00060000-f8ce-11e4-…` (brick risk).
2. **BLE transport + auth** → [references/ble-auth.md](references/ble-auth.md). GATT map, the AES
   challenge-response, and both ways to get the 16-byte auth key (extract vs. self-pair a fresh ring).
3. **Decode the history event stream** → [references/event-stream.md](references/event-stream.md).
   The `GetEvent` loop, the frame format, and the event-tag table (IBI/temp/ACM/hypnogram/bedtime…).
4. **Ring clock ↔ wall time** → [references/clock.md](references/clock.md). The timestamp is a
   *pausing runtime counter*, not UTC; anchor on `0x42` time-sync. This is the #1 cause of
   right-shape/wrong-time bugs.
5. **IBI reconstruction + correction** → [references/ibi-correction.md](references/ibi-correction.md).
   Rebuild `0x60` beats in frame order with a cross-frame monotonic clamp; reproduce libecore's
   rr-correction.
6. **The NSSA staging model** → [references/staging-model.md](references/staging-model.md). Dump the
   TorchScript `.pt` (it contains readable feature-engineering source), port the 182-feature pipeline,
   and port the GBDT from `libalgos.so` as a native bit-exact interpreter.
7. **Bedtime + assembling inputs** → [references/staging-model.md](references/staging-model.md). One
   consistent timebase; bedtime detection is the last accuracy lever.
8. **Validation methodology** → [references/validation.md](references/validation.md). Capture Oura's
   own model I/O and final hypnogram with Frida; reproduce on PC *before* porting.

New here? Set up the tools first → [references/toolchain.md](references/toolchain.md). Keep these open
as you work: [references/gotchas.md](references/gotchas.md) (traps that cost days),
[references/troubleshooting.md](references/troubleshooting.md) (symptom → cause → fix), and
[references/glossary.md](references/glossary.md) (terms).

## Rebuild checklist

Copy this into your working notes and check items off as you go. Each phase has a concrete "done when"
gate - don't advance until it's met.

```
Rebuild progress:
- [ ] P0 Binaries opened (jadx + Ghidra connected)        done: parse_api_* functions are browsable
- [ ] P1 BLE auth working                                  done: scripts/verify_auth.py prints MATCH on a live capture
- [ ] P2 Event stream decoding                             done: scripts/event_scaffold.py validators PASS on real frames
- [ ] P3 Clock anchored (0x42)                             done: a known night renders at the correct wall-clock time
- [ ] P4 IBI reconstructed + corrected                     done: beat series matches Oura's correction input (0 drift)
- [ ] P5 Model dumped + feature pipeline ported            done: scripts/diff_golden.py PASSes the 182-feature matrix vs golden
- [ ] P6 GBDT ported (native) + inputs assembled           done: stages match captured model output bit-for-bit
- [ ] P7 Validated vs Oura's final hypnogram               done: scripts/score_hypnogram.py shows ~94%+ epoch agreement
```

## Bundled tooling

`scripts/` holds clean-room helpers - generic code operating on *your own* captures, no Oura IP. Run
them (don't read them into context unless debugging). `samples/` has synthetic inputs so each runs
out-of-the-box; `evals/` has test scenarios.

**Capture & decode**
- `parse_btsnoop.py <log>` - pull BLE ATT writes/notifications out of an Android `btsnoop_hci.log` →
  the raw `[tag][len][payload]` frames. Capture the protocol without Frida.
- `event_scaffold.py <hex>` - split the event stream into frames + run plausibility checks; the per-tag
  decoders are stubs you fill in from the Ghidra parsers.
- `inspect_pt.py <model.pt>` - list a dumped TorchScript model's readable `code/__torch__` modules and
  `forward` signature (operates on your own dump; ships no weights).

**Validate (feedback loops)**
- `verify_auth.py --key <hex32> --nonce <hex30> --expect <hex32>` - recompute the AES Authenticate
  ciphertext and compare to a live capture; prints MATCH when your auth is correct.
- `score_hypnogram.py ours.txt oura.txt` - alignment + epoch agreement + confusion matrix vs a captured
  Oura hypnogram (the Phase 7 loop).
- `diff_golden.py golden.json mine.json` - max/mean abs-diff per key vs captured golden vectors;
  validate your port on PC before shipping.

**Instrument**
- `frida_hook_template.js` - a *generic* Java-method hook skeleton (edit `TARGETS`). Oura-specific
  targeting stays in prose, not shipped, per the bright line.

Try any of them against `samples/` right now, e.g.
`python scripts/score_hypnogram.py samples/hypnogram_ours.txt samples/hypnogram_oura.txt`, or run all
the automated checks in one shot: `python evals/run_evals.py`.

## The bright line

Method is fair game; Oura's IP is not. Do not commit/ship their `.so` files, `*.pt`/`*.pt.enc` weights,
`sleep_meta.json`, derived tree blobs, any auth key/account token, or the Frida spoof scripts. Keep
per-ring secrets in a local, untracked file. Details: [references/redistribution.md](references/redistribution.md).
