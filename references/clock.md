# Phase 3 - Ring clock ↔ wall time

**This is the #1 cause of "right-shape hypnogram, wrong time-of-day." Do not skip it.**

## The trap
The event `timestamp` is the ring's internal **runtime counter (seconds since ~boot), not a UTC
clock** - and the counter **pauses when the ring is off the charger / not worn**. Proof: a ring left
dead ~1 year then charged advanced its counter only ~57 "days," not 365. Consequences:
- tick-deltas ≠ wall-clock-deltas.
- A naïve "newest event = now" anchor (`offset = now − maxTick*1000`) drifts, because different
  metrics (HR/temp vs sparse activity epochs) run ahead/behind each other, so the offset slides each
  sync and the day boundary jumps.
- Across a power-off gap it smears year-old data onto recent dates.

## The fix (how Oura does it)
Capture the ring's `(runtime tick ↔ real UTC)` mapping from the **`0x42` TIME_SYNC** events - the ring
emits several across pauses. To convert any event to wall time, use the **nearest** `0x42` anchor (and
guard against applying an anchor across a multi-day gap). This piecewise mapping is what makes a
downloaded historical hypnogram render at the correct real time.

`SyncTime` (`[0x12, 0x09, utcSeconds:u64-LE, tz/30min:i8]` → resp `0x13`) **sets** the ring clock -
do it on connect for hygiene - but it does **not** retroactively fix historical stamps; you still need
the `0x42` anchors for past events.

## Practical notes
- For staging, only **differences** between timestamps matter (IBI vs ACM vs temp vs bedtime), so the
  staging timebase just needs to be internally consistent (all in the same ring-tick→ms space).
- For *display* (which night, what time), you need the wall-clock anchor.
- Calendar-day metrics (steps/calories "today") must anchor local-midnight back into ring-tick space
  via the offset, then sum since that tick - not a rolling 24h window (Oura uses calendar days).
