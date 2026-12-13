# Moustafa–Hagar Voice Integration Checklist

**Project:** VitalSense AI  
**Purpose:** Coordinate the Voice AI engine with the Streamlit application and shared backend  
**Status:** The current Voice baseline is integrated on the shared app branch; automated integration checks pass. Hagar confirmed a local Chrome Live video capture and Voice result. Moustafa's final voice-model file/work is still in progress, so the checked-in artifact is only a baseline for integration evidence. The public site still serves its older demo/placeholder version; final evaluation, model redistribution policy and Moustafa's sign-off remain open.
**Owners:** Moustafa Ibrahim — Voice AI and backend support; Hagar — Streamlit and shared backend

## Current progress

Moustafa implemented and tested the standalone baseline on `feature/voice-engine`; that code is now merged into Hagar's shared application branch:

- [x] `src.voice.analyze_voice(path)` exists and works independently of Streamlit.
- [x] Browser-compatible PCM WAV decoding is implemented.
- [x] The verified 52-feature MFCC/delta pipeline is implemented.
- [x] The verified model artifact is loaded once per process.
- [x] No training occurs during inference and no confidence probability is returned.
- [x] Unit and real-model integration tests pass (`6 passed`).
- [x] Local benchmark completed: latest handoff run measured approximately `0.912 s` cold inference, `0.025 s` warm mean and `0.033 s` warm p95; peak process RSS was approximately `160,084 kB` (not an isolated model footprint).
- [x] Hagar confirms D1–D12 and the application lifecycle contract for this release.
- [x] Streamlit invokes the real Voice engine through the shared temporary-file and result-normalization layer.
- [x] App-layer checks cover cleanup, workflow independence, timing boundaries, WAV-only validation and real-engine integration.
- [x] Combined shared-project and video-engine test suite passes: `102 passed` in a clean Windows environment.
- [x] Verify a real browser-recorded Voice result locally in Chrome; Hagar confirmed it worked on 13 December 2026.
- [ ] Verify the deployed version's recording flow. The public URL opens but still shows the older demo/placeholder engine; the integrated version on team `main` has not been deployed there.

The standalone Voice work remains on `feature/voice-engine` and is merged into `feature/streamlit-app` for team integration. The benchmark is not an end-to-end phone or Streamlit latency result.

## Current delivery priority

The shared application integration is in place for the current WAV baseline. Moustafa's final voice-model file and independent research assignments are still in progress; the integration result must not be presented as his finished model:

1. **Assignment 1:** standalone Voice engine, preprocessing, quality checks, tests and efficiency evidence.
2. **Assignment 2:** actor-disjoint Voice evaluation, controlled model experiments and scientific reporting.
3. **Project track (integrated baseline):** Streamlit/shared-backend integration and automated cleanup/workflow tests are complete; browser/device and end-to-end latency checks remain open.

The exact assignment briefs are not present in the repository, so this ordering is a working plan until the official requirements are provided.

## How to use this document

D1–D12 record the agreed current-release contract and implementation evidence. Agree on future shared-contract changes before changing the code.

The detailed engineering plan is available in [Moustafa.md](Moustafa.md).

## Integration outcome

The agreed WAV baseline is integrated into `feature/streamlit-app`. The app owns temporary-file creation and deletion; Voice and Video remain independent; confidence probabilities are not shown. Automated checks cover the integrated path. The live deployed site and target-device recording flow still need a separate smoke check.

## Agreed integration contract

### Ownership

| Area | Owner | Boundary |
|---|---|---|
| Streamlit pages and user workflow | Hagar | Capture/upload controls, user messages and result display |
| Temporary-file lifecycle | Hagar | Create unique temporary files, pass paths to engines, delete files after processing |
| Voice decoding and preprocessing | Moustafa | Read the supplied path; do not delete, rename or move it |
| Voice quality assessment | Moustafa | Return `rejected` when audio is not reliable enough |
| Voice feature extraction and model inference | Moustafa | Standalone Python code; no Streamlit import; no training during inference |
| Shared result/status mapping | Hagar + Moustafa | Agree field names and user-facing mappings together |
| Biomedical/health wording review | Tala | Review non-diagnostic wording and limitations where needed |

### Function

