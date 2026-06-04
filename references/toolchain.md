# Toolchain setup

Concrete steps to stand up the environment. Versions drift - treat specifics as a starting point.

## Contents
- Android device + access
- adb
- Capturing the BLE protocol (two ways)
- jadx + apktool (decompile the APK)
- Ghidra + the MCP bridge (decompile native libs)
- Frida (hook the live app)
- Python (model + validation)

## Android device + access
- A phone whose Bluetooth you can snoop and (ideally) root. Root via Magisk gives you frida-server and
  raw DB/key reads. **Unrooted alternative:** repackage the target app with a **frida-gadget** (e.g.
  `objection patchapk`) - no root, but you re-sign and install a patched build.
- You only need root for *one-time* extraction/capture. The rebuilt app needs no root at runtime once
  it holds the key (the only root call - force-stopping the official app to free the single BLE slot -
  is unnecessary if that app isn't installed).

## adb
- Install platform-tools; `adb devices` should list the phone (enable USB debugging).
- On Git-Bash/MSYS, prefix adb commands that contain `/sdcard/...` with `MSYS_NO_PATHCONV=1` or the
  path gets mangled to a Windows path.

## Capturing the BLE protocol (pick one)
1. **HCI snoop (no Frida):** Developer Options -> enable "Bluetooth HCI snoop log". Reproduce ring
   activity, then pull the log (location varies: `/sdcard/.../btsnoop_hci.log`, or via a bug report
   zip under `FS/data/misc/bluetooth/logs/`). Parse it with `scripts/parse_btsnoop.py`. Cleanest first
   look at the auth handshake + event frames.
2. **Frida (live):** instrument the app to capture decoded values alongside raw bytes. Use
   `scripts/frida_hook_template.js` as the skeleton; you supply the class/method names from jadx.

## jadx + apktool
- `jadx -d out_jadx base.apk` -> readable Java/Kotlin. Browse `com.ouraring.ourakit` (protocol) and
  `com.ouraring.ringeventparser` (event-type enums / field numbers).
- `apktool d base.apk -o out_smali` when you need an exact enum ordinal or a string constant jadx
  rewrote. Smali enum `<init>(name, ordinal, ...)` gives you tag<->name mappings precisely.

## Ghidra + the MCP bridge
- Install Ghidra; import each native `.so` (arm64) into a project. The relevant libs are **not
  stripped**, so functions like `parse_api_<type>_event` keep their names.
- Run the Ghidra MCP server plugin (listens on TCP, e.g. 127.0.0.1:8089). From Claude, connect by
  **project name** (`connect_instance("libringeventparser")`); listing instances can return empty, so
  connect by name. Note the image base when converting addresses.
- Workflow: search functions by name (`parse_api_`), decompile, read the bit math, reimplement, test.

## Frida
- Match `frida-server` (on the device, run as root) to your host `frida` version. Or use a
  frida-gadget-patched app if unrooted.
- Launch: `frida -U -f <package> -l script.js --no-pause`, or attach: `frida -U <package> -l script.js`.
- Gotcha for *this* target: globally forcing every feature flag aborts the app - only spoof the
  build flavor + subscription when you need the premium UI for comparison (details in the validation
  reference). Background coroutine hooks can throw and crash the app - keep capture hooks minimal.

## Python
- `pip install cryptography` (for `scripts/verify_auth.py`) and `pip install torch` (to load a dumped
  TorchScript model on PC and generate golden vectors). `scripts/inspect_pt.py` needs only the stdlib.
- Build the golden vectors on PC first; port second. The other validators (`score_hypnogram.py`,
  `diff_golden.py`, `event_scaffold.py`, `parse_btsnoop.py`) are stdlib-only.
