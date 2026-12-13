# Moustafa–Hagar Voice Integration Checklist

**Project:** VitalSense AI  
**Purpose:** Coordinate the Voice AI engine with the Streamlit application and shared backend  
**Status:** Standalone baseline complete; application integration pending contract agreement
**Owners:** Moustafa Ibrahim — Voice AI and backend support; Hagar — Streamlit and shared backend

## Current progress

Moustafa has implemented and tested the standalone baseline on `feature/voice-engine` without changing Hagar's application:

- [x] `src.voice.analyze_voice(path)` exists and works independently of Streamlit.
- [x] Browser-compatible PCM WAV decoding is implemented.
- [x] The verified 52-feature MFCC/delta pipeline is implemented.
- [x] The verified model artifact is loaded once per process.
- [x] No training occurs during inference and no confidence probability is returned.
- [x] Unit and real-model integration tests pass (`6 passed`).
- [x] Local benchmark completed: latest run measured approximately `0.761 s` cold inference and `0.017 s` warm mean inference on the development environment.
- [ ] Hagar confirms the final contract values and application lifecycle behavior.
- [ ] Streamlit integration and cleanup tests are still pending.

The current implementation and evidence are on the pushed `feature/voice-engine` branch. The benchmark is not an end-to-end phone or Streamlit latency result.

## Current delivery priority

The team will finish two independent Voice assignments before returning to full VitalSense application integration:

1. **Assignment 1:** standalone Voice engine, preprocessing, quality checks, tests and efficiency evidence.
2. **Assignment 2:** actor-disjoint Voice evaluation, controlled model experiments and scientific reporting.
3. **Later project track:** Streamlit integration, shared backend, cleanup, browser workflow and end-to-end testing.

The exact assignment briefs are not present in the repository, so this ordering is a working plan until the official requirements are provided.

## How to use this document

Moustafa and Hagar should agree on the open decisions before implementation starts. Once a decision is confirmed, update this file and check the related box. Shared contract changes should be agreed by both owners before code is changed.

The detailed engineering plan is available in [Moustafa.md](Moustafa.md).

## Message for Hagar

Hi Hagar,

I completed the Voice engineering analysis and documented the plan in `docs/Moustafa.md`.

The standalone `src/voice` baseline is now implemented and tested. Before we integrate it into the Streamlit application, I want to confirm the integration contract with you:

1. Should the first release support browser-recorded 16 kHz mono WAV only?
2. What minimum/maximum audio duration and file size should we use?
3. Should unreliable audio return `status="rejected"` with `quality="low"`?
4. Can we use the error codes `INVALID_FILE`, `UNSUPPORTED_FORMAT`, `TOO_SHORT`, `SILENT_AUDIO`, `LOW_SIGNAL_QUALITY`, and `PROCESSING_ERROR`?
5. Will the application create and delete temporary files while the Voice engine only reads them?
6. Should confidence probabilities remain excluded until calibration is completed?
7. Is your Streamlit branch available, and should I use `feature/voice-engine` for the Voice implementation?

The standalone milestone is complete: WAV support, cached model loading, no training during inference, honest failure states, independent tests, and a local benchmark are available on `feature/voice-engine`. After you confirm the contract, we can begin shared integration testing.

## Proposed integration contract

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

### Proposed statuses and error codes

| Status | Error code | Meaning |
|---|---|---|
| `success` | `null` | A supported expression was produced from acceptable audio |
| `rejected` | `TOO_SHORT` | The file is readable but shorter than the agreed minimum |
| `rejected` | `SILENT_AUDIO` | Audio is silent or nearly silent |
| `rejected` | `LOW_SIGNAL_QUALITY` | Audio quality is too poor for a reliable result |
| `error` | `INVALID_FILE` | Empty, corrupt, truncated or undecodable file |
| `error` | `UNSUPPORTED_FORMAT` | Format is not tested and supported by the release |
| `error` | `PROCESSING_ERROR` | Unexpected engine failure mapped by the application |

These names are proposed and must be confirmed before implementation.

## Decisions to confirm

