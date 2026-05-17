# Clawd Tank on Windows

The macOS menu-bar app and `build.sh` bundle are Mac-only, but the **simulator**
and **daemon** run fine on Windows after the platform shims in this fork. There
is no native Windows installer — follow these steps to run from source.

## Prerequisites

- Python 3.10+ (from python.org or Microsoft Store)
- Git
- CMake 3.16+
- A C compiler — either:
  - Visual Studio 2022 Build Tools (Desktop development with C++), or
  - MinGW-w64 + Ninja
- Optional, for BLE hardware: nothing extra — `bleak` uses Windows' WinRT stack

## 1. Build the simulator

```powershell
cd simulator
cmake -B build -DSTATIC_SDL2=ON
cmake --build build --config Release
# Output: build\Release\clawd-tank-sim.exe (or build\clawd-tank-sim.exe with Ninja)
```

`STATIC_SDL2=ON` makes CMake fetch and statically link SDL2 — no separate SDL2
install required. The output is a single, self-contained `.exe`.

Smoke-test it:

```powershell
.\build\Release\clawd-tank-sim.exe
```

A borderless window with Clawd should appear. Press `q` to quit. Keys: `c`
connect, `d` disconnect, `n` add notification, `1-8` dismiss, `x` clear, `s`
screenshot, `z` sleep.

## 2. Install the daemon

```powershell
cd ..\host
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install bleak pytest pytest-asyncio
# Note: skip rumps — it's the macOS menu-bar lib and won't install on Windows.
```

## 3. Run the daemon + simulator together

In one terminal:

```powershell
.\..\simulator\build\Release\clawd-tank-sim.exe --listen
```

In another:

```powershell
cd host
.venv\Scripts\Activate.ps1
python -m clawd_tank_daemon.daemon --sim-only
```

The daemon listens on a localhost TCP port for hook events from
`clawd-tank-notify`, and connects to the simulator on port 19872. It writes its
bound port to `%USERPROFILE%\.clawd-tank\sock.port`.

Logs: `%USERPROFILE%\.clawd-tank\daemon.log`.

## 4. Install Claude Code hooks

```powershell
pwsh .\install-hooks.ps1
```

This edits `%USERPROFILE%\.claude\settings.json` to add Notification,
UserPromptSubmit, and SessionEnd hook entries that invoke
`python <fork>\host\clawd-tank-notify` — Claude Code's hook `command` field
doesn't honor PATHEXT, so the script must be wrapped with the Python
interpreter explicitly.

Restart any running Claude Code sessions for the hooks to take effect.

## How the port differs from macOS

| Concern | macOS / Linux | Windows |
|---|---|---|
| Hook IPC | Unix domain socket at `~/.clawd-tank/sock` | TCP loopback (ephemeral port written to `~/.clawd-tank/sock.port`) |
| Singleton lock | `fcntl.flock` on `daemon.lock` | `msvcrt.locking` on `daemon.lock` |
| Signal handlers | `loop.add_signal_handler` for SIGTERM/SIGINT | `signal.signal` for SIGINT/SIGBREAK |
| Stop existing daemon | `os.kill(pid, SIGTERM)` | `taskkill /PID … /F` |
| PID alive check | `os.kill(pid, 0)` | `OpenProcess` + `GetExitCodeProcess` via ctypes |
| Detach started daemon | `start_new_session=True` | `DETACHED_PROCESS \| CREATE_NEW_PROCESS_GROUP \| CREATE_NO_WINDOW` |
| Hook installer | `install-hooks.sh` (needs `jq`) | `install-hooks.ps1` (uses built-in JSON cmdlets) |
| Menu bar UI | `rumps` + py2app `.app` bundle | not ported (rumps is AppKit-only) |

The simulator C code already gates the Apple-framework links behind `if(APPLE)`
in its CMakeLists, so no source changes are required there.

## Caveats

- **No menu bar UI** — there's no `rumps` equivalent that builds cleanly on
  Windows. Run the daemon and simulator in two terminals, or wrap them in a
  shortcut/Task Scheduler entry.
- **Hooks need `python` on PATH** at the time Claude Code fires them. If you
  use a venv, install-hooks.ps1 captures the absolute interpreter path so the
  venv's Python is used regardless of shell state.
- **Sim-only is recommended on Windows** — BLE via bleak works (WinRT), but
  the hardware is ESP32-C6 and pairing differs per machine. Start with the
  simulator and add `--sim` (not `--sim-only`) once you've got hardware.
