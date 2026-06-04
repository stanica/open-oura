# Phase 7 - Validation methodology

You cannot tune what you cannot compare. The whole project hinges on capturing **ground truth** from
the live app with Frida and reproducing it before/after porting.

## Capture the model I/O (isolates algorithm-unknown from porting-bug)
Hook the live `sleepstaging` forward pass and dump, for a real night, the exact inputs + the **182-
feature matrix** fed to the classifier + the output stages. Then:
1. Reproduce it **100% on PC first** (Python) - same inputs → same 182 features → same stages.
2. *Only then* port to your target language and test against the captured matrix.
Once your PC pipeline matches Oura's captured I/O bit-for-bit, every later mismatch is a porting bug,
not an unknown - that isolation is worth more than any single fix.

## Capture Oura's final hypnogram (for end-to-end accuracy)
`DbSleep.getSleepPhase_30Sec()` returns Oura's **backend-final** per-30s string (digits
`1=DEEP 2=LIGHT 3=REM 4=AWAKE`). (`getSleepPhase_30SecOriginal()` is empty on device - device-original
isn't persisted.) realm-kotlin objects are frozen, so heap-read via `Java.choose` is thread-safe.
Align to your hypnogram by sleep/wake cross-correlation (there's usually a fixed epoch offset), build a
confusion matrix, and **attribute** each error: model-capability (deep↔light), timebase (whole-night
shift), or post-processing.

## Spoofing the app safely
To unlock the premium UI for comparison, spoof `flavor=internal` + `buildType=debug` + force-active-
subscription. **Do not** globally force every `FeatureFlag.isEnabled` → true - one experimental flag
aborts the app (~60 s in, SIGABRT). Always launch the app spoofed when capturing.

## Discipline that prevents false conclusions
- **Validate inferred heuristics across MANY nights, never one.** A one-night rule that "fixes" the
  awake over-call was a counting coincidence - across 84 nights Oura actually *keeps* short awake
  blips. Don't ship a smoothing rule you inferred from a single night.
- **Distinguish device-NSSA vs backend-final.** `JsonDbSleepInterimResult` = on-device staging
  (hypnogram + `nssa_model_version`); `JsonDbSleep` = backend final (durations +
  `sleep_algorithm_version`). Match the *interim* to validate your port; the *final* is the server
  refinement you can't reproduce.
- **Measure before optimizing.** Profile the pipeline; the obvious suspect (GBDT) was not the
  bottleneck (the naïve rfft was).
