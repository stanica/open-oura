# Evaluations

Scenarios that test whether the skill actually helps Claude do the work. They follow the Agent Skills
eval JSON shape (`skills`, `query`, `files`, `expected_behavior`). The scriptable parts are automated
by `run_evals.py` (it runs the bundled tools against `samples/` and asserts the outcomes); the rest are
specifications you check by hand: load the skill, give Claude the `query` with the listed `files`, and
confirm the `expected_behavior` holds. The `files` referenced live under `../samples/` (synthetic, not
real captures).

Build more as you find gaps (the best-practices guide recommends writing evals *before* extending docs):
run Claude on a representative task without the skill, note what it gets wrong, and encode that as a new
scenario.

- `auth_verification.json` - can Claude confirm an auth implementation from a captured triple?
- `hypnogram_scoring.json` - can Claude quantify agreement vs an Oura hypnogram and locate disagreements?
- `event_framing.json` - can Claude split the event stream and reason about which records decode?
- `run_evals.py` - automated runner for the auth / hypnogram / framing checks against `samples/` (exit 0 = all pass).
