# VitalSense AI Voice Architecture

**Branch:** `feature/voice-engine`  
**Owner:** Moustafa Ibrahim — Voice AI and Backend Support  
**Status:** Voice baseline integrated in `feature/streamlit-app`; target-browser/device verification pending

## 1. Purpose

This document describes the architecture of the VitalSense AI Voice subsystem. The Voice subsystem classifies an input audio recording into one of four RAVDESS expression classes:

- `Neutral`
- `Happy`
- `Sad`
- `Angry`

The output is an audio-expression classification for an academic research prototype. It is not a medical diagnosis, mental-health assessment, or clinical result.

## 2. System context

```text
                    Current standalone scope

  WAV file path
       │
       ▼
  +------------------+
  | Voice API        |
  | analyze_voice()  |
  +------------------+
       │
       ▼
  +------------------+       +------------------+
  | Input decoding   | ----> | Quality checks   |
  +------------------+       +------------------+
                                      │
                                      ▼
                              +------------------+
                              | Feature engine   |
                              | 52 MFCC/delta   |
                              +------------------+
                                      │
                                      ▼
                              +------------------+
                              | Cached SVM model |
                              +------------------+
                                      │
                                      ▼
                              Structured result
```

## 3. Repository architecture

```text
src/
├── __init__.py
└── voice/
    ├── __init__.py       # Public analyze_voice export
    ├── config.py         # Sample rate, limits, labels and model paths
    ├── engine.py         # Public inference orchestration and result mapping
    ├── features.py       # RAVDESS-compatible 52-feature extraction
    ├── io.py             # PCM WAV decoding and input validation
    ├── model.py          # Process-level model cache
    └── quality.py        # Silence and clipping checks

models/
├── voice_model.joblib
└── voice_model_config.json

tests/
└── test_voice.py         # Unit and real-model integration tests

scripts/
└── benchmark_voice.py    # Cold/warm inference benchmark
```

## 4. Component responsibilities

| Component | Responsibility | Current status |
|---|---|---|
| `analyze_voice` | Public engine entry point | Implemented |
| `io.py` | Read supported WAV input, validate headers and duration | Implemented |
| `quality.py` | Detect silence, invalid samples and excessive clipping | Implemented; noise assessment pending |
| `features.py` | Resample and extract the frozen 52-feature vector | Implemented |
| `model.py` | Load trusted fitted SVM once per process | Implemented |
| `engine.py` | Connect decoding, quality, features and prediction | Implemented |
| Streamlit application | Capture/upload, user messages and result display | Integrated by Hagar; browser/device verification pending |
| Shared cleanup layer | Temporary-file lifecycle and deletion | Integrated and covered by app-layer tests |
| Model experiments | New features/models and actor-disjoint evaluation | Assignment 2; pending |

## 5. Input boundary

The first release accepts only tested 16-bit PCM WAV files. The agreed initial application limits are:

- Sample representation: mono, 16-bit PCM WAV
- Processing sample rate: 16 kHz
- Minimum duration: 2 seconds
- Maximum duration: 15 seconds
- Application upload limit: 10 MB
- MP3/M4A: not supported or claimed until decoder tests pass

The application creates a temporary file and passes its path to the engine. The Voice engine reads the path only. It must not delete, move, rename, or write next to the input file.

## 6. Audio processing architecture

### 6.1 Decode and normalize

1. Check that the path exists and is a regular non-empty file.
2. Require `.wav` for the current release.
3. Decode 16-bit PCM samples using the standard WAV reader.
4. Convert stereo input to mono by averaging channels.
5. Convert integer samples to finite floating-point values in approximately `[-1, 1]`.
6. Reject invalid, truncated, empty, too-short or overlong input.

### 6.2 Quality checks

The current baseline checks:

- Finite sample values
- Near-silence using RMS level
- Excessive clipping
- Duration limits

Noise-quality assessment remains a future task. It must be supported by fixtures and documented evidence before it becomes a hard rejection rule.

### 6.3 Feature extraction

The current model expects the verified RAVDESS baseline representation:

| Setting | Value |
|---|---:|
| Target sample rate | 16,000 Hz |
| Pre-emphasis | 0.97 |
| Window | 400 samples / 25 ms |
| Hop | 160 samples / 10 ms |
| FFT size | 512 |
| Mel filters | 40 |
| MFCC coefficients | 13 |
| Final vector | 52 values |

The vector contains the mean and standard deviation of 13 MFCC values and their first temporal differences.

### 6.4 Model inference

The deployed research baseline is a standardized, class-balanced RBF SVM. The fitted artifact is loaded with joblib through a process-level cache. The inference path never calls `.fit()` or performs training.

The model returns only a class label. Uncalibrated confidence probabilities are intentionally not returned.

## 7. Result architecture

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
    "status": "rejected",
    "expression": None,
    "quality": "low",
    "processing_time_s": 0.2,
    "error_code": "SILENT_AUDIO",
    "message": "Audio level is too low for analysis.",
}
```

The application owns user-facing wording. The engine returns short technical messages and never exposes stack traces or private paths.

## 8. Error architecture

| Condition | Status | Error code | Expression |
|---|---|---|---|
| Valid, acceptable audio | `success` | `null` | Supported class |
| Too-short audio | `rejected` | `TOO_SHORT` | `null` |
| Silent audio | `rejected` | `SILENT_AUDIO` | `null` |
| Low-quality audio | `rejected` | `LOW_SIGNAL_QUALITY` | `null` |
| Empty/corrupt/truncated audio | `error` | `INVALID_FILE` | `null` |
| Unsupported format | `error` | `UNSUPPORTED_FORMAT` | `null` |
| Unexpected engine failure | `error` | `PROCESSING_ERROR` | `null` |

No failure path fabricates an expression.

## 9. Application integration architecture — implemented baseline

```text
Hagar's Streamlit application
          │
          │ creates temporary file
          ▼
    analyze_voice(path)
          │
          ▼
    Voice result dictionary
          │
          ├── Voice result card
          ├── user-facing error message
          └── cleanup temporary file

Ziad's video engine runs independently through analyze_video(path).
One workflow must not erase or replace the result of the other workflow.
```

Hagar owns the temporary-file lifecycle, Streamlit state, result display, cleanup, and end-to-end testing. Moustafa owns Voice decoding, quality handling, features, model inference, engine tests, and Voice benchmarks.

The real Voice engine is loaded by the shared app wrapper when installed. Automated tests cover the real Voice engine through that wrapper, cleanup, and independent Voice/Video result states. The live browser recorder still needs a Chrome/device smoke test.

## 10. Security and privacy boundaries

- Do not commit raw audio, participant recordings, RAVDESS data or secrets.
- Do not use personal absolute paths in code or configuration.
- Keep raw media outside result history.
- The application must delete temporary media after processing, including failure and cancellation paths.
- Store only derived results if history is later implemented.
- Do not make diagnostic, clinical, employment or mental-health screening claims.

## 11. Assignment ownership

### Assignment 1

Standalone engine, preprocessing, quality checks, tests, benchmarking and reproducibility.

### Assignment 2

Actor-disjoint evaluation, feature/model experiments, metrics, confusion analysis and scientific limitations.

### Project integration follow-up

Target-browser/device verification, end-to-end latency evidence, final deployment check and project demonstration.
