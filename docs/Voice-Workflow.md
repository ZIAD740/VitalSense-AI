# VitalSense AI Voice Workflow

**Branch:** `feature/voice-engine`  
**Owner:** Moustafa Ibrahim — Voice AI and Backend Support  
**Status:** Standalone workflow tested; tone experiment workflow implemented; application workflow deferred

## 1. Workflow goals

The Voice workflow must:

- Accept a supported local audio path.
- Never train during inference.
- Load the fitted model once per process.
- Reject unreliable audio instead of fabricating a prediction.
- Return a stable result dictionary.
- Work independently of Streamlit.
- Preserve actor-disjoint evaluation for research experiments.

## 2. Standalone inference workflow

```text
START
  │
  ▼
Receive local audio path
  │
  ▼
Check path and file size
  │
  ├── invalid/missing ──> INVALID_FILE
  │
  ▼
Check extension and WAV structure
  │
  ├── unsupported format ──> UNSUPPORTED_FORMAT
  ├── corrupt/truncated ──> INVALID_FILE
  │
  ▼
Decode PCM samples
  │
  ▼
Convert to mono and normalize
  │
  ▼
Check duration
  │
  ├── below 2 seconds ──> TOO_SHORT
  ├── above 15 seconds ──> INVALID_FILE
  │
  ▼
Run audio-quality checks
  │
  ├── silent ──> SILENT_AUDIO
  ├── excessive clipping/low quality ──> LOW_SIGNAL_QUALITY
  │
  ▼
Resample to 16 kHz
  │
  ▼
Extract 52 MFCC/delta features
  │
  ├── invalid features ──> LOW_SIGNAL_QUALITY
  │
  ▼
Load cached SVM model
  │
  ▼
Predict supported expression
  │
  ├── unexpected model result ──> PROCESSING_ERROR
  │
  ▼
Return structured success result
  │
  ▼
END
```

## 3. Detailed step sequence

### Step 1 — Receive input

The caller passes a readable local path:

```python
from src.voice import analyze_voice

result = analyze_voice("recording.wav")
```

The engine does not trust the original upload filename beyond the agreed supported format. In the future application workflow, Hagar will create the temporary path.

### Step 2 — Validate the file

The engine checks that the file exists, is non-empty, is a supported WAV, and contains complete 16-bit PCM data. MP3 and M4A are rejected as unsupported until separately validated.

### Step 3 — Decode and normalize

The samples are decoded into finite floating-point values. Stereo recordings are mixed to mono. The duration is checked against the agreed 2–15 second engine limits.

### Step 4 — Assess quality

The current workflow rejects near-silent recordings, invalid sample arrays, and recordings with excessive clipping. A future noise-quality rule must be tested against controlled fixtures before being enabled.

### Step 5 — Extract features

Audio is resampled to 16 kHz. The pipeline applies pre-emphasis, 25 ms frames, 10 ms hops, a 512-point FFT, 40 mel filters, 13 MFCCs, first differences, and mean/standard-deviation aggregation into 52 values.

### Step 6 — Infer

The fitted RBF SVM is loaded once per process. The engine calls prediction only. It does not train, tune, calibrate, or access ground-truth labels during inference.

### Step 7 — Return result

The engine returns plain Python values with the following fields:

```text
status
expression
quality
processing_time_s
error_code
message
```

On any expected failure, `expression` is `None`.

## 4. Research evaluation workflow

```text
Official RAVDESS archive
          │
          ▼
Select audio-only speech and four labels
          │
          ▼
Extract frozen 52-feature representation
          │
          ▼
Group by actor ID
          │
          ▼
Six actor-disjoint folds, seed 19
          │
          ▼
Fit preprocessing/model only on training actors
          │
          ▼
Generate one out-of-fold prediction per recording
          │
          ▼
Compute metrics and confusion matrix
          │
          ▼
Freeze deployment artifact only after evaluation
```

