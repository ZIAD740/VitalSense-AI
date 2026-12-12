# Device compatibility and end-to-end timing log (U06, U12, R5)

Fill one row per device/browser. "End-to-end" is a stopwatch time from tapping
**Analyse** to the result card appearing (agreed starting point; includes upload).
Server-side timing comes from `scripts/benchmark_latency.py`.

Engines used: video = `MOCK / real @ commit ____`, voice = `MOCK / real @ commit ____`

| # | Date | Tester | Device / OS | Browser + version | Connection (localhost / Wi-Fi / HTTPS host) | Gallery video upload works | MP4 / MOV / AVI accepted | Audio upload works | Live check (camera + mic) works | Mic permission: deny → message clear | End-to-end video (s) | End-to-end voice (s) | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | | | Windows laptop | Chrome | localhost | | | | | | | | |
| 2 | | | Android phone | Chrome | Wi-Fi | | | | n/a over HTTP | | | | |
| 3 | | | iPhone | Safari | Wi-Fi | | | | n/a over HTTP | | | | |
| 4 | | | | | | | | | | | | | |

R5 needs **≥ 30 runs per mode** on the declared phone, network and backend. Record the
30 individual end-to-end times in a separate sheet and copy p95 here:

| Mode | Device + network + backend | Runs | p95 (s) | Target | Pass |
|---|---|---|---|---|---|
| Video | | | | ≤ 30 s | |
| Voice | | | | ≤ 3 s | |
