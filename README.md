# OpenOura

A clean-room **Claude skill** for rebuilding the Oura Ring Gen3 sleep stack on hardware you own:
pairing and talking to the ring over BLE, decoding its sensor stream, correcting inter-beat intervals,
and reproducing its deep/light/REM/awake sleep staging - without the Oura app, cloud, or subscription.

It packages the required tools, a phase-by-phase process, reference docs, and clean-room helper scripts
so you (with Claude) can reproduce the work end to end.

## What's inside

- `SKILL.md` - the skill manifest: overview, the mental model, the tool list, and an 8-phase process index.
- `references/` - a detailed guide per phase (BLE auth, event decode, ring clock, IBI correction, the
  NSSA staging model, validation) plus toolchain setup, a glossary, troubleshooting, and the
  redistribution bright line.
- `scripts/` - clean-room validators and tooling: AES-auth check, hypnogram scorer, btsnoop BLE-log
  parser, event-framing scaffold, TorchScript inspector, golden-vector diff harness, and a generic
  Frida hook template.
- `samples/` - synthetic inputs so every script runs out of the box.
- `evals/` - test scenarios plus `run_evals.py`, which runs the automated checks.

## Install (Claude Code)

Clone it straight into your skills directory so Claude discovers it:

```
# personal (all projects)
git clone https://github.com/<you>/open-oura ~/.claude/skills/open-oura

# or per-project
git clone https://github.com/<you>/open-oura <your-project>/.claude/skills/open-oura
```

Then ask Claude to help you rebuild Oura sleep tracking and it loads the skill on demand. You can also
zip the folder and upload it as a custom skill on claude.ai or via the Skills API.

## Try it

```
python evals/run_evals.py
# [PASS] auth ... [PASS] hypnogram ... [PASS] framing ...
```

## Scope and ethics

This is interoperability reverse engineering on hardware you own. The repo contains **methodology and
protocol facts only** - no Oura binaries, model weights, encryption keys, or per-ring secrets, and no
code copied from Oura. Re-derive every algorithm as your own clean-room code, validated against
captures from your own ring and account. See `references/redistribution.md` for the line on what must
never be published.

Not affiliated with, authorized by, or endorsed by Oura.