```python
from src.voice import analyze_voice

result = analyze_voice(audio_path)
```

The engine receives one readable local file path and returns a dictionary. It must not open a window, write next to the input, depend on a personal path, require the RAVDESS dataset, or require ground-truth labels during inference.

### Result schema

Successful result:

```python
{
    "status": "success",
    "expression": "Happy",
    "quality": "acceptable",
    "processing_time_s": 0.8,
    "error_code": None,
    "message": None,
}
```

Rejected or error result:

```python
{
    "status": "rejected",  # or "error"
    "expression": None,
    "quality": "low",      # or None when analysis did not start
    "processing_time_s": 0.2,
    "error_code": "SILENT_AUDIO",
    "message": "Audio level is too low for reliable analysis.",
}
```

The `message` is for technical logs. Hagar owns the user-facing wording and should not display stack traces or private file paths.

### Statuses and error codes

| Status | Error code | Meaning |
|---|---|---|
| `success` | `null` | A supported expression was produced from acceptable audio |
| `rejected` | `TOO_SHORT` | The file is readable but shorter than the agreed minimum |
| `rejected` | `SILENT_AUDIO` | Audio is silent or nearly silent |
| `rejected` | `LOW_SIGNAL_QUALITY` | Audio quality is too poor for a reliable result |
| `error` | `INVALID_FILE` | Empty, corrupt, truncated or undecodable file |
| `error` | `UNSUPPORTED_FORMAT` | Format is not tested and supported by the release |
| `error` | `PROCESSING_ERROR` | Unexpected engine failure mapped by the application |

These are the agreed current-release names. The app maps them to user-facing messages without exposing technical details.

## Confirmed decisions

| ID | Decision | Proposed default | Hagar's decision | Status |
|---|---|---|---|---|
| D1 | First supported format | Confirm browser recording format | 16 kHz mono, 16-bit PCM WAV only for the first release. M4A/MP3 stay unsupported until decoder tests pass. | Agreed; implemented |
| D2 | Minimum duration | Confirm from actual capture workflow; reject shorter input | 2 seconds minimum for uploaded WAV; the Live check produces a fixed 5-second voice clip. | Agreed; implemented |
| D3 | Maximum duration | Confirm application upload limit and engine limit | 15 seconds maximum for uploaded voice clips. | Agreed; implemented |
| D4 | Maximum file size | Confirm Streamlit/upload limit | 10 MB maximum per voice upload. | Agreed; implemented |
| D5 | Compressed audio | Do not claim MP3/M4A until decoder tests pass | Do not claim or process MP3/M4A in the first release; support them only after decoder and fixture tests pass. | Agreed; unsupported formats tested |
| D6 | Quality failure | Return rejected, quality=low, expression=None | Yes: return status=rejected, quality=low, expression=null for unreliable audio. Use error with expression=null for invalid/unsupported input. | Agreed; implemented |
| D7 | Confidence | Do not return uncalibrated probabilities | Yes: omit confidence probabilities until calibrated with actor-disjoint validation. | Agreed; implemented |
| D8 | Input lifecycle | Hagar creates/deletes temporary files; Moustafa only reads | Yes: Hagar's app creates and deletes temporary files; the engine reads the supplied path only. | Agreed; cleanup tested |
| D9 | Model loading | Load once per process; never train in inference | Yes: load the trusted model once per process; never train during inference. | Agreed; caching tested |
| D10 | Voice branch | feature/voice-engine recommended | Use the existing `feature/voice-engine` branch for Moustafa's standalone engine. | Agreed; merged |
| D11 | Streamlit branch | Use Hagar's existing branch when its ref is available | Integrate into Hagar's existing `feature/streamlit-app` branch; keep video and voice calls independent. | Agreed; implemented and tested |
| D12 | Timing boundary | Measure engine time separately from upload/UI/network time | Record engine-only `processing_time_s` separately from app `total_time_s` (upload/UI plus validation, execution and cleanup). | Agreed; tested |

## Integration sequence

### Step 1 — Contract agreement

- [x] Hagar reviews this document.
- [x] Moustafa and Hagar agree on D1–D12 for the current baseline.
- [x] Final error codes and result fields are frozen for the current baseline.
- [x] Branch names and shared-file ownership are confirmed.

