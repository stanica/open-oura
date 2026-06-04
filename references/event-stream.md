# Phase 2 - Decode the history event stream

## Pulling history
Use **`GetEvent`** (tag `0x10`): `[0x10, 0x09, startTick:u32-LE, count:u8, flags:i32-LE]` (flags `-1`
= all types) → the ring streams `RingHistoryEvent` frames, ending with a `0x11` summary you match on.
Loop, advancing the cursor by the last event's timestamp, until the buffer drains. The ring is a
~few-day rolling buffer - sync often or old data is overwritten.

## Frame format
`[tag (≥0x41)][len:u8 ≤18][timestamp:u32-LE][data]`. Tag = `RingEventType` enum ordinal + 0x41.

## Event-tag table (the ones that matter for sleep)
| Tag | Name | Notes |
|---|---|---|
| `0x42` | TIME_SYNC | ring tick ↔ UTC anchor (the clock phase) |
| `0x46` / `0x75` | TEMPERATURE / SLEEP_TEMP | **plain int16 centi-°C**; **channel 0 = skin** (the staging temp input) |
| `0x49` | SLEEP_SUMMARY_1 | bedtime: `u16[0]`,`u16[1]` = minutes-before-eventTs for start/end (minute-quantized) |
| `0x4C` | SLEEP_SUMMARY_2 | 14B packed: u16 wake/rem/light/deep, u16 time_of_lowest_hr, u8 lowest_hr/score/wake_count/onset |
| `0x4F` | SLEEP_SUMMARY_3 | avg breath/hr (>>3 packed), midpoint, highest_temp, restless |
| `0x58` | SLEEP_SUMMARY_4 | the **7 sleep-score contributors**: total/deep/rem/efficiency/latency/restfulness/timing (u8 each) |
| `0x5A` | SLEEP_PHASE_DATA | the ring's **coarse hypnogram**: 2 bits/period, 4/byte `(b>>{6,4,2,0})&3`, 30s/period. Stages **0=DEEP 1=LIGHT 2=REM 3=AWAKE** |
| `0x60` | IBI + amplitude | 6 beats/frame, 11-bit IBI, per-frame amp exponent (the IBI phase) |
| `0x72` | SLEEP_ACM_PERIOD | 12B, one per 30s: motion features (MAD + dAngleZ) - see below |
| `0x76` | API_BEDTIME_PERIOD | precise (decisecond) bedtime; app authors it but the ring also emits it |
| `0x80` | GREEN_IBI_QUALITY | daytime HR, per-beat with validity (IBI=`(p[2i]<<3)|(p[2i+1]&7)`, validity=`(p[2i+1]>>3)&3`) |

## Decode rules that prevent wrong answers
- **Read the parser.** Only TEMP (`0x46`/`0x75`) is plain ints. IBI/HRV/SpO2/ACM are packed with no
  fixed-offset plain fields - you must read `parse_api_<type>_event` in Ghidra and reproduce the bit
  math. Validate against captured frames.
- **Get stage/field mappings from the APK enums, not by guessing.** Stage codes come from
  `Ringeventparser.SleepPhase_OSSAv1` (DEEP=0/LIGHT=1/REM=2/AWAKE=3); summary field orders come from
  field numbers in `Ringeventparser.java`. An early "REM/LIGHT swapped" bug was a guess; a "LIGHT=2/
  AWAKE=3" red herring was actually activity MET-class codes.
- **REM is not on a revived ring.** A long-dead/factory-fresh ring stages **no REM** on-device
  (coarse deep/light/awake only); `0x4C` and `0x5A` will both show REM=0. That's expected - REM comes
  from *your* ported model, not from reading the ring. A healthy continuously-worn ring does stage REM.

## ACM (0x72) motion decode → the 6 `acm_values` columns
`parse_api_sleep_acm_period` (12-byte payload `b[0..11]`):
```
mad_iqr   = b1 + b0/255         danglez_iqr  = (b7>>4)  + (b6 |(b7&0xf)<<8)/4095
mad_max   = b3 + b2/255         danglez_max  = (b9>>4)  + (b8 |(b9&0xf)<<8)/4095
mad_mean  = b5 + b4/255         danglez_mean = (b11>>4) + (b10|(b11&0xf)<<8)/4095
```
(first 3 = MAD int + 8-bit frac; last 3 = dAngleZ int + 12-bit frac, van-Hees motion).

## Bonus: metrics that need no model
`parse_api_activity_info_event` (tag `0x50`): `payload[0]` = **step count** for the epoch (direct
uint), `payload[1..]` = MET/intensity (byte<0x80 → ×0.1; ≥0x80 → 12.8+(b−0x80)×0.2 → calories).
Steps and active calories are a trivial local sum - no PyTorch needed (the `0x7E/0x7F`
REAL_STEP_FEATURE vectors are a *different*, model-only path).