| ID | Decision | Proposed default | Hagar's decision | Status |
|---|---|---|---|---|
| D1 | First supported format | Browser-recorded 16 kHz mono 16-bit PCM WAV | 16 kHz mono, 16-bit PCM WAV only for the first release; this matches the 5-second browser recording. M4A/MP3 stay unsupported until decoder tests pass. | Agreed for current baseline; integration pending |
| D2 | Minimum duration | Confirm from actual capture workflow; reject shorter input | 2 seconds minimum for uploaded WAV; the Live check produces a fixed 5-second voice clip. | Agreed for current baseline; integration pending |
| D3 | Maximum duration | Confirm application upload limit and engine limit | 15 seconds maximum for uploaded voice clips. | Agreed for current baseline; integration pending |
| D4 | Maximum file size | Confirm Streamlit/upload limit | 10 MB maximum per voice upload. | Agreed for current baseline; integration pending |
| D5 | Compressed audio | Do not claim MP3/M4A until decoder tests pass | Do not claim or process MP3/M4A in the first release; support them only after decoder and fixture tests pass. | Agreed for current baseline; integration pending |
| D6 | Quality failure | Return rejected, quality=low, expression=None | Yes: return status=rejected, quality=low, expression=null for unreliable audio. Use error with expression=null for invalid/unsupported input. | Agreed for current baseline; integration pending |
| D7 | Confidence | Do not return uncalibrated probabilities | Yes: omit confidence probabilities until calibrated with actor-disjoint validation. | Agreed for current baseline; integration pending |
| D8 | Input lifecycle | Hagar creates/deletes temporary files; Moustafa only reads | Yes: Hagar's app creates and deletes temporary files; the engine reads the supplied path only. | Agreed for current baseline; integration pending |
| D9 | Model loading | Load once per process; never train in inference | Yes: load the trusted model once per process; never train during inference. | Agreed for current baseline; integration pending |
| D10 | Voice branch | feature/voice-engine recommended | Use the existing feature/voice-engine branch for Moustafa's standalone engine. | Agreed for current baseline; integration pending |
| D11 | Streamlit branch | Use Hagar's existing branch when its ref is available | Integrate into Hagar's existing feature/streamlit-app branch after the standalone voice engine and contract are confirmed; keep video and voice calls independent. | Agreed for current baseline; integration pending |
| D12 | Timing boundary | Measure engine time separately from upload/UI/network time | Record engine-only processing_time_s separately from app total_time_s (upload/UI plus validation, execution and cleanup). | Agreed for current baseline; integration pending |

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

- [ ] Hagar passes a unique temporary local path to `analyze_voice`.
- [ ] Hagar maps engine statuses to user-facing messages.
- [ ] The Voice result card displays the output as an audio-expression classification, not a diagnosis.
- [ ] No uncalibrated confidence probability is displayed.
- [ ] Voice failure does not erase a successful Video result.
- [ ] Video failure does not erase a successful Voice result.
- [ ] Temporary media is deleted after success, rejection, exception and cancellation.

### Step 4 — Joint verification

- [ ] Valid WAV smoke test passes on Hagar's environment.
- [ ] Silent fixture returns `SILENT_AUDIO`.
- [ ] Short fixture returns `TOO_SHORT`.
- [ ] Corrupt fixture returns `INVALID_FILE`.
- [ ] Unsupported format returns `UNSUPPORTED_FORMAT`.
- [ ] Repeated calls confirm model caching and no training during inference.
- [ ] Engine time and end-to-end application time are recorded separately.
- [ ] Any claimed MP3/M4A support has a real decoder test and permitted fixture.

## Communication and change rules

- Moustafa owns Voice algorithm and model changes.
- Hagar owns Streamlit UI, shared session state and temporary-file lifecycle.
- Neither owner changes the other's algorithm or contract fields without agreement.
- Shared changes should be small, reviewable commits with test evidence.
- Do not commit RAVDESS data, participant media, secrets or personal paths.
- If a contract change is needed, update this document first, agree on it, then modify code.

## Handoff package from Moustafa to Hagar

- [ ] Voice branch and commit ID.
- [ ] `analyze_voice(path)` usage example.
- [ ] Supported-format and duration matrix.
- [ ] Error/status definitions.
- [ ] Model artifact/config/checksum and license/source information.
- [ ] Runtime dependency versions.
- [ ] One permitted smoke-test input or fixture instructions.
- [ ] Unit/integration test results.
- [ ] Warm/cold timing and memory benchmark.
- [ ] Known limitations and unsupported claims.

## Sign-off

| Owner | Name | Date | Signature/confirmation |
|---|---|---|---|
| Voice AI and backend support | Moustafa Ibrahim |  |  |
| Streamlit and shared backend | Hagar |  |  |

**Hagar's decisions (13 December 2026):** D1–D12 are answered above, based on the existing Streamlit branch and its interface contract. The standalone Voice engine and model are now present on `feature/voice-engine`; shared application integration and joint sign-off remain deferred until the two assignments are complete.

**Current decision:** Standalone Voice work may continue independently for Assignments 1 and 2. Full application integration remains deferred until the assignment work is complete and the open Hagar decisions are confirmed.
