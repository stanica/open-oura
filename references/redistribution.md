# The bright line - what not to redistribute

Everything in this skill is **method**: protocol facts, decode logic, and a process. Method is fair to
share. Oura's intellectual property is not. This is interoperability work on hardware you own - keep it
that way.

## Never commit, ship, or share
- **Oura's native binaries:** `libecore.so`, `libappecore.so`, `libalgos.so`, `libringeventparser.so`,
  the wire-format JNI libs, or any other `.so` from the APK.
- **Model weights / encrypted assets:** `*.pt`, `*.pt.enc`, `sleep_meta.json`, and any blob *derived*
  from them (extracted GBDT trees, serialized tree code/memory dumps).
- **Secrets:** any ring **auth key** or per-ring secret, the `DbRingConfiguration`, and your Oura
  account tokens/credentials.
- **The Frida spoof / capture scripts** that unlock or instrument the official app.

## Do instead
- Re-derive every algorithm as **your own clean-room code**, validated against captures from **your
  own** ring and account.
- Keep per-ring secrets and captures in a **local, untracked** file (e.g. a git-ignored
  `secrets.local`), clearly marked "local only."
- Ship only your reimplementation + this methodology. If you distribute the app, users supply their own
  ring + key (extract once, or self-pair a fresh ring).

When in doubt: if a file came *out of Oura's APK or servers*, it doesn't go in your repo.
