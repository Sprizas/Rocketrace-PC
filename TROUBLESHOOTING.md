# Troubleshooting

| Symptom | Check |
|---|---|
| Client missing | Open the desktop Roblox player and click Refresh. Reselect it after closing or replacing a window. |
| Waiting for focus | Keep the selected game unobstructed. A minimized, covered, frozen or changing client cannot authorize input. |
| No backwards movement | Check detection-only mode and face away from the entrance. F9 stops automatic resumption. Reposition near the pad and use F8 after the approach limit. |
| Start still visible | Check the logs for requested, dispatched, discarded or timed-out attempts. If the cursor reaches the button and dispatch succeeds, try 100 ms hold and record the result. Both apps should run without elevation. |
| ×12 label but no exit | An inactive top star is normal earlier in a race. Compare actual fill, activated stars and quality in the preview. Uncertain readings never trigger End. |
| Too many turns | Compare requested and dispatched keys with rocket and target positions. Check W goes up and S goes down. Change one sensitivity at a time. |
| Low FPS or stale frames | Disable the preview, reduce Roblox client size or use a 30 FPS limit. The controller rejects observations more than 125 ms old. |
| Auto-resume after switching away | Expected. Use F9 to latch a stop before leaving the game unattended. |
| Start button disabled after Stop | Press F8 with the selected client focused. |
| Power or security warning | Verify the release checksum and source. Do not disable system protections. |

**Export diagnostics** saves the current CSV. It includes local wall time, monotonic milliseconds, client geometry, frame timings, tracking data, HUD evidence, input delivery, recovery and stop reasons. Coordinates in button_client are analysis pixels. Click status entries use physical desktop pixels. Raw 0 means uncertain, HP -1 means unavailable. The live file rotates at approximately 8 MiB and retains one previous segment. Close the controller before copying files directly.

Snapshots are optional and off by default. They may contain chat or account text. Review files before sharing. For a useful live report, include settings, monitor scaling, whether the game was maximized, the diagnostic CSV and an optional screen recording that covers the issue.
