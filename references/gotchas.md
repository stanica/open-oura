# Gotchas - the traps that cost days

- **One BLE slot.** The ring serves one central; force-stop / uninstall Oura before connecting.
- **The clock pauses.** Ring tick ≠ wall time across off/charging gaps. Anchor on `0x42`, nearest-
  anchor with a multi-day guard. (the clock phase)
- **Sort-before-clamp destroys IBI.** Reconstruct `0x60` in frame order with a cross-frame monotonic
  clamp; never ts-key-then-sort. (the IBI phase)
- **Temp is channel 0 (skin)**, not a median across channels - that median is a *different* displayed
  quantity and gives worse staging.
- **Stage codes differ by layer.** Ring `0x5A`/summaries use 0-3 (DEEP/LIGHT/REM/AWAKE); the model
  outputs 1-4. Don't cross them.
- **A revived / factory-fresh ring stages no REM on-device** (lost personalized baseline). Don't
  conclude "the ring never stages REM" from a broken ring - that's exactly when your own model earns
  its keep.
- **MTU bumps backfire.** A large MTU packs ~10 frames per notification; a naïve splitter desyncs and
  manufactures bogus beats. Keep the default (one frame/notification) unless you have a *verified*
  multi-frame splitter, tested offline - never live.
- **Don't trust a one-night heuristic.** Validate across many nights. (the validation phase)
- **Measure before optimizing.** Profile; the rfft, not the GBDT, was 98% of the feature pipeline.
- **Enum-driven, not guess-driven.** Stage maps and summary field orders come from the APK enums /
  field numbers, not from eyeballing bytes.
- **Don't force every feature flag** when spoofing - one aborts the app.
- **`MSYS_NO_PATHCONV=1`** for adb `/sdcard/...` paths on Git-Bash/MSYS, or the path gets mangled.
