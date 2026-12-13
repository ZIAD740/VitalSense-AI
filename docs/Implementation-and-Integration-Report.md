# VitalSense AI — implementation, integration, and deployment report

**Prepared:** 13 December 2026  
**Scope:** Hagar's app work, the shared Ziad team project, the current Voice baseline, integration evidence, and the separate website repository.

## Summary

The shared project combines Hagar's Streamlit application layer, Ziad's video engine, and the current WAV-only Voice baseline. The combined test suite passed **102 tests** in a clean Windows environment. Hagar also confirmed that the local Chrome Live Check captured video and returned a Voice result.

That is not the same as finishing Moustafa's model work or validating the production site. Moustafa's final voice-model file/work is still in progress. The currently checked-in model is an integration baseline only. The public website still uses the older deployment version; no new site deployment was made in this update.

## Repository roles

| Repository | Purpose | Current state |
|---|---|---|
| `ZIAD740/VitalSense-AI`, branch `main` | Shared team project for integrating the app and the team's other components | Updated through `a57b63e` (`Record successful local voice recording verification`). |
| `hagersalem/vitalsense-app`, branch `main` | Hagar's separate Streamlit website/deployment project | GitHub currently shows `754e3f3` (`Remove the demo warning banner`). It is the source configured for the public Streamlit app. |

These are separate repositories with separate purposes. The video engine belongs in the shared team project. Hagar's website repository remains the separate app/deployment copy.

## Hagar's application work

- Built the Streamlit workflows for video upload, voice upload, and browser Live Check capture.
- Added shared app contracts and engine wrappers so input validation, status mapping, timing, and error messages are handled consistently.
- Kept the Video and Voice workflows independent: a failure in one does not erase the other result.
- Added randomized temporary media files, cleanup after processing, and stale-file cleanup after interrupted sessions. The app does not trust uploaded filenames and does not expose stack traces or local file paths in user-facing errors.
- Added session history for derived result fields and developer/mock controls for local development.
- Removed the yellow demo-warning banner from Hagar's website repository `main` in commit `754e3f3`.
- Confirmed locally in Chrome that Live Check capture works and that a browser-recorded Voice input returns a result.

The manual browser confirmation is a smoke check. It does not establish the accuracy of every heart-rate result, performance on every phone/browser, or behavior on the hosted deployment.

## Ziad's video integration

The shared project includes the standalone `src/video` engine and YuNet face-detection model. The engine:

- Reads supported AVI, MP4, MOV, and WebM video files using observed frame timestamps.
- Detects a face, follows a consistent face across frames when possible, and extracts three RGB regions.
- Uses the CHROM pulse signal with a POS comparison and signal-quality checks before returning an estimated heart rate.
- Rejects short, malformed, low-quality, or face-insufficient video with structured statuses rather than fabricating a result.
- Keeps the input file under the caller's ownership; the app creates and deletes its own temporary copy.

The unit tests cover the signal processing, file/container checks, result contract, and failures. The combined real-engine integration test patches the video decoder to provide synthetic RGB observations. It proves the integration path and signal result on synthetic data; it does **not** replace a real captured WebM decode test on the deployment host.

## Moustafa's Voice work: current baseline only

The shared app currently integrates a WAV-only Voice baseline through `src.voice.analyze_voice(path)`. It accepts the documented PCM WAV path, checks quality, returns a structured expression result or a rejection/error, and does not return an uncalibrated confidence probability. The current baseline uses a cached model artifact and a 52-value MFCC/delta feature vector.

Hagar confirmed that a real browser-recorded Voice input returned a result locally. The standalone baseline handoff also records baseline tests and a benchmark. Those results describe the **current baseline**, not completion of Moustafa's final model work.

**Still open:** Moustafa's final voice-model file/work and its evaluation are not complete. Confirm the final artifact's redistribution rights before placing it in a deployment release. The current artifact must not be described as the final model.

## Combined verification and limits

- Shared test suite: **102 passed** in the clean Windows run recorded in the handoff documents.
- Voice baseline: the handoff records its standalone unit/integration checks and benchmark; these do not close Moustafa's remaining model work.
- Manual Chrome check: Hagar confirmed local Live Check video capture and a real browser-recorded Voice result.
- Automated live integration: checks independent results, cleanup, bad payload handling, and the real Voice baseline; the video decoder is substituted with synthetic frames in the combined real-engine test.
- Not verified as part of this report: a full 30-run end-to-end latency benchmark on the target host; live video decoder behavior on the deployed host; final model evaluation; final model redistribution permission; and the hosted site's end-to-end camera/microphone behavior.

No new tests were run while preparing this report.

## GitHub and published website status

- The shared team repository `ZIAD740/VitalSense-AI/main` is already updated through `a57b63e9eef0d1a54cc84057eed16363084ce127`. Its earlier integration commit is `5a4ad74` (`Integrate Ziad video engine and record Hagar handoff checks`).
- The public Streamlit address is [vitalsense-team19.streamlit.app](https://vitalsense-team19.streamlit.app/). The latest browser inspection recorded before this report showed the older demo/placeholder version there; the successful Chrome smoke check was on the local app.
- Hagar's local website candidate branch includes the app/Voice baseline update, with README status clarified in local commit `2a7ab95`. It has **not** been pushed to GitHub and has **not** changed the live website.
- The attempted site-repository branch push was rejected by the automatic approval review because that candidate contains Moustafa's unfinished model artifact while redistribution authorization and repository visibility were unresolved. The website repository page identifies it as private, but that does not settle whether the model artifact is ready or licensed for this deployment. No indirect push was made.
- Pushing an approved commit to `hagersalem/vitalsense-app/main` is what triggers the configured Streamlit redeploy. The current site candidate should stay out of `main` until its model/deployment scope is approved.

## Remaining checklist

- [ ] Moustafa completes the final voice-model file/work and its required evaluation.
- [ ] Confirm redistribution permission for the final model artifact.
- [ ] Decide which completed components belong in Hagar's website repository and which remain only in the shared team project.
- [ ] Validate the actual video decoder and both workflows on the hosted target, then record browser/device and latency evidence.
- [ ] After those items are resolved, promote the reviewed website candidate to the deployment repository's `main` and verify the public URL.

## Relevant files

- `streamlit_app.py` — Streamlit UI and workflows.
- `src/app/contract.py`, `src/app/engines.py`, `src/app/media.py`, `src/app/live.py` — app contract, engine dispatch, safe media lifecycle, and Live Check handling.
- `src/video/` — Ziad's video decoder and signal-processing engine.
- `src/voice/` and `models/voice_model*` — current Voice baseline only; not the final model release.
- `tests/` — application, Voice baseline, live integration, and video-engine checks.
- `docs/Voice-Handoff.md` and `docs/Moustafa-Hagar-Voice-Integration.md` — detailed contracts, handoff notes, and open checklist items.
