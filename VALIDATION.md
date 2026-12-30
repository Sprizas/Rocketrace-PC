# Rocket Race PC verification

## Source material

The Android checkout was inspected at afc0303a75034042cd54b244e9a153e025a9aced. The desktop controller is independent. The [supplied PC recording](https://drive.google.com/file/d/12jCecGy8-CFdjgKnwrogWkNKGv83pIwb/view) was downloaded and checked against the Drive SHA-256 digest.

~~~text
acf5820c420ca680ec567d7b35bf1fedd022d00ea2fe7ed276146f40adfb5cdc
~~~

The source is 1920 × 1072 H.264 with variable frame timing. The replay consumed all 3,855 frames in presentation order. The last timestamp is 134.234 s. The PC tutorial shows W up, S down, A left and D right. The player independently confirmed those inputs. The recording establishes the controls and the HUD, but it does not measure Windows input delay.

## Observations and decisions

All values below are seconds on the original timeline. Proposals describe the commands the controller produced in detection-only replay. No input was sent.

| Event | First flight | Second flight |
|---|---:|---:|
| Proposed Start Race | 1.250 | 68.529 |
| Flying recognized | 13.172 | 79.480 |
| First ×12 reading with active top star | 53.338 | 122.161 |
| Proposed End Race | 53.397 | 122.225 |
| Validation interval | 0.059 | 0.064 |
| Proposed Yes | 55.568 | 123.972 |
| Rewards recognized | 62.188 | 130.188 |

The confirmation buttons appear at the recorded player's timing. The gap between an End proposal and Yes is not an added delay in the controller. No click was proposed between End and Yes in either race.

The first race includes a near-full bar with a dark ×12 star at 53.0 s. The detector stayed at ×8. The player reached the lobby briefly before the reward reveal, then opened a menu behind it. The controller waited until the menu was unobscured. The next Start was proposed at 68.529 s. The recording ends during the second reward reveal, so only one complete return and restart is visible. Backward movement after a clear, menu-free return is covered by state tests. The recorded second menu was already open when it cleared.

## Checks performed

- The Linux test run used CPython 3.12 with NumPy 2.2.6, OpenCV 4.12.0, PyAV 16.1.0 and PySide6 Essentials 6.8.3. Of 39 tests, 38 passed and the Win32 structure layout test was skipped. The Windows build workflow runs that test.
- The Qt dashboard launched offscreen. Tests exercised settings, image rendering, statistics persistence, duplicate and low-confidence readings, dark top stars, missing meter segments, cropped Android bars, PC controls, covered menus, aborted races, re-entry and stale input.
- The click targets were tested on resized PC frames at 640 × 360, 1280 × 720, 1920 × 1072 and 2560 × 1440. Separate tests simulated UI zoom and an ultrawide right anchor. Only the original recording represents real PC gameplay.
- A simulated input device verified key release on F9's stop path, focus loss, an exception during key dispatch, stalled capture and a capture error. No game process was controlled.
- The required direct Windows wheels were available for 64-bit Python 3.12. The build scripts and workflow are included. A Windows executable was not compiled or run on this Linux host.

## Offline timing

The final CPU replay took 204.3 s including video decoding, observation, controller decisions and CSV output. This is roughly 18.9 frames/s over the whole file. For the 2,506 frames classified as flight, median normalization, vision and decision time was 17.4 ms excluding decoding and CSV writing. A rocket location was returned on 2,355 flight frames. This is detection coverage, not measured position accuracy. The Windows capture and input loop has not been benchmarked. Sustained 30–60 processed FPS remains a hardware target.

## Limits and next checks on a Windows machine

The replay cannot change the path taken by the player. A tracked ring is a candidate, not proof it was collected. The two ×12 results belong to the recorded player. There is no measured live success rate or cycles-per-hour result for this controller yet. The daytime PC recording does not establish accuracy on nighttime or outer-space PC scenes. Night projectile and asteroid coverage includes synthetic images.

1. Run the Windows build and its packaged smoke test. Verify F8/F9 registration, client selection and cursor alignment in detection-only mode.
2. With the game unobstructed, verify S stops when the menu appears. Check F9 and focus loss during both walking and flight. Confirm the settings remain after restarting the program.
3. Observe one full automated return. Check that the progress indicator is gold before End, only the matching Yes is pressed, and rewards finish before walking.
4. Test at least ten consecutive cycles with the same window and camera. Compare completed ×12 cycles per active hour, failures, and time to ×12 before changing sensitivity. Repeat for other scales and environments. Store the settings used with each set of results.
