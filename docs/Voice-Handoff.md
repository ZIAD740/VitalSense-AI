# Voice Engine Handoff Evidence

**Owner:** Moustafa Ibrahim — Voice AI and Backend Support  
**Branch:** `feature/voice-engine`  
**Consumer:** Hagar's Streamlit/shared-backend branch  
**Status:** The current Voice baseline is integrated and automated shared-app checks pass. Hagar confirmed local Chrome Live video capture and a real browser-recorded Voice result work. Moustafa's final voice-model file/work is still in progress; do not treat the checked-in baseline as final or deploy it as the final model. Final model evaluation and redistribution sign-off remain open. The public site still serves an older demo/placeholder version.

## 1. Purpose

This document is the handoff record for the current standalone Voice baseline. It
collects the information Hagar needs to invoke and verify the engine without importing
Streamlit or the research dataset.

The Voice engine is an academic expression-classification component. It is not a
medical, clinical or mental-health diagnostic system.

## 2. Public interface

```python
from src.voice import analyze_voice

result = analyze_voice("recording.wav")
```

The function receives one readable local path and returns a plain Python dictionary with:

```text
status
expression
quality
processing_time_s
error_code
message
```

The application owns temporary-file creation and deletion. The Voice engine only reads
the supplied path and does not delete, move, rename or write beside it.

## 3. Supported first-release input

| Requirement | Current value | Evidence/status |
|---|---:|---|
| Container | WAV | Implemented and tested |
| Encoding | 16-bit PCM | Implemented and tested |
| Channels | Mono; stereo is mixed to mono | Implemented and tested |
| Processing sample rate | 16 kHz | Implemented and tested |
| Minimum duration | 2 seconds | Implemented and tested |
| Maximum duration | 15 seconds | Implemented and tested |
| Application upload limit | 10 MB | Application contract; verify in Hagar's deployment |
| MP3/M4A | Unsupported | Must not be claimed in the first release |

The browser Live check is expected to convert the recording to 16 kHz mono 16-bit PCM
WAV before calling the engine.

## 4. Model and feature artifact

The deployed baseline uses the checked-in files:

- `models/voice_model.joblib`
- `models/voice_model_config.json`

The model is a standardized, class-balanced RBF SVM with `C=10` and `gamma=scale`.
The feature vector has 52 values: mean and standard deviation for 13 MFCC coefficients
and their first temporal differences.

The configuration records the research source as RAVDESS at
`https://doi.org/10.5281/zenodo.1188976` and the dataset license as `CC BY-NC-SA 4.0`.
The source and license refer to the research dataset; they do not automatically define
redistribution rights for every generated model artifact. Confirm the final model
redistribution policy before public deployment.

## 5. Integrity and dependency evidence

| Artifact | SHA-256 |
|---|---|
| `models/voice_model.joblib` | `4e08ef27db2ac4a0ede87d51a60c8c8aac0ac3b5ed2af6e79941612c4f332660` |
| `models/voice_model_config.json` | `d420414e7af0cae446a262e9b1c07333a9f62fccb7bb21f3edcd31cde0211427` |

The local isolated environment uses the pinned versions in `requirements.txt`, including
`scikit-learn==1.9.1` and `joblib==1.6.0`. Hagar should run the application with the
same dependency lock where possible.

## 6. Verification evidence

Commands run on 13 December 2026 from `feature/voice-engine`:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check src tests scripts/benchmark_voice.py
.venv/bin/python scripts/benchmark_voice.py
/usr/bin/time -v .venv/bin/python scripts/benchmark_voice.py
```

Results:

- Unit and real-model integration tests: `6 passed`.
- Ruff: all checks passed.
- Benchmark status: `success`.
- Cold inference: approximately `0.912 s` in the latest timed run.
- Warm mean inference: approximately `0.025 s` in the latest timed run.
- Warm p95 inference: approximately `0.033 s` in the latest timed run.
- Maximum resident set size: approximately `160,084 kB` for the complete benchmark process.

The memory value includes the Python interpreter and imported numerical/ML libraries. It
is not an isolated model-footprint measurement. Timing and memory will vary by operating
system, CPU, Python build and deployment configuration.

## 7. Expected failure behavior

The engine must never fabricate an expression. Expected failures return a structured
result with `expression=None`:

| Condition | Status | Error code |
|---|---|---|
| Silent or nearly silent audio | `rejected` | `SILENT_AUDIO` |
| Too-short readable audio | `rejected` | `TOO_SHORT` |
| Unreliable quality | `rejected` | `LOW_SIGNAL_QUALITY` |
| Empty, corrupt or truncated file | `error` | `INVALID_FILE` |
| MP3, M4A or another unsupported format | `error` | `UNSUPPORTED_FORMAT` |
| Unexpected processing failure | `error` | `PROCESSING_ERROR` |

No uncalibrated confidence probability is returned.

## 8. Hagar verification checklist

- [x] Pull the latest `feature/streamlit-app` changes (integrated at `a336974`).
- [x] Run the combined shared-project test suite in a clean Windows environment (`102 passed`).
- [x] Upload a valid browser-recorded WAV and confirm a structured Voice result; Hagar confirmed the local Chrome Live recording returned a result.
- [x] Cover silent, short and corrupt WAV handling in the automated shared-app tests.
- [x] Cover MP3 and M4A rejection without claiming support in the automated shared-app tests.
- [x] Cover temporary-file cleanup after success, rejection and engine exceptions in the automated shared-app tests.
- [x] Cover Voice/Video result independence and separate engine/application timing in the automated shared-app tests.
- [ ] Verify the deployed version's recording flow; the public URL opens, but it still shows the earlier demo/placeholder engine. The tested integration is on team `main` and has not been deployed to that site.

## 9. Remaining ownership and sign-off

Moustafa owns Voice decoding, quality handling, feature extraction, model inference,
standalone tests and Voice benchmarks. Hagar owns Streamlit capture/upload behavior,
temporary-file lifecycle, user-facing messages, shared state and deployment verification.

The current baseline is technically integrated and automated checks pass. Hagar confirmed
a real local browser-recorded Voice result. Moustafa's final voice-model file/work is not
complete, and deployed-version verification and confirmation of model artifact
redistribution policy remain open. The baseline result is integration evidence, not final
model completion or public-release approval.

## 10. Request to Hagar

Please verify the checklist in this document on `feature/streamlit-app` and report the
results in the shared Git work or integration notes. In particular, confirm:

1. A browser-recorded 16 kHz mono 16-bit WAV reaches `analyze_voice(path)` successfully.
2. Silent, short, corrupt, MP3 and M4A inputs return the agreed statuses/error codes.
3. Temporary files are removed after success, rejection and exceptions.
4. Voice and Video results remain independent when one engine fails.
5. Engine time and application total time are recorded separately.
6. The target browser/device and deployed application behave as expected.

No Voice code change is required from Hagar for this verification unless a failing test
identifies a contract or application integration issue. Please include the environment,
test inputs, pass/fail result and any error details in the response.

### Hagar's verification update — 13 December 2026

- The full shared integration and Ziad's video engine were combined on a local test branch.
- The combined suite passed 102 tests in a clean Windows environment.
- Hagar confirmed the local Chrome Live video capture and Voice result worked. The public URL opens but still shows the older demo/placeholder version; the tested integration has not been deployed there.
- The public deployment remains blocked on the model artifact redistribution policy recorded in Section 4; no public deployment was made.