### Step 2 — Standalone Voice baseline

- [x] Moustafa creates the agreed Voice feature branch from the latest `main`.
- [x] Moustafa implements `src/voice` for the first supported WAV format.
- [x] The model is loaded once per process.
- [x] Inference never trains and never imports Streamlit.
- [x] Valid audio returns one of `Neutral`, `Happy`, `Sad`, or `Angry`.
- [x] Invalid, silent, short and low-quality audio returns an honest rejection/error.
- [x] Moustafa provides a smoke test, model metadata, dependency versions and timing results.

### Step 3 — Hagar integration

- [x] Hagar passes a unique temporary local path to `analyze_voice`.
- [x] Hagar maps engine statuses to user-facing messages.
- [x] The Voice result card displays the output as an audio-expression classification, not a diagnosis.
- [x] No uncalibrated confidence probability is displayed.
- [x] Voice failure does not erase a successful Video result.
- [x] Video failure does not erase a successful Voice result.
- [x] Temporary media is deleted after success, rejection, exception and cancellation; stale files are swept after interruption/crash.

### Step 4 — Joint verification

- [x] A generated valid WAV passes through the real engine via Hagar's app wrapper.
- [x] The real engine rejects a silent fixture with `SILENT_AUDIO`.
- [x] A short WAV returns `TOO_SHORT`.
- [x] A corrupt WAV returns `INVALID_FILE`.
- [x] MP3 and M4A uploads return `UNSUPPORTED_FORMAT`.
- [x] Repeated calls confirm one model load; inference does not train.
- [x] Engine time and app total time are recorded separately.
- [x] An incomplete Live recorder payload produces visible `INVALID_FILE` result states instead of a silent return.
- [x] MP3/M4A support is not claimed; decoder/fixture tests are required before enabling either format.

These automated checks pass in the combined integration (`102 passed`, including the Voice/video payload path). Hagar confirmed local Chrome Live video capture and Voice result work. The deployed app still shows the older demo/placeholder engine; the tested integration is not deployed there.

## Communication and change rules

- Moustafa owns Voice algorithm and model changes.
- Hagar owns Streamlit UI, shared session state and temporary-file lifecycle.
- Neither owner changes the other's algorithm or contract fields without agreement.
- Shared changes should be small, reviewable commits with test evidence.
- Do not commit RAVDESS data, participant media, secrets or personal paths.
- If a contract change is needed, update this document first, agree on it, then modify code.

## Handoff package from Moustafa to Hagar

- [x] Voice branch and commit ID (`feature/voice-engine`, baseline commit `4b3d970`).
- [x] `analyze_voice(path)` usage example.
- [x] Supported-format and duration matrix.
- [x] Error/status definitions.
- [x] Model artifact/config/checksum and research dataset source/license are recorded in `docs/Voice-Handoff.md`; model artifact redistribution policy still needs confirmation before public deployment.
- [x] Runtime dependency versions.
- [x] Reproducible generated WAV smoke-test instructions in `tests/test_voice.py`.
- [x] Unit/integration test results.
- [x] Warm/cold timing and process memory benchmark are recorded in `docs/Voice-Handoff.md`; the RSS includes the interpreter and imported ML libraries.
- [x] Known limitations and unsupported claims.

## Sign-off

| Owner | Name | Date | Signature/confirmation |
|---|---|---|---|
| Voice AI and backend support | Moustafa Ibrahim |  |  |
| Streamlit and shared backend | Hagar |  |  |

**Hagar's implementation update (13 December 2026):** D1–D12 are answered above. The current Voice baseline is integrated with Ziad's video engine on the tested shared branch. The combined suite passed 102 tests; Hagar confirmed local Chrome Live video capture and a real browser-recorded Voice result work. Moustafa's final model file/work is not complete, so those checks validate the present baseline only. The public site still runs the older demo/placeholder version. Model evaluation, redistribution policy and final handoff sign-off remain open.

**Current decision:** The WAV-only application integration, automated checks, and local browser Voice baseline test are complete on the shared feature branch. Moustafa's final model file/work, Assignments 1 and 2, model artifact redistribution confirmation, deployment of the tested integration and owner sign-off remain open. Do not call the baseline a final model or publish the artifact until the model is complete and redistribution is cleared.
