# Rocket Race PC

A standalone Windows desktop controller for the Rocket Race minigame in Roblox Pets Universe. The objective is **completed ×12 cycles per active hour**. The controller ignores score and optional collectibles. It requests an exit as soon as the reward meter passes temporal validation. There is no five-second wait.

## Run on Windows

Use Windows 10 or 11 x64, the Roblox desktop player, and the English game HUD. Start both applications as the same Windows user at normal privileges. Keep the whole Roblox client visible and in front. Use a landscape window at least 640 × 360 with an aspect ratio of at least 1.25. For first calibration, use a 16:9 desktop window near 1920 × 1080 with standard Roblox UI scaling. Use automation only where permitted.

**From source**

1. Install [64-bit Python 3.12](https://www.python.org/downloads/windows/) with the Python launcher.
2. Extract the entire project. Double-click **install.bat** once. It creates a local virtual environment, installs the pinned dependencies and checks that the Qt interface and image templates load.
3. Double-click **launch.bat**. Internet access is needed for dependency installation and for Roblox. Screen analysis runs locally.

**From a Windows build**

Download the **RocketRacePC-Windows-x64** artifact from a successful GitHub Actions run. Extract it and open **dist/RocketRacePC.exe**. The executable contains Python, the GUI, the live controller and the templates. It is unsigned. The video replay utility runs from source.

## First flight

1. Position the avatar in the lobby near the Rocket Race entrance, looking away from the pad as in the supplied video. The yellow striped rocket and red display pad should be visible. Alternatively, start with the Rocket Race menu already open. The macro does not navigate there from elsewhere in the world.
2. Click **Refresh**, select the correct Roblox process and check **Detection only** for a first inspection. Put the game in front and press **F8**. Preview mode never creates the input device. Its temporary statistics are discarded on stop. A second monitor or side-by-side windows are useful for inspecting the preview.
3. Verify that the entrance or race menu is recognized. Press **F9**. Turn off **Detection only**, check the key bindings, then use **Start** or focus Roblox and press **F8** again. Start allows up to eight seconds to focus the selected client. Disable chat, close unrelated game panels and keep the client unobstructed.
4. **F9** is the global emergency stop. The Stop button, close, loss of foreground focus and worker exceptions also release held keys. If another program owns a hotkey, the Events pane shows a warning. Stop before moving or resizing the window. Settings unlock when the worker finishes.

The app never reads game memory, injects code or installs hooks. It uses standard screen capture, foreground Windows keyboard and mouse events, and registered hotkeys. It does not work in the background.

## Settings and calibration

| Control | Default | Effect |
|---|---|---|
| Automatically restart | On | Re-enter after a clear lobby or use an already open menu. Off stops after a completed return. |
| Processing limit | 45 FPS | Set 30–60 for typical use. The counter reports processed frames, including capture and analysis. |
| Steering | 100% | Increase to respond to smaller errors. Lower it if steering oscillates. |
| Ring detection | 100% | Increase to accept fainter arcs. Lower it if scenery gets selected. |
| Obstacle avoidance | 100% | Scales the safety margin. Low health and a recent hit increase caution. Zero disables avoidance. |
| Backwards hold | 850 ms | Maximum time per S pulse. Recognition of the menu or loss of the entrance releases the key on that decision. |
| Retry pause | 650 ms | Time for the menu to appear before another bounded attempt. |
| Maximum attempts | 3 | Hard limit per approach. Reposition after an exhausted approach. |
| Input lag estimate | 65 ms | Extra game response time used for prediction, in addition to measured processing and frame intervals. |
| Flight keys | W / A / S / D | Up, left, down, right as shown by the PC tutorial and confirmed by the player. |
| Walk backwards | S | Independent of the flight bindings. Choose letters, digits or arrow keys. |

The multiplier target and immediate exit are fixed. To compare settings, change one setting at a time and compare several completed cycles with the same window and camera. Compare both successful cycles per hour and failure rate. The app does not optimize for high flight scores.

## What the controller checks

- **Approach and Start** — The backpack and lobby controls plus entrance scenery authorize bounded backward movement. The menu title interrupts movement even when a tooltip hides Start. A visible green Start Race button under the menu title is required to click. The cursor can move off a tooltip without clicking.
- **Loading and launch** — The flight splash, initial zero counter, instruction panel, End Race button and actual meter disambiguate teleportation, countdown and flight. The tutorial sometimes persists after launch.
- **Flight** — The rocket detector looks for a striped hull, rider and brown fuse. The ring detector fits arcs and samples their rim and interior. The pilot tracks centers, radial growth and velocity, estimates reachability and steers toward a locked target with a depth correction. It drops passed or missing targets. Compact white clouds, striped projectiles and gray space objects contribute a collision cost and can override steering. Loss of the rocket releases movement after a short tracking grace period.
- **Exit** — The End Race button anchors a separate search for the meter shaft. The detector follows connected lime fill from below, skipping the three star positions, and measures gold activation inside each position. The displayed fill is a measured lower bound because icon regions are excluded. The confidence number describes color agreement inside the shaft. It is not a calibrated probability. ×12 requires all three activated stars, fill extending through the upper band and at least 84% confidence. Valid observations must span 45 ms. A discontinuity, lower reading or gap over 220 ms resets confirmation. The first qualifying decision releases steering and clicks the detected End Race button. The exit dialog requires a matching title, Yes and No. Only a macro-initiated exit authorizes Yes.
- **Rewards and recovery** — A score animation, return splash and rewards can appear in sequence. The lobby can flash before rewards. The next menu can be visible underneath them. The controller leaves rewards to clear automatically and waits for an unobscured return. If the reward title was missed, a sustained 3.5-second clear return is required. An early ending follows the same return flow. Unknown screens get no clicks. Persistent unknown screens, stalled loading and unresponsive buttons eventually stop the session safely.
- **Feedback** — Cyan circles show candidate rings. Green shows the selected target, player-to-target line and meter. Red outlines hazards. A yellow cross marks an identified button. The lower readout shows the active multiplier, fill, confidence, HP, detections and requested keys. Uncheck Debug preview to skip rendering. Events show recent transitions and actions.

## Data and reliability

Settings and totals are stored in **%LOCALAPPDATA%\RocketRacePC** as settings.json and stats.json. Live totals are saved every five seconds and at stop using atomic replacement. Reset statistics is available when stopped. The application does not save gameplay images during live operation.

A completed race is counted once when a race with a countdown or flight has returned to a clear lobby or menu. Success requires confirmed ×12 before that return. A recording ending during the reward reveal leaves that cycle pending. Manual interruption does not fabricate a completion. Active time includes approach, loading, flight, confirmation, reward viewing and recovery. Hourly rate is successes times 3,600 divided by active seconds. Average cycle duration covers all complete cycles from session start or previous clear return to next clear return. Fastest cycle considers successes only. Time to ×12 starts at the first Start attempt or the first tracked race HUD when attaching mid-run.

A single worker synchronously captures the selected client, analyzes it and applies the latest plan. DXcam uses DXGI on the primary display. MSS supplies fresh GDI captures on other monitors and for static menus or DXGI failures. DPI awareness is set before Qt starts. An independent watchdog checks focus and key expiry. Input is suppressed for stale frames, changed geometry and obscured click locations. The GUI reads only the latest preview at about 10 Hz. A single-instance lock prevents competing controllers.

## Verification and replay

Drag a video onto **replay.bat** to watch the annotated recording at analysis speed. Close the replay window to stop. The optional --preview flag opens the same viewer from the command line.

From the extracted folder in Command Prompt after installation, run

~~~bat
.venv\Scripts\python.exe -m unittest discover -s tests -v
.venv\Scripts\python.exe main.py --self-test
.venv\Scripts\python.exe -m rocketpc.replay "C:\Videos\race.mp4" --csv decisions.csv
~~~

Replay decodes every frame with PyAV using the original presentation timestamps. It never loads an input device. The CSV includes frame number, timestamp, screen, controller state, meter readings, health, rocket, object counts, target, key and click proposals, and analysis time. For exploration only, --stride 2 processes every second frame. Skipping frames can change temporal validation.

For the exact original [PC recording](https://drive.google.com/file/d/12jCecGy8-CFdjgKnwrogWkNKGv83pIwb/view), run the regression checker on an unstrided CSV with

~~~bat
.venv\Scripts\python.exe tools\check_reference.py decisions.csv
~~~

See [VALIDATION.md](VALIDATION.md) for recording observations, test results and outstanding hardware checks. The full recording is not redistributed.

## Build a standalone executable

Run **build.bat** on Windows x64. It installs build dependencies, runs the tests, bundles the image templates with PyInstaller and launches the packaged executable with --self-test. The output is **dist\RocketRacePC.exe**. The workflow at **.github/workflows/build.yml** performs these steps on Windows for pushes to main, pull requests and manual runs. Use a dedicated PC repository if publishing this project.

## Source and calibration

The Android reference was [SnowRun-Mobile at afc0303](https://github.com/Sprizas/SnowRun-Mobile/tree/afc0303a75034042cd54b244e9a153e025a9aced). RocketEngine and RocketSession informed the state transitions in rocketpc/engine.py. RocketVision, RocketObjects and RocketPilot informed the separate vision, gauge, objects and pilot modules. RocketStats informed the persisted metrics. The PC project uses its own input layer and templates. The previous Android exit delay is absent.

The PC HUD crops in rocketpc/assets and reduced PC fixtures in tests/fixtures come from the supplied video. The three android_*.png test strips are crops of the corresponding five, eight and twelve fixtures from the specified Android commit. The tests exercise visual detection, false ×12 rejection, window scales, steering, restart, stop and input failures. Space and night tests use synthetic hazard shapes. Changes to the game's art, language, camera, avatar or entrance may require recalibration.
