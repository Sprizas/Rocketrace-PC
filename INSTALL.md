# Rocket Race PC V2.0 installation

1. Download **RocketRacePC.exe** from the [V2.0 prerelease](https://github.com/Sprizas/Rocketrace-PC/releases/tag/v2.0.0). The Windows ZIP includes the same executable with guides. Extract the ZIP before launching.
2. Run as a standard Windows 10 or 11 x64 user. No Python, AutoHotkey installation or additional runtime is needed. The build is unsigned. Verify its SHA-256 against SHA256SUMS.txt before opening.
3. Open Roblox and enter Pets Universe. Stand facing away from the Rocket Race pad so S walks onto it. An open race menu also works.
4. Open the dashboard, refresh the list and choose the correct client. Keep its full game area visible. Use a landscape client of at least 640 × 360. Windowed or maximized is fine.
5. For a first check enable **Detection only** and **Debug preview**. Focus Roblox and press F8. Examine the overlays with the dashboard beside the game. This mode sends no input.
6. Press F9. Turn detection only off and leave automatic restart on. Return to Roblox and press F8. Watch the first entrance, Start, flight, confirmation and reward return.
7. F9 or Stop releases held inputs. After a manual stop use F8 to restart. Alt-Tab only suspends the macro. It automatically resumes after focus and HUD verification.

Keep the selected client visible on one or more monitors. Avoid covering game controls with the dashboard. Keep both programs at the same ordinary privilege level. Use the Statistics tab to compare runs. To uninstall, close the macro and delete the executable. Settings and logs remain under %LOCALAPPDATA%\RocketRacePC\V2 until removed.
