# ACC Trigger Haptics

English | [简体中文](README.zh-CN.md)

> Unofficial personal project. Not affiliated with Kunos Simulazioni or 505 Games.
> This project uses AI-generated content (code, documentation and tuning). It may contain
> errors; read the [disclaimer](#disclaimer) before use.

Adds Xbox controller **trigger haptics** to Assetto Corsa Competizione (ACC).
ACC only rumbles the two grips; this program reads the game's telemetry and uses all four
motors: grips for road feel, triggers for braking, throttle and tyre limits.

## v0.3.0 · Windows 11 x64

Extract the entire ZIP and keep `_internal` alongside `ACC-Trigger-Haptics.exe`. Run the EXE and connect your controller. Haptics start automatically when ACC sends telemetry.

[ACC-Trigger-Haptics-v0.3.0-win-x64.zip](https://github.com/T51hway/acc-trigger-haptics/releases/download/v0.3.0/ACC-Trigger-Haptics-v0.3.0-win-x64.zip)

SHA256

`245a0e336ab321c29800b76b96868f329bc78aae5564e115188353cda88ad20a`

- **Panel entry:** `src/qt_panel.py`, Qt Widgets single window with the native Windows 11 `windows11` style, system palette, accent color and system font scaling. Chinese prefers Microsoft YaHei UI, English prefers Segoe UI; body and titles are Regular 400 (titles are slightly larger), with no global QSS.
- **Auto-enable and switch:** the Start/Stop buttons are gone. The panel starts in standby and outputs haptics only after a controller is connected and valid telemetry is available; with no valid telemetry it keeps zero output. The Enable haptics switch next to the Feel title defaults to on and is not persisted. Turning it off stops and zeroes output while keeping the panel, telemetry and proxy untouched; turning it back on reuses the existing Runtime/writer and never replays an old non-zero target.
- **State meanings:** Proxy DLL (installed / not installed / unrecognized), Controller (connected / waiting / not started), ACC telemetry (waiting for game / live / interrupted) and Haptics (off / standby / running / error) are derived from real Runtime snapshots and reliable diagnostics. Running requires enabled, connected controller and live telemetry; `driving=True` alone is never shown as normal running.
- **Bottom status:** prioritises waiting for controller, waiting for ACC telemetry, haptics enabled/running/off or explicit errors. Temporary messages such as language changes or saves clear after about 2 seconds; errors are not immediately replaced by ordinary wait prompts. Full diagnostics stay in `panel.log`.
- **Simplified layout:** the Feel header has a native `QCheckBox` on the right; usage/autosave instructions moved to tooltips. Six tuning groups, install/restore, language, log and version remain; width is nearly unchanged and height is reduced.
- **Retained entries:** `src/panel.py` (Tk), `src/main.py` (CLI), `开启接管.bat` and `恢复原生.bat` keep their original manual start/stop behavior.

- **Data location:** `手感设置.toml`, `panel-settings.json`, and `panel.log` stay next to the EXE, never in `_internal`; Chinese paths, paths with spaces, and launching from another working directory are supported.
- **Verification:** run `verify_sha256.ps1` (or `verify_sha256.bat`) after extraction; it checks every delivered file against `SHA256SUMS.txt` and fails on a missing manifest, missing file, or hash mismatch.

## Safety and checksums

The program is not code-signed, so Windows may warn that the publisher is unknown. That is expected.

## What it gives you, what it takes away

**It gives you:**

| Channel | Feedback |
| --- | --- |
| Left trigger | Brake pressure; a short "tick-tick" when a front wheel locks or ABS kicks in |
| Right trigger | Throttle pressure; rear wheelspin; understeer (front slipping more than rear) |
| Left grip | Left-side road texture; rear slide / loss of control |
| Right grip | Right-side road texture; rear slide / loss of control |

**It takes away:**

After you install the takeover, **ACC's own controller rumble is blocked completely**;
all four motors are driven by this program. The grip feel is this program's own mix,
not ACC's native rumble. If you prefer the native grip feel, click **Restore native** —
but **trigger haptics stop working too**, because ACC starts overwriting the triggers every frame again.

The grip feel has only been tested on the author's controller. Different controllers and
different hands will feel different; start with the defaults and tune from there.

A steering wheel / base is unaffected: it uses DirectInput force feedback, a separate channel
from controller rumble.

---

## 3-minute setup

### Before you start

- Windows 11 (v0.3.0); Windows 10 untested
- Controller: Xbox Series X|S (tested). Xbox 360 has no trigger motors; other Xbox controllers
  (One / One S / Elite 2) are untested and not guaranteed to work.
- Turn off **Steam Input** in Steam:
  Steam → Settings → Controller → Enable Steam Input for Xbox controllers (off).
  If Steam's controller settings also show `Xbox Controller Enhanced Features Driver`, turn it off too.
- ACC PC (Steam); console versions are out of scope.
  **Quit ACC completely** (not minimized) before installing the takeover.

### Steps

1. Extract the ZIP above into a writable folder. Close older versions first and use a fresh folder.
2. Run `verify_sha256.bat`, then open `ACC-Trigger-Haptics.exe`.
3. With ACC closed, click **Install takeover**. Skip this step if the proxy is already installed.
4. Start ACC and enter a track. Haptics start when the controller is connected and telemetry is available.
5. Adjust the sliders or enter values. Changes save automatically. Keep the panel open or minimized.

### Pause and restore

Clear **Enable haptics** to pause until you enable it again or restart the panel. To restore native rumble, exit ACC completely, click **Restore native**, then close the panel.

- Restore only renames/removes a proxy recognized as this project's; it refuses to overwrite an unknown `xinput1_3.dll`.

---

## What the takeover actually changes

It adds one file:

```
...\Assetto Corsa Competizione\AC2\Binaries\Win64\xinput1_3.dll
```

- No existing files are changed, no driver is installed, no registry keys are written
- Controller reads are forwarded unchanged to the system `xinput1_3.dll`; input is unaffected
- Only `XInputSetState` (the call ACC uses to write rumble) is intercepted and returns success without forwarding
- **Restore native** renames the project's proxy to `xinput1_3.dll.off` or chooses a timestamped name if that backup belongs to something else.

For the full explanation (including how to compile it yourself), see
[`tools/xinput_proxy/README.md`](tools/xinput_proxy/README.md).

**Steam file verification may report one unexpected file**: that is the added DLL, which is expected.
To verify after restoring native rumble, remove only the backup you know was created from this project's proxy.

### Manual install / restore

If the panel is broken or cannot find ACC:

- Install (when running from source): copy `tools\xinput_proxy\xinput1_3.dll`
  into the `Win64` folder above if no `xinput1_3.dll` is present
- Restore: rename this project's proxy to an unused backup name, or remove it if you are sure it belongs to this project

### Uninstall order (important)

1. Click **Restore native** in the panel
2. Close the panel
3. Delete the exe, `手感设置.toml`, `panel.log`, `panel-settings.json`
4. Remove the backup if you know it was created from this project's proxy

**Do not** just delete the exe. If the proxy DLL stays in the game folder, ACC thinks rumble
is still taken over, so neither the grips nor the triggers rumble — and nothing tells you why.

---

## Compatibility

| Item | Status |
| --- | --- |
| Windows | 11 (v0.3.0); Windows 10 untested |
| Xbox Series X\|S | ✅ Bluetooth / USB-C; tested |
| Other Xbox controllers (One / One S / Elite 2) | ⚠️ Untested; they have trigger motors, but are not guaranteed to work |
| Xbox 360 controller | ❌ No trigger motors |
| Third-party "Xbox-compatible" controllers (8BitDo, Flydigi, BETOP, etc.) | ⚠️ Untested. Many have no trigger motors, or do not use Microsoft's HID report, so they may not respond at all |
| Official Xbox Wireless Adapter | ⚠️ Untested |
| Wheel + controller connected at the same time | Only the Xbox controller is driven; the wheel is unaffected. Multiple controllers are not explicitly handled |
| ACC platform | PC (Steam); console versions are out of scope |
| ACC version | Only the builds recorded in `DEV.md` have been tested; other builds are untested. If rumble becomes intermittent after a big game update, reinstall the takeover |

## Troubleshooting

Check that the proxy is installed, the controller is connected, telemetry is updating and **Enable haptics** is checked.

**All indicators active but no trigger feedback**

- Is Steam Input on again?
- Did you turn vibration off in the controller firmware / Xbox Accessories?
- Is the USB cable charge-only? Try a data cable.
- At very low battery the trigger motors may not run; replace the battery or plug in.
- Did an ACC update overwrite the proxy DLL? Reinstall the takeover.

**Install takeover says "File missing" / antivirus removed the DLL (some AVs flag it)**

Add the exe and the ACC `Win64` folder to your antivirus exclusions, then click Install takeover again.
Only do this if you trust the source.

**It worked before, but became stuttery after an ACC update**

Reinstall the takeover (the update may have replaced `xinput1_3.dll`). Quit ACC completely first.

**The telemetry lamp is off**

ACC must be on track; there is no data in the main menu or while paused.
If ACC runs as administrator, run the panel as administrator too.

**"A motor driver is already running"**

You have two panels / two rumble programs open. Close the other one; two writers fight
over the controller.

**Using it with SimHub, DSX, etc.**

They may also write to the same controller motors; the result is messy, intermittent or
fighting rumble. Run only one controller-rumble tool at a time.

**Getting ACC's native rumble back**

Click **Restore native**. Note that trigger haptics stop working too, because ACC starts
zeroing the triggers every frame again. The wheel is unaffected.

**Still not working**

Send `panel.log` (next to the exe) to
[Issues](https://github.com/T51hway/acc-trigger-haptics/issues),
along with: ACC version, controller model, Bluetooth or wired, and Windows version.
The log contains only runtime status and local paths, no account credentials.

---

## Tuning

Six sliders in the panel; drag them or type a value, and changes are saved automatically:

| Slider | What it does | Default | Suggested range |
| --- | --- | --- | --- |
| Road texture | Grip rumble from the road surface | 1.00 | 0 – 4 |
| Brake floor | Left trigger follows brake pressure | 1.00 | 0 – 1.8 |
| Throttle floor | Right trigger follows throttle | 1.00 | 0 – 2.3 |
| Event strength | Pulse strength for lock / ABS / wheelspin | 0.75 | 0 – 1.0 |
| Understeer gain | Right trigger strength when the front pushes; 0 = off | 1.00 | 0 – 1.5 |
| Loss of control | Both grips when the rear slides / spins; 0 = off | 1.00 | 0 – 1.5 |

Road texture, brake floor, throttle floor, understeer gain and loss of control are
**multipliers**: `1.00` is the standard feel, `0` turns the channel off. On these five
sliders `1.00` sits in the middle: the left half goes `0 → 1.00`, the right half
`1.00 → the maximum` shown at the end.

The value box on the right accepts direct input: press Enter or click away to apply,
Esc to cancel. Values above the maximum are clamped and reported.
Above about `1.25` on the brake floor, lock / ABS contrast gets weaker — more is not better.

**How to tune:**

- Road too noisy / grips always buzzing: lower **Road texture**
- Triggers feel dead: raise **Brake floor** / **Throttle floor**, but keep the brake
  floor below about 1.25×, otherwise the lock / ABS contrast gets weaker
- Lock / ABS not obvious enough: raise **Event strength**
- Understeer false alarms: lower **Understeer gain** or set it to 0 (off)
- Loss-of-control false alarms in normal corners: lower **Loss of control** or set it to 0

**Editing the file directly:**

`手感设置.toml` (Chinese for "feel settings") sits next to the exe.
**A fresh install does not create this file automatically**; drag any slider once and it appears.
Only change the numbers on the right-hand side of `=`; everything after `#` is a comment.
Save the file and it applies within a second.

**Restoring defaults:** quit the program, delete `手感设置.toml`, and start it again;
or drag all six sliders back to the defaults above.

---

## 2-minute self-check

No full lap needed. Do this once to confirm every channel:

1. **Lock**: set ABS to its lowest setting or off, brake hard in a straight line until the front locks → short ticks on the left trigger
2. **ABS**: set ABS high, brake hard → intermittent ticks on the left trigger
   (with high ABS the wheels rarely lock; that is normal)
3. **Rear wheelspin**: low-speed, full throttle out of a corner → right trigger rumbles; less when TC intervenes
4. **Understeer**: brake late and add steering → the right trigger rumbles continuously
5. **Loss of control**: lower or turn off TC, full throttle out of a corner until the rear slides → both grips rumble together
6. **Road feel**: drive normally for a bit → both grips give a continuous road texture

---

## What it does not do / known limitations

- Reads ACC's shared-memory telemetry only (like SimHub); it does not write to game memory
  and does not change vehicle physics
- Off-track driving without wheel slip is not reported; the cue is driven by slip angle, not surface type
- Low-speed spins fade out below about 14 km/h, so parking-lot manoeuvres stay quiet
- Four-wheel lock is left to the left-trigger lock pulse, not duplicated on the grips
- Understeer / loss of control are heuristic; extreme situations may false-positive or miss.
  The thresholds live in code and are not all exposed
- The grip rumble is this program's own mix, **with no native fallback**; if you dislike it,
  **Restore native**, but then the triggers stop working
- Long sessions have not been endurance-tested; device disconnect/reconnect was skipped by the user and is **not verified** (risk accepted)
- ACC telemetry stale/failure/recovery has not been separately verified
- The official wireless adapter, Elite 2 and third-party controllers are untested
- Trigger motors use more battery; Bluetooth battery life will be shorter
- No tray icon, no auto-start; the panel must stay open (minimizing is fine)

**Multiplayer / leagues:** it does not modify vehicle data and does not read data the game
does not expose; it is essentially a tactile display. But it adds a DLL to the game folder,
and some leagues / platforms have rules about modifying game files. Check your rules before
racing. This project is not responsible for bans or league penalties.

---

## Disclaimer

This is an unofficial personal project. It is not affiliated with, endorsed by, or authorized
by Kunos Simulazioni, 505 Games, or Microsoft / Xbox.

The project is provided "as is", without warranty of any kind, express or implied.
**To the maximum extent permitted by applicable law**, the author is not liable for any direct
or indirect damage arising from the use or inability to use this project, including but not
limited to controller motor wear or other hardware damage, battery wear, corrupted game files,
lost saves or data, account bans, league penalties, or problems caused by ACC updates, drivers,
Bluetooth connections, or conflicts with third-party software.

This project contains AI-generated content and may contain errors. Installing the takeover adds
a proxy DLL to the ACC folder; this may trigger Steam file verification warnings, antivirus
false positives, or violate league/platform rules about modifying game files. Check and follow
the applicable rules before use. Please only use it with a legitimate copy of ACC.

**Nothing in this notice excludes or limits any liability that cannot be excluded or limited
by law**, including liability for intentional misconduct or gross negligence, or for personal
injury where such liability cannot be waived. If you do not accept these terms, do not use the
project. The code is released under the MIT License; this notice does not replace the terms in `LICENSE`.

---

## Run from source / build (development)

Requires Python 3.12+ with a full **tkinter** build (not the Microsoft Store placeholder).

Console entry:

```
python src/main.py            # normal console run
python src/main.py --status   # print one status line per second
python src/main.py --seconds 30
```

GUI entry (v0.3.0 Qt panel):

```
python src/qt_panel.py
```

Legacy Tk panel entry (retained):

```
python src/panel.py
```

`--hz` is also available on the console entry; the default is 60. The Qt panel, Tk panel and console entry share the same runtime coordinator.

Build the v0.3.0 (Windows 11 x64, PyInstaller onedir):

```
uv pip install --python .venv\Scripts\python.exe -r requirements-build.txt
.venv\Scripts\python.exe build_win.py
```

`build_win.py` uses the locked Python 3.12.15 x64 / PySide6-Essentials 6.12.0 / Qt 6.12.0 / PyInstaller 6.22.3 / pyinstaller-hooks-contrib 2026.11 environment, builds `src/qt_panel.py` with `--onedir --windowed`, bundles the Windows platform plugin, `windows11` style plugin, `qtbase_zh_CN.qm`, Tk runtime, proxy DLL, app icon and license files, and produces `dist\ACC-Trigger-Haptics-v0.3.0-win-x64\` plus the matching ZIP with generated `SHA256SUMS.txt` and verification scripts. The old v0.2.5 onefile build command is kept in `DEV.md` as historical record; do not use it for the v0.3.0.

When running from a source checkout, `开启接管.bat` / `恢复原生.bat` call `panel.py --install <ACC Win64 folder>` / `--restore <ACC Win64 folder>`. They require ACC to be closed and only scan four hardcoded Steam-library paths; if the game is installed elsewhere, use the panel's **Install takeover**, which also reads the Steam registry.

---

## License

MIT, see `LICENSE`.

The rear-slide (loss-of-control) and understeer detection logic is adapted from
[ACC DualSense Feedback](https://github.com/Adudumax/ACC-DualSense-Feedback) (MIT).
Only the detection approach was adapted; the Xbox HID motor driver is this project's own.
