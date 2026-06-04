# Phase 4 - IBI reconstruction + correction

Staging quality lives and dies on the inter-beat-interval (IBI) series. Two steps.

## 1. Reconstruct beats from `0x60` frames - in frame order, with a monotonic clamp
Each `0x60` frame packs **6 delta-encoded beats** with a per-frame amplitude exponent (same 11-bit-IBI
packing as the HR decoder; the history frame has no per-beat validity → set 1). Beat times accrue by
cumulative IBI from the frame's event timestamp.

**The trap that cost 18 minutes of error:** do **not** store beats keyed by timestamp and sort them
afterwards. Overlapping beats across adjacent frames get reordered, and the reorder cascades through
the correction. Instead:
- Walk frames in **frame (tick) order**.
- Apply a **cross-frame monotonic clamp**: each beat's timestamp ≥ the previous beat's (clamp the run,
  no map collisions / no sort-before-clamp).

Reconstructing this way reproduced Oura's exact correction *input* bit-for-bit (an 18-min discrepancy
→ 0).

## 2. Reproduce rr-correction (artifact removal)
The correction lives in **`libecore.so`** (a stateless `correctIbiStateless`-style entry). It
interpolates/relabels beats and assigns a validity code (1 = valid, 3 = corrected/interpolated).
Reproduce it bit-exact by:
- Feeding identical input and **diffing** against the lib as an oracle (call it via JNI while you
  port), or
- Ghidra-reversing the function directly.
Cross-check column ordering (an early bug had the ACM columns reversed) and the `amp << shift`
exponent handling.

## Data-availability caveat
Recent per-beat IBI may **not** be downloadable for the very latest night - the ring keeps `0x60`
only ~5 days back; the newest night can have a hypnogram + summaries but no `0x60`. For "last night"
either use the ring's own `0x5A` hypnogram (already correct) or capture **live** IBI overnight. Your
ported model runs on whatever nights you actually have raw IBI for.
