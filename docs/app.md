# VitalSense AI — Streamlit app (feature/streamlit-app)

Academic research prototype, not a medical device. Two independent workflows:
face video → estimated heart rate, and voice clip → vocal expression
(Neutral / Happy / Sad / Angry).

## Run locally

```powershell
python -m pip install -r requirements.txt
python -m streamlit run streamlit_app.py
```

Open http://localhost:8501. To open it on a phone on the same Wi-Fi, use the
"Network URL" Streamlit prints. Microphone recording in the browser needs
`localhost` or HTTPS, so on a phone, test voice by uploading a file until the app
is deployed with HTTPS.

## Tests

```powershell
python -m pytest -q
```

These cover R4 (workflow independence), R7 (temp media deleted, stale files swept)
and R9 (malformed, short, silent and crash inputs give actionable statuses), plus
contract normalisation and the R10 history.

## Latency (U12 / R5)

```powershell
python scripts/benchmark_latency.py --video path\to\face.mp4 --voice path\to\voice.wav
```

Runs 30 analyses per mode through the app's own code path and writes a report to
`docs/reports/`. With mock engines it only tests the app layer; re-run with the real
engines for R5 evidence.

## Layout

| Path | Owner | What |
|---|---|---|
| `streamlit_app.py` | Hagar | UI: tabs, consent, uploads, result cards |
| `src/app/contract.py` | Hagar | Status / error codes; validates engine output |
| `src/app/media.py` | Hagar (+Moustafa) | Upload checks, private temp files, deletion, sweeper |
| `src/app/engines.py` | Hagar (+Moustafa) | Calls engines, maps crashes to `PROCESSING_ERROR` |
| `src/app/messages.py` | Hagar (Tala reviews) | User-facing wording per error code |
| `src/app/mocks.py` | Hagar | **Mock engines with fake values**, used until real engines exist |
| `src/video/` | Ziad | Real video engine: must export `analyze_video(path)` |
| `src/voice/` | Moustafa | Real voice engine: must export `analyze_voice(path)` |
| `src/app/history.py` | Hagar | Optional session history, derived values only (R10) |
| `scripts/benchmark_latency.py` | Hagar | p50 / p95 latency report (U12, R5) |
| `docs/interface_contract.md` | all three | Contract draft to agree on |
| `docs/deployment.md` | Hagar | Local, phone-on-Wi-Fi and HTTPS hosting guide (U11) |
| `docs/test_logs/` | Hagar | Device compatibility and privacy / independence logs (U06, U10) |

## Swapping in a real engine

When `src/video/__init__.py` exports `analyze_video` (or `src/voice/__init__.py`
exports `analyze_voice`), `src/app/engines.py` picks it up automatically. The demo
banner and the mock controls for that workflow then disappear. No app change is
needed if the engine follows `docs/interface_contract.md`.

## Dev mode

`VITALSENSE_DEV=1` (the default) shows the sidebar's mock-outcome selectors and a
raw-results panel. Set `VITALSENSE_DEV=0` for demos.
