#!/usr/bin/env python3
"""Partially automate the eval scenarios: run the script-based checks against samples/.

This does NOT replace the full evals (which test Claude-with-the-skill on a task). It just executes
the deterministic, scriptable parts -- auth, hypnogram scoring, event framing -- so a CI run or a quick
sanity check can confirm the bundled tools still work against the synthetic samples. Resolves all paths
relative to the skill root, so it runs from anywhere.

Usage:  python evals/run_evals.py
Exit code: 0 = all checks passed, 1 = a check failed.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent     # the skill root (parent of evals/)
SCRIPTS, SAMPLES = ROOT / "scripts", ROOT / "samples"


def run(*args):
    return subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True)


def check_auth():
    """auth_verification.json: verify_auth on the captured triple should print MATCH."""
    v = json.loads((SAMPLES / "auth_vector.json").read_text())
    r = run(SCRIPTS / "verify_auth.py", "--key", v["key"], "--nonce", v["nonce"], "--expect", v["expect"])
    return r.returncode == 0 and "MATCH" in r.stdout, "verify_auth prints MATCH (exit 0)"


def check_hypnogram():
    """hypnogram_scoring.json: score the sample pair; expect a sane offset + high agreement + matrix."""
    r = run(SCRIPTS / "score_hypnogram.py", SAMPLES / "hypnogram_ours.txt", SAMPLES / "hypnogram_oura.txt")
    m = re.search(r"epoch agreement: ([\d.]+)%", r.stdout)
    ok = (r.returncode == 0 and m is not None and float(m.group(1)) >= 80.0
          and "confusion matrix" in r.stdout)
    return ok, f"score_hypnogram >=80% on samples ({m.group(1) + '%' if m else 'no agreement parsed'})"


def check_framing():
    """event_framing.json: event_scaffold should split the sample frames and flag TEMPERATURE."""
    r = run(SCRIPTS / "event_scaffold.py", SAMPLES / "frames.hex")
    ok = r.returncode == 0 and "TEMPERATURE" in r.stdout and "2 frame(s)" in r.stdout
    return ok, "event_scaffold splits frames + identifies TEMPERATURE (0x46)"


CHECKS = [("auth", check_auth), ("hypnogram", check_hypnogram), ("framing", check_framing)]


def main():
    failed = 0
    for name, fn in CHECKS:
        try:
            ok, detail = fn()
        except Exception as e:                      # a check shouldn't crash the runner
            ok, detail = False, f"raised {e!r}"
        print(f"[{'PASS' if ok else 'FAIL'}] {name:10} {detail}")
        failed += not ok
    print(f"\n{len(CHECKS) - failed}/{len(CHECKS)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
