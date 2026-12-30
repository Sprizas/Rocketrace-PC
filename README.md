# Rocket Race PC V2.0

A single-window AutoHotkey v2 controller for Rocket Race in Roblox Pets Universe. The objective is completed ×12 reward cycles per active hour.

**[Download the Windows x64 prerelease](https://github.com/Sprizas/Rocketrace-PC/releases/tag/v2.0.0)** · [Installation](INSTALL.md) · [Troubleshooting](TROUBLESHOOTING.md) · [Verification](VALIDATION.md)

Run RocketRacePC.exe as a standard user on Windows 10 or 11. The executable contains its runtime, pixel helper and templates. Only the editable source needs a build environment. The Android app is independent. The Python backup remains under backup/python-v1 and at the [python-v1 tag](https://github.com/Sprizas/Rocketrace-PC/tree/python-v1).

## Use

Stand near the Rocket Race entrance, facing away from the pad. Select one Roblox window. With the game visible and focused, press **F8** to start and **F9** to release all inputs and stop. Manual stops require F8. Losing focus or resizing suspends input. Recovery waits for the same window and process, stable geometry for 500 ms and fresh matching HUD observations. Closing Roblox ends the session.

The controller walks backwards, releases on menu detection, verifies Start, waits for flight and steers toward reachable rings. It requests End on the same decision that confirms ×12 and selects Yes only for its own exit. It waits through rewards and re-enters until stopped. An already-open verified menu skips backwards movement. There is no five-second timer.

### Settings

| Control | Default | Meaning |
|---|---:|---|
| Detection only | Off | Preview decisions with no focus changes, cursor movement, inputs or recorded live results |
| Automatic restart | On | Repeat after a clear lobby or menu returns |
| Debug preview | On | Annotated preview up to 10 Hz. Toggle during operation |
| FPS limit | 45 | 20–60. Actual throughput depends on capture and hardware |
| Steering / ring sensitivity / avoidance | 100% | Steering adjusts the dead zone. Ring sensitivity changes rim acceptance. Avoidance changes hazard margins |
| Backwards | S | Maximum 850 ms, 650 ms retry pause, three approaches |
| Flight | W A S D | Up, left, down, right. Choose four distinct letters, digits or arrow names |
| Input latency | 65 ms | Initial estimate. The pilot measures observed directional response |
| Mouse hold | 75 ms | 50–100 ms, with a second capture after cursor placement |
| Local snapshots | Off | Save annotated diagnostics selectively, at most once per 10 seconds |

Settings apply on the next start. Save them on the Settings tab. Local files live under %LOCALAPPDATA%\RocketRacePC\V2. Statistics track complete races, confirmed ×12 completions, failures, success percentage, cycles per active hour, time to ×12, average cycle, fastest successful cycle, active runtime and recoveries. A manual stop midway through a race does not count as a completion. Unknown readings remain uncertain. No reward amount is inferred.

## Design

AHK handles window ownership, GDI capture, HUD classification, confidence and temporal filtering, trajectory tracking, flight decisions, timers, native SendInput, settings and the dashboard. The C++ pixel helper receives only buffers. It implements normalized template correlation, paired gauge edges, cap fitting, connected fill and component/rim analysis. It has no interaction with Roblox or its process. GDI+ decodes local images. No network, administrative rights, game memory access or client modifications are required at runtime.

The preview uses cyan for rings, green for the target and steering, amber for the rocket, red for obstacles, yellow for the gauge and pink for buttons. Read raw and confirmed levels separately. A question mark indicates insufficient current evidence. The preview shows the captured client and may contain private game text.

## Development

Use PowerShell on x64 Windows with an x64 MinGW-w64 compiler on PATH or Visual Studio C++ Build Tools. Run **build.bat**. It downloads checksum-pinned AutoHotkey v2 and Ahk2Exe archives, builds the helper, runs tests against fixtures and a local test window, compiles the exe, enforces 5,000,000 bytes and runs a packaged smoke test. Keep the desktop available during the local native mouse test. The tests target their own window. Build outputs are under dist. Run **launch.bat** for the build or run the editable RocketRacePC.ahk with build\ahk\AutoHotkey64.exe after building.

Optional offline replay requires FFmpeg and ffprobe on PATH only for development. Run **replay.bat path-to-recording.mp4**. Add **--reference** for the original PC clip only. Original presentation times and per-frame decisions go into build\replay.csv. The recording and development tools are excluded from the standalone exe.

Windows Actions checks pushes to main and v2.0 and pull requests. The first successful v2.0 branch build publishes the v2.0.0 prerelease. Later runs retain the existing release and upload separate Actions artifacts. The release includes the source ZIP, executable, documentation and checksums.

Use only where automation is permitted. Check the rules of the experience and Roblox before use.