The research workflow is separate from live inference. The live engine never needs the RAVDESS archive, actor IDs, or reference labels.

### 4.1 Tone-model experiment workflow

The tone experiment is research-only and does not replace the live baseline until its
results are reviewed:

```text
Authorized RAVDESS ZIP
          │
          ▼
Extract baseline 52 features and 41 tone features
          │
          ▼
Six actor-disjoint folds, seed 19
          │
          ├── baseline MFCC/delta + SVM
          └── MFCC/delta + tone + SVM
                    │
                    ▼
Compare Macro F1, fold variance, class metrics and confusion matrices
```

Run it only when the authorized archive is available:

```bash
.venv/bin/python scripts/run_tone_experiment.py \
  --archive /path/to/Audio_Speech_Actors_01-24.zip
```

The runner verifies the expected archive checksum by default, asserts that actor groups
do not overlap between training and test folds, and writes derived results under the
ignored `results/tone_experiment/` directory. It does not alter the production model.

## 5. Testing workflow

### Unit tests

Unit tests cover:

- 52-feature vector shape and finite values
- Silence rejection
- Short-file rejection
- Stereo-to-mono decoding
- Result schema and supported expression values
- Repeated calls using the cached model

### Integration test

The integration test creates a valid 3-second PCM WAV fixture and runs the real fitted model through `analyze_voice`. It verifies that the complete standalone path returns a valid result schema and a supported expression when successful.

### Efficiency workflow

Run:

```bash
.venv/bin/python scripts/benchmark_voice.py
```

The benchmark generates a temporary 3-second WAV, measures one cold inference, then measures ten warm calls. It does not commit the generated audio.

Latest local measurements:

- Cold inference: approximately `0.761 s`
- Warm mean: approximately `0.017 s`
- Warm p95: approximately `0.027 s`

These measurements are development-environment results, not phone or Streamlit end-to-end results.

## 6. Deferred application workflow

```text
Hagar captures/uploads audio
          │
          ▼
Hagar creates unique temporary file
          │
          ▼
Hagar calls analyze_voice(path)
          │
          ├── success ──> display expression card
          ├── rejected ─> display retry/action message
          └── error ────> display processing/input message
          │
          ▼
Hagar deletes temporary media
          │
          ▼
Keep derived result only, if history is enabled
```

The Voice and Video workflows must be independent:

| Scenario | Expected behavior |
|---|---|
| Voice succeeds, Video succeeds | Display both results |
| Voice fails, Video succeeds | Display Video result and Voice failure |
| Voice succeeds, Video fails | Display Voice result and Video failure |
| Both fail | Display two independent failure states |

## 7. Assignment workflow

### Assignment 1 — Engine and evidence

1. Run unit/integration tests.
2. Run the benchmark.
3. Document supported formats and error behavior.
4. Document model artifact/configuration and dependencies.
5. Complete noise-quality fixture design.
6. Prepare the standalone engineering report.

### Assignment 2 — Evaluation and improvement

1. Reproduce the verified baseline.
2. Freeze actor-disjoint folds and seed 19.
3. Run controlled feature experiments.
4. Run controlled model comparisons.
5. Record metrics, fold variance and limitations.
6. Select or reject a candidate model based on predefined evidence.
7. Prepare the evaluation report.

### Later project track — Application integration

1. Confirm Hagar's final integration contract.
2. Integrate the Voice engine into Streamlit.
3. Test temporary-file cleanup.
4. Test browser-recorded WAV input.
5. Test independent Video/Voice states.
6. Measure application-level timing.
7. Complete final project demonstration.

## 8. Current blockers and required inputs

No user input is required for the current standalone baseline. For later work, the useful inputs are:

- Official Assignment 1 requirements
- Official Assignment 2 requirements
- A permitted browser-recorded WAV fixture, if available
- Hagar's Streamlit integration test environment
- Final assignment report format and submission deadline
