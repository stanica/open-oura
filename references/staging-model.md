# Phases 5-6 - The NSSA staging model + assembling inputs

The staging model is **`sleepstaging_<ver>.pt`** - a TorchScript bundle whose classifier is a
**gradient-boosted decision forest (GBDT)** over **182 features**. NSSA = the on-device staging family
Oura runs on the phone; reproducing it is the goal.

## Dump the model (one time, your own device)
Models ship as `*.pt.enc` (AES/GCM, key from the backend `EncryptionKeyHandler`). To get the plaintext
`.pt`:
1. Frida-hook `javax.crypto.Cipher.doFinal([B)`; write any output starting with the ZIP "PK" magic and
   >50KB to the **app's own** files dir (shell-owned dirs are EACCES for the app).
2. Force a decrypt: `Java.choose('com.ouraring.pytorch.PytorchModelFactory')` →
   `factory.loadModel(PyTorchModelType$SLEEPSTAGING.INSTANCE)`. (The app must have run analysis once so
   a live factory exists. `setTimeout` may not fire in the Frida harness - run inline.)
3. Pull binary-safe: `adb exec-out su -c "cat <appfiles>/dump_*.pt" > sleepstaging.pt`.

**The gift:** a TorchScript `.pt` is a ZIP whose `code/__torch__/*.py` contains the **full readable
feature-engineering source** - DSP, HRV, combine logic, all in Python. Almost no assembly reversing is
needed for the feature pipeline; you transliterate Python → your language.

## The forward() contract (`ComboModel.forward`, all timestamps int64 ms)
- `acm_values[N,6]` motion (MAD iqr/max/mean + dAngleZ iqr/max/mean) + `acm_timestamps[N]`
- `ibi_values[M,3]` = (IBI, amplitude, quality) + `ibi_timestamps[M]`  ← your corrected `0x60` beats
- `temp_values[K]` skin temp (channel 0) + `temp_timestamps[K]`
- `scalars_input[3]` = [age, bmi, sex]  (sex −1=unknown→2.0; age clamp 0-150; bmi 0-100)
- `bedtime_input[2]` = [start_ms, end_ms]

Pipeline: ibi → HRV low-level → HRV high-level; acm; temp; time; demographics → **combine** (30s grid
over the bedtime span, name-keyed left-join) → 182 features → GBDT (`argmax + 1` = stage) →
postprocess (smooth, re-grid to bedtime, false-nap nullify) → 30s stages.
**Output stage labels: 1=DEEP 2=LIGHT 3=REM 4=AWAKE.**

## Port the feature pipeline
Transliterate the TorchScript Python directly. Build **golden vectors** from the `.pt` on PC (run the
submodules, dump inputs + the exact 182-feature matrix + stages) and test your port against them.
Components: biquad/sosfilt (DF2T), rfft periodogram (LF/HF/VLF bandpower via trapz), scipy-style
find_peaks (plateau midpoint), rolling mean/median/max/std (centered + past windows), robust-scale,
Poincaré (csi/rRR), zero-cross (meanZCI/cvZCI), breathing rate.
**Gotcha:** TorchScript `torch.slice(t, dim, start, end, step)` - the 3rd literal arg is **end**, not
step (e.g. `cycle_lengths[:cycles]`, and smooth weights `flip(w)[:-1]+w`).

## Port the GBDT (it's in `libalgos.so`, not the `.pt`)
The tree thresholds/leaves are baked into `libalgos.so`: `nssaops::sleep_classifier` → 63 tree units,
`get_num_feature=182`, `get_num_class=4`, softmax over 4 class margins. Cheapest-correct path:
- **Bit-exact ARM interpreter.** Decode each tree unit's AArch64 into a tiny register/flag/NEON
  interpreter and walk it (pure code, no Ghidra/unicorn at runtime). Validate 0.0-diff against a
  Unicorn-emulation oracle *and* a real-night Frida capture.
- **Ship it native (NDK C++).** Pure-Kotlin/ART is ~50-100× too slow (minutes/night). Native gets a
  full ~800-epoch night to **~3-8 s** total (also move the rfft periodogram to native - profiling
  showed it, not the GBDT, was 98% of the Kotlin feature pipeline; **measure before optimizing**).
- (Harder, optional) extract trees to a decision-DAG for a direct walk - banked as validation; the
  serialized form is large, the native interpreter is the pragmatic ship.

## Phase 6 - assemble inputs in one timebase + bedtime
- **Timebase alignment:** acm (`0x72`), ibi beat ts, and temp (`0x46`) come from different events.
  Reconcile decisecond vs ms and anchor everything to the same ring-tick→ms space before assembling -
  only differences matter, but they must be in *one* space. `ref_ts = floor((min+max bedtime)/2 /
  60000) * 60000`; relative seconds from there.
- **Bedtime is the last accuracy lever.** The ring's `0x49` is minute-quantized; Oura's NSSA uses a
  finer detector (`0x76` decisecond bedtime + a grid/ref-minute bucketing). Bedtime boundary errors
  are the dominant residual (~±1 epoch on ~1/3 of nights). Use `0x76` when present.
- **Finalize-once:** compute each night exactly once and lock it, so displayed numbers don't drift run
  to run; only an explicit "re-analyze" recomputes.

## Reality check
On-device NSSA parity: ~94% epoch agreement; several nights match Oura's own hypnogram to 0-2 min per
stage. The residual deep↔light / awake gap is **server-side refinement not in the APK** - treat the
on-device model as the ceiling. (Other on-device `.pt` models - `sleepnet_moonstone`, `sleepnet_bdi`
- are *apnea/breathing* detectors, not staging; porting them won't close the staging gap.)
