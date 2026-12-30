# V2.0 validation

## What the evidence establishes

The V1 diagnostic log contains 26 Start requests, four button timeouts and eight focus-or-size interruptions. Five flight segments were logged. One ran for about one second before Score, and the final segment stops before a score screen. The remaining three reach Score. No ×8 or ×12 appears. The 153-frame phone clip shows a cursor arriving over Start about 2.3 seconds into the clip. It shows no flight and cannot prove delivery of Windows mouse events. Raw user videos and logs are excluded from distribution.

In a V1 stress test on 46 rescaled PC reference frames, changing the cached scale from 0.91 to 0.86 reduced ×12 readings from 15 to 1. A bad fit could count three gold stars but report 23% connected fill. This failure is reproducible. It does not establish a single cause for the player's five sessions.

The AHK checks cover the actual menu, button coordinates, active and inactive milestones, the cached-scale mismatch, damaged bars, the Android shaft crops, the rocket, ring geometry, clouds, synthetic night and space shapes, timers, click retries, controller signs, response estimation, hazards, statistics, focus recovery, emergency releases, preview rendering, diagnostic records and Win32 delivery to a local test window. The release Tests.txt records the Windows run.

## Original PC footage

The reference SHA-256 is acf5820c420ca680ec567d7b35bf1fedd022d00ea2fe7ed276146f40adfb5cdc. The V2 replay processed all 3,855 1920 × 1072 variable-rate frames, ending at presentation time 134.234 seconds. It used the real AHK decision logic with a simulated input recipient.

| Observation or proposal | Flight 1 | Flight 2 |
|---|---:|---:|
| Start | 1.268 s | 68.574 s |
| Flight recognized | 13.263 s | 79.582 s |
| First ×12 evidence | 53.338 s | 122.161 s |
| End | 53.397 s | 122.225 s |
| Confirmation interval | 59 ms | 64 ms |
| Yes | 55.568 s | 123.972 s |
| Rewards | 62.188 s | 130.188 s |

The replay found rocket candidates in 2,363 of 2,506 flight frames. This is coverage. Position accuracy and collections require independent labels. The near-full example with a dark top star held at ×8. The lobby flash before rewards did not authorize movement. Only one full return and restart is visible. The second reward sequence ends with the video. The recorded player achieved both ×12 results.

Local x64 AHK under Wine passed 258 assertions and the source dashboard smoke test. Full replay analysis and decisions averaged 41.8 FPS excluding FFmpeg decoding and CSV I/O. Seven flight observations took over 125 ms under load. Replay uses source timestamps. Live mode rejects stale frames. The fixture benchmark in Tests.txt loops through six flight scenes and excludes capture, GUI and input. Results vary with CPU and workload.

## Remaining live checks

Check click reception, backwards release, interruption recovery and actual steering on Windows with Roblox. Validate real night and space scenes, cosmetics, different graphics levels and monitor scaling. Force F9 during a hold, verify Alt-Tab recovery, and watch through the first restart. Compare at least ten consecutive cycles with unchanged settings, including failures, before using ×12 cycles per active hour to tune the pilot. Offline tests cannot establish the live rate or prove improvement in automated flight.
