# Glossary

Terms you'll hit across the references and decompiled code.

- **ACM** - accelerometer-derived motion features (MAD + dAngleZ, van-Hees style); a staging input,
  carried per-30s in the `0x72` event.
- **ATT** - Attribute Protocol, the BLE layer that carries GATT reads/writes/notifications. What
  `parse_btsnoop.py` extracts.
- **bedtime period** - the sleep window `[start, end]`. Minute-quantized in `0x49`; decisecond-precise
  in `0x76`. The model's accuracy hinges on getting this boundary right.
- **CCCD** - Client Characteristic Configuration Descriptor (`0x2902`); you write it to subscribe to
  notifications on the notify characteristic.
- **DFU** - Device Firmware Update service. **Never write to it** - it's the bootloader OTA path and
  bricks the ring.
- **epoch** - a 30-second slice. Hypnograms are one stage label per epoch.
- **GATT** - the BLE service/characteristic model; the ring exposes a write char and a notify char
  under one service.
- **GBDT** - gradient-boosted decision forest; the classifier inside the staging model (182 features ->
  4-class softmax). Lives compiled in a native lib, ported as a bit-exact interpreter.
- **hypnogram** - the per-epoch sequence of sleep stages (DEEP/LIGHT/REM/AWAKE).
- **IBI** - inter-beat interval (ms between heartbeats); the primary staging signal. Reconstructed from
  `0x60` frames, then artifact-corrected.
- **jzlog** - the app's on-device event-stream/debug-log container format (`0xFE`-framed), which also
  embeds firmware debug text.
- **NSSA** - the on-device sleep-staging model family (the thing you reproduce). The phone runs it; the
  cloud refines it further.
- **OBOR** - Oura's CBOR variant used as the app's wire format in places (readable in the SDK).
- **OSSAv1** - the enum namespace in the event parser that pins the stage codes (DEEP=0/LIGHT=1/REM=2/
  AWAKE=3 for ring events).
- **RPA** - Resolvable Private Address; the ring's rotating BLE address. Connect to the *scanned*
  device object, not a cached MAC.
- **rr-correction** - the IBI artifact-removal step (interpolate/relabel beats with a validity code)
  that produces the model's clean beat input.
- **TorchScript** - the serialized PyTorch model format; a ZIP whose `code/__torch__/*.py` holds
  readable feature-engineering source.
- **van-Hees** - the published actigraphy method behind the ACM angle-Z motion features.
