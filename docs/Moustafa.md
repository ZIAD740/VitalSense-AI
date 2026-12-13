# Moustafa Ibrahim — Voice AI & Backend Support Engineering Plan

**Project:** VitalSense AI — Video & Voice Health Monitoring  
**Role:** Voice AI & Backend Support Engineer  
**Plan status:** Standalone Voice baseline integrated on `feature/streamlit-app`; broader research, browser/device validation and some handoff evidence pending
**Prepared:** 13 December 2026

## Evidence status and reading scope

**Status update (13 December 2026):** The repository audit below describes the state before the Voice and Streamlit feature branches were combined. Since that audit, the shared integration branch includes the Streamlit app, Voice engine, agreed interface contract, WAV-only upload handling, and automated integration/cleanup tests. The deployed site and target-device/browser recording flow have not been re-verified.

This plan separates verified facts from recommendations. Verified facts are based on the current repository, Git history, the extracted `VitalSense_Moustafa_Voice_20261213_165527.zip`, the two supplied Assignment 2 reports, `work plan.pdf`, and the supplied interface-contract draft.

The ZIP was extracted to a temporary workspace for review. It contains the Voice experiment code, model artifact, configuration, metrics, predictions, split manifest, figures, logs, traceability files, `A2 Final report.docx`, `work plan.pdf`, and review snapshots. The external reference directory also contains `VitalSense_Assignment2_Analysis.docx` and `VitalSense_Interface_Contract_and_Recommendationssssssssss.docx`. No PDF text extractor was installed, so `work plan.pdf` was read by decoding its ReportLab streams; all 14 pages were reviewed.

Still missing or unverified:

- The integrated app and engine are on `feature/streamlit-app`; no deployed-site or physical-device/browser recording smoke test has been verified.
- No FastAPI service, MP3/M4A decoder fixtures, or evidence-backed audio-quality acceptance dataset is included. MP3/M4A remain unsupported.
- The RAVDESS archive and raw datasets are outside the repository and were not copied into it. The extracted evidence bundle contains derived metadata/results and a trusted `voice_model.joblib`, not the source dataset.
- Automated app-layer cleanup and workflow-independence tests are present; live-phone privacy, browser, deployment, and end-to-end latency checks remain unverified.
- The final report states that institutional review/ethics approval or exemption is not documented for new participant recordings.

## 1. Project overview

VitalSense AI is an academic, non-diagnostic prototype with two independent analysis paths:

1. A video/rPPG path owned by Ziad, with biomedical validation by Tala.
2. A voice-expression path owned by Moustafa, with backend and application integration support for Hagar.

The voice scope currently supported by the research evidence is four RAVDESS acted-speech expression classes: `Neutral`, `Happy`, `Sad`, and `Angry`. The output must be described as a classification of an audio sample, not a diagnosis or mental-health assessment.

The first engineering objective is a reliable, standalone baseline integration. Model-improvement experiments come after the engine can decode a browser-compatible WAV, validate quality, load the trusted model once, return the agreed result schema, and fail honestly.

## 2. Existing architecture analysis

### Repository architecture — verified

The current `main` branch is a small Python repository focused on UBFC-rPPG/video work:

- `scripts/extract_subject.py` extracts one video/reference subject from an external archive.
- `scripts/inspect_subject.py` inspects video and ground-truth metadata.
- `scripts/test_video_reading.py` checks full AVI decoding using OpenCV MSMF.
- `scripts/test_face_detection.py` and `scripts/test_roi_selection.py` exercise YuNet and rectangular face-relative ROIs.
- `scripts/extract_rgb_signals.py` extracts forehead/cheek RGB traces.
- `scripts/estimate_heart_rate.py` applies GREEN filtering and FFT heart-rate estimation.
- `models/face_detection_yunet_2023mar.onnx` is the only tracked model.
- `requirements.txt` contains video/scientific Python dependencies but no `scikit-learn`, `joblib`, `librosa`, audio decoder, Streamlit, or FastAPI dependency.

The repository does not currently contain application code, `src/video`, `src/voice`, shared backend code, test modules, or tracked documentation under `docs/`.

### Git branches and history — verified

The clone contains `main`, `origin/main`, and the remote HEAD pointing to `origin/main`. There is no `feature/streamlit-app` ref to inspect in this clone. The latest commits add YuNet and the video/rPPG scripts; no Voice code is in the Git history. Existing work is untouched.

### Proposed target architecture — recommendation

```text
Browser / Streamlit (Hagar)
        │ temporary local path; app owns lifecycle
        ├── analyze_voice(path)  ──> audio validation ──> features ──> cached model ──> result dict
        └── analyze_video(path)  ──> Ziad's independent video engine
                         │
                 shared status/error contract
                         │
              derived result only; raw file cleanup by app
```

The Voice engine must be a plain Python package and must not import Streamlit, depend on the UI, train at inference time, require reference labels, or delete the input file. The application owns temporary-file creation and cleanup. A separate FastAPI service is not required for the initial baseline unless the team later approves that architecture.

## 3. Current implementation status

| Area | Verified status | Consequence |
|---|---|---|
| Voice research | The supplied evidence bundle contains reproducible extraction/evaluation code, metrics, predictions, split manifest, config and fitted model; the actor-disjoint improvement work is still open | Preserve the baseline and keep research conclusions within the evidence |
| Voice inference API | `src.voice.analyze_voice(path)` is implemented; the model is cached per process and inference does not train | Shared app calls the real engine when installed |
| Audio preprocessing | PCM WAV decoding, duration checks and quality checks are implemented; the app accepts WAV only, 2–15 seconds and up to 10 MB | MP3/M4A remain unsupported; evidence-backed noise thresholds remain open |
| Model loading | Trusted project-relative artifact and config are present with recorded checksums | Source/license provenance still needs documentation |
| Streamlit/backend | Integrated on `feature/streamlit-app`; the app owns temporary paths and cleanup | Browser/device and deployed-site checks remain open |
| Tests | Shared suite: `64 passed` with scikit-learn `1.9.1` and joblib `1.6.0`; includes a real-model app-wrapper smoke test and cleanup/independence checks | Automated integration is covered; live browser/device validation is not |
| Deployment | Not re-verified on the deployed site | No support claim for MP3/M4A until decoder tests pass |

## 4. Team responsibilities and my exact scope

| Member | Responsibility boundary |
|---|---|
| Ziad | Video AI engine: face/video decoding, face detection, ROI/RGB/rPPG inference and video benchmarks |
| Moustafa | Voice AI engine, audio preprocessing/decoding, audio-quality assessment, feature extraction, Voice model training/evaluation, model optimization/deployment, inference API, backend integration support, testing and benchmarking |
| Hagar | Streamlit application, shared file/session/deletion layer, UI states, integration and deployment workflow |
| Tala | Biomedical validation, reference audit, signal-quality methodology, scientific limitations and health-related wording review |

My scope includes the following concrete ownership:

- Maintain the RAVDESS data/evaluation protocol and actor-disjoint evidence.
- Build/test audio decoding and normalization, beginning with browser-recorded 16 kHz mono 16-bit PCM WAV.
- Define evidence-backed quality checks for silence, duration, clipping, invalid values, excessive noise and unsupported/corrupt input.
- Preserve and reproduce the 52-feature MFCC/delta baseline before changing features.
- Train/evaluate candidate models offline only; never train during inference.
- Package the selected model, feature configuration, class order, dependency versions and license/source information.
- Implement `from src.voice import analyze_voice` and its result/error contract after approval.
- Help Hagar with temporary-file handling, exception/status mapping, cleanup tests, workflow independence and timing benchmarks.

Out of scope: owning Streamlit screens, changing Ziad's video algorithm, making medical claims, collecting participant data without approval, or silently converting a failed/unsupported analysis into a prediction.

## 5. Existing model and dataset analysis

### RAVDESS evidence — verified

The official audio-only RAVDESS archive checksum recorded in the evidence is `bc696df654c87fed845eb13823edef8a`. It contains 1,440 WAV files; the selected subset contains 672 recordings from 24 actors:

| Class | Recordings |
|---|---:|
| Neutral | 96 |
| Happy | 192 |
| Sad | 192 |
| Angry | 192 |
| Total | 672 |

All selected files are recorded at 48 kHz. The evidence reports 671 mono and 1 stereo file; the stereo file is mixed to mono. Durations are 3.0697–5.1051 s. No files were excluded by the recorded validation run.

### Baseline pipeline — verified

`evaluate_voice.py` performs the following:

1. Selects audio-only speech (`mode=3`, vocal channel 1) and the four current emotion IDs.
2. Validates int16, non-empty, non-silent WAV data and averages multichannel audio to mono.
3. Resamples to 16 kHz using polyphase resampling.
4. Applies pre-emphasis `0.97`.
5. Uses 25 ms / 400-sample Hann windows, 10 ms / 160-sample hops, a 512-point FFT and 40 mel filters.
6. Computes the first 13 orthonormal MFCC coefficients and temporal gradients.
7. Aggregates mean and standard deviation of MFCC plus delta values into 52 features.
8. Fits `StandardScaler` and class-balanced RBF SVM (`C=10`, `gamma=scale`) inside each evaluation fold.

### Evaluation and results — verified

`StratifiedGroupKFold(n_splits=6, shuffle=True, random_state=19)` groups by actor. Each fold has 560 train and 112 test recordings, and each recording receives one out-of-fold prediction. The model fitted on all 672 selected records is explicitly marked as a deployment/research artifact and must not be used to claim the out-of-fold result.

| Experiment | Accuracy | Balanced accuracy | Macro F1 | Evidence |
|---|---:|---:|---:|---|
| Baseline SVM | 0.6220 | 0.5951 | 0.5972748 | `voice_metrics.json`, `voice_predictions.csv` |
| Nested/tuned SVM | 0.6027 | 0.5846 | 0.5794028 | `voice_nested_metrics.json` |
| Nested/tuned RF | 0.5417 | 0.5234 | 0.5216495 | `voice_nested_metrics.json` |

Therefore the user-provided rounded values are verified: baseline `0.5973`, tuned SVM `0.5794`, and Random Forest `0.5216`. None meets the target Macro F1 `>= 0.70`. The baseline is the current model to preserve for first integration, subject to deployment smoke tests and quality-gate behavior.

Important limitations already documented: acted North American English, two fixed utterances, no independent deployment validation, and no evidence yet for spontaneous speech, other languages, phone microphones, noise, MP3/M4A decoding, or browser capture.

## 6. Technical gaps and identified problems

1. **No production Voice package:** no `src/voice`, public function, model cache, schema validation or tests.
2. **Research and inference are coupled in one experiment script:** the production path must separate feature extraction/inference from dataset evaluation while preserving the original script.
3. **Input support is unverified:** browser WAV is the first target; MP3 and M4A must remain unsupported or explicitly tested until decoders and fixtures pass.
4. **Quality policy is missing:** silence, too-short audio, clipping, noise, invalid samples and decode failure need explicit statuses and evidence-backed thresholds.
5. **No confidence policy:** the model has no calibrated probabilities. Do not return or display `predict_proba`-like values. If later confidence is needed, calibrate it inside actor-disjoint validation and document the protocol.
6. **Deployment distribution gap:** the model artifact is outside the Git repository in the supplied ZIP. The release must define a trusted artifact path, checksum, license and retrieval/install procedure without committing raw data.
7. **Dependency gap:** current repository requirements do not include the Voice runtime stack (`scikit-learn`, `joblib`, `scipy` audio processing, and any approved decoder).
8. **No external validation:** actor-disjoint RAVDESS results do not establish performance on users, phones, accents, languages or clinical/mental-health tasks.
9. **Integration contract is still draft:** the supplied contract says fields/statuses/error codes require producer-consumer agreement.
10. **Branch gap:** `feature/streamlit-app` is referenced but unavailable. It must not be recreated by overwriting or guessing Hagar's work.
11. **Privacy/ethics evidence is pending:** no live participant collection or deletion test is verified.

## 7. Proposed voice engine architecture

### Modules — recommended

```text
src/voice/
├── __init__.py              # public analyze_voice export
├── engine.py                # orchestration and result mapping
├── io.py                    # signature/format/decode/duration checks
├── quality.py               # silence, clipping, level, noise and validity checks
├── features.py              # 52-feature baseline; versioned feature order
├── model.py                 # trusted artifact path and process-level cache
├── schemas.py               # ordinary Python result values and invariants
└── config.py                # supported formats, limits and model metadata
```

The exact files are recommendations, not existing facts. Existing research/evaluation scripts remain preserved and are not imported as a side effect by inference.

### Inference sequence

1. Validate that the path is readable, is a regular file, is within agreed size limits, and has a supported/verified format.
2. Decode without modifying or deleting the input. For the first release, require PCM WAV compatible with browser output.
3. Convert to finite mono floating-point samples, resample to 16 kHz, and check duration.
4. Run quality checks: duration, finite samples, near-silence, clipping ratio, level/dynamic range, and an evidence-backed noise indicator where available.
5. Extract exactly the frozen 52-feature vector with the same feature order as the model artifact.
6. Load the trusted model through a process-level cache; never fit/train in this path.
7. Predict only a supported class. Never fabricate a class when decoding or quality validation fails.
8. Return ordinary Python types and the agreed status, quality, processing time, error code and message.

### Initial interface contract

```python
from src.voice import analyze_voice

result = analyze_voice("recording.wav")
```

Success shape:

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

The supplied draft defines `status` as `success | rejected | error`, `quality` as `acceptable | low | null`, and `expression` as one of the four labels or `null`. Proposed relevant error codes are `INVALID_FILE`, `UNSUPPORTED_FORMAT`, `TOO_SHORT`, `SILENT_AUDIO`, `LOW_SIGNAL_QUALITY`, and `PROCESSING_ERROR`. Final names and duration/size limits require agreement with Hagar before implementation.

## 8. Prioritized implementation roadmap

## 8A. Assignment delivery split

The team has decided to finish two independent assignment tracks before returning to the final VitalSense application integration. The exact assignment briefs were not provided in this repository, so the split below is a working allocation and must be aligned with the official briefs before submission.

### Assignment 1 — Standalone Voice engine and testing

**Goal:** complete and document the independent Voice inference baseline.

- [x] Standalone `analyze_voice(path)` API.
- [x] Browser-compatible PCM WAV decoding.
- [x] Mono conversion, resampling and 52-feature extraction.
- [x] Cached model loading with no training during inference.
- [x] Basic audio quality/error handling.
- [x] Unit and real-model integration tests.
- [x] Local cold/warm efficiency benchmark.
- [ ] Complete evidence-backed noise-quality assessment.
- [ ] Finalize the assignment report, limitations and reproducibility instructions.

### Assignment 2 — Voice evaluation and model improvement

**Goal:** preserve scientific validity while investigating the Macro F1 target.

- [ ] Reproduce the verified baseline from the RAVDESS evidence.
- [ ] Keep actor-disjoint evaluation with seed 19 and no leakage.
- [ ] Test controlled acoustic feature additions and ablations.
- [ ] Compare resource-appropriate models using nested/grouped evaluation.
- [ ] Report Macro F1, balanced accuracy, accuracy, class metrics and confusion matrices.
- [ ] Record timing, exclusions, fold variance and limitations for every experiment.
- [ ] Decide whether the Macro F1 `>= 0.70` target is achieved; do not claim it if evidence does not support it.
- [ ] Freeze the best valid model and complete the assignment report.

### Assignment 3 — Full VitalSense project integration

The WAV-only integration baseline is implemented in the shared `feature/streamlit-app` branch. Assignments 1 and 2 continue independently; they do not block this integration. Remaining work is external verification and release evidence.

- [x] Streamlit integration with the real Voice engine and application-level input validation.
- [ ] Verify browser capture on the target Chrome/device and deployed site.
- [x] Automated temporary-file cleanup checks for success, rejection, exceptions, and interruption; live privacy verification remains pending.
- [x] Automated independent Video/Voice workflow tests.
- [ ] End-to-end phone/application latency benchmarking.
- [ ] Final deployment and project demonstration.

### Phase 0 — Contract and baseline freeze (P0)

**Objective:** establish a shared, reproducible starting point before code changes.

**Tasks**

- Confirm four labels, result schema, status/error semantics, input ownership, duration/size limits and model artifact policy with Hagar.
- Preserve the baseline evidence and research scripts as read-only references.
- Record exact runtime versions and model checksum.
- Select a permitted WAV smoke-test fixture and a fixture policy that does not commit restricted media.

**Files to create or modify:** `docs/Moustafa.md`; later `docs/interface_contract.md` only by team agreement; release metadata file to be chosen after contract approval.

**Dependencies:** Hagar's agreement on the draft interface; trusted evidence bundle; no application-code dependency.

**Expected output:** approved contract decision log, frozen baseline reference, permitted fixture plan, and branch decision.

**Acceptance criteria:** all fields/error codes have owners; no unverified format is claimed; baseline metrics and seed are recorded; no raw dataset is added to Git.

**Estimated effort:** 0.5–1 day.

### Phase 1 — Standalone WAV baseline engine (P0)

**Objective:** deliver a working `analyze_voice(path)` for browser-compatible WAV without model improvement.

**Tasks**

- Create `src/voice` with public API, baseline preprocessing, feature extraction, cached model loading and result mapping.
- Package the baseline model/config or define a verified retrieval path and checksum.
- Convert NumPy/scikit-learn outputs to ordinary Python values.
- Ensure inference never trains, opens UI windows, imports Streamlit, or requires RAVDESS/reference labels.

**Files to create or modify:** `src/voice/*`, Voice runtime dependency specification, model metadata/config, focused tests and permitted-fixture documentation.

**Dependencies:** Phase 0; `scikit-learn`, `joblib`, `scipy` and compatible runtime versions.

**Expected output:** callable standalone baseline engine and a genuine result on one permitted WAV.

**Acceptance criteria:** import succeeds outside Streamlit; model loads once per process; repeated calls do not retrain; valid WAV returns one supported label or an honest rejection; no raw media is written beside input.

**Estimated effort:** 1–2 days.

### Phase 2 — Audio validation and quality gate (P0)

**Objective:** reject unreliable or unsafe inputs instead of fabricating predictions.

**Tasks**

- Implement corruption/truncation/unsupported-format handling.
- Test silence, very short audio, non-finite/invalid decoded data, severe clipping, low level, excessive noise and malformed WAV headers.
- Define thresholds from fixtures and documented measurements, not arbitrary values.
- Agree whether low-quality inputs return `rejected` with `quality=low` and which error code applies.

**Files to create or modify:** `src/voice/io.py`, `src/voice/quality.py`, tests/fixtures documentation, contract/error documentation.

**Dependencies:** Phase 1; Hagar's file-size/lifecycle rules; Tala's review only where wording affects biomedical/health claims.

**Expected output:** deterministic quality/error behavior and a rejection matrix.

**Acceptance criteria:** silence, corrupt, short and unsupported fixtures never receive an expression; all expected failures return schema-valid results; no stack traces or private paths are exposed.

**Estimated effort:** 1–2 days.

### Phase 3 — Hagar integration and backend support (P0)

**Objective:** integrate the real Voice engine into the application workflow while keeping workflows independent.

**Tasks**

- Coordinate with Hagar on temporary file creation, unique names, cleanup ownership and status-to-message mapping.
- Verify voice-only, video-only, voice-failure/video-success and video-failure/voice-success cases.
- Help test cleanup on success, rejection, exception and cancellation without deleting the user's original gallery file.
- Record engine-only and end-to-end timings separately.

**Files to create or modify:** only agreed shared backend/interface files; Voice integration notes and tests. Do not modify Hagar's application code without an explicit shared-file agreement.

**Dependencies:** Hagar's branch and contract; Phase 1–2; Ziad's agreed video result schema for independence tests.

**Expected output:** Hagar can invoke the real engine on a local temporary WAV and retain the other workflow's result when one fails.

**Acceptance criteria:** no mock result is used when the real engine is installed; no cross-modal dependency; cleanup behavior is evidenced; app does not display uncalibrated confidence.

**Estimated effort:** 1–2 days.

### Phase 4 — Decoder and deployment hardening (P1)

**Objective:** validate the formats and runtime environments that the team is willing to claim.

**Tasks**

- Test browser-produced WAV first on the actual Hagar workflow.
- Add MP3/M4A only after approved decoder dependencies, signatures, duration handling and fixtures pass.
- Verify model loading from a project-relative/trusted path, artifact checksum, license and cold/warm timings.
- Benchmark repeated inference and memory behavior.

**Files to create or modify:** decoder/runtime dependency files, `src/voice/io.py`, deployment/setup documentation, benchmark output.

**Dependencies:** Phase 3; target OS/browser/runtime; approved decoder library.

**Expected output:** explicit supported-format matrix and reproducible setup instructions.

**Acceptance criteria:** no format appears in documentation as supported without a passing test; unsupported formats return `UNSUPPORTED_FORMAT`; model loading does not train or depend on personal paths.

**Estimated effort:** 1 day for WAV; 1–2 additional days per new compressed format if dependency support is available.

### Phase 5 — Controlled model-improvement experiments (P1)

**Objective:** investigate the Macro F1 target after a reliable baseline exists.

**Tasks**

- Reproduce baseline first and retain it as the comparison point.
- Test feature additions in isolated groups: pitch/F0, energy, spectral statistics, HNR-like measures, deltas/accelerations, and robust normalization.
- Compare resource-appropriate models: SVM variants, logistic/linear models, calibrated tree/boosting options only if justified, and compact neural/log-mel alternatives only if data/compute support them.
- Use actor-grouped nested CV or frozen held-out actor evaluation. Fit preprocessing only on training actors.
- Track every experiment's seed, feature version, hyperparameters, package versions, fold metrics, timing and failure count.

**Files to create or modify:** new experiment scripts/configs under a dedicated research area; result tables/figures; do not overwrite original evidence scripts/results.

**Dependencies:** Phase 1–4; source data access; exact split protocol; sufficient compute.

**Expected output:** reproducible experiment matrix and a justified model decision, whether or not `Macro F1 >= 0.70` is achieved.

**Acceptance criteria:** no actor leakage; no test-fold tuning; no cherry-picking; baseline remains reproducible; target claim is made only from the predefined evaluation.

**Estimated effort:** 3–5 days for a focused first experiment set.

### Phase 6 — Final release, documentation and handoff (P0/P1)

**Objective:** provide a reviewable Voice release for Hagar and the final report.

**Tasks**

- Freeze model/config/feature order and evaluation evidence.
- Produce handoff package: commit ID, dependency versions, model checksum/license, setup, smoke test, permitted input, error table, timing and known limitations.
- Update this plan's progress checkboxes and record unresolved risks.
- Coordinate review with Hagar, Ziad and Tala; tag only after acceptance tests pass.

**Files to create or modify:** `docs/Moustafa.md`, Voice README/release notes, tests and approved interface contract.

**Dependencies:** all required phases and reviewer sign-off.

**Expected output:** standalone, tested and documented Voice engine release.

**Acceptance criteria:** all mandatory handoff checklist items pass; no raw data/participant media/secrets are committed; limitations are explicit.

**Estimated effort:** 0.5–1 day.

## 9. Feature engineering strategy

The first production feature vector must match the verified 52-feature baseline exactly: 13 MFCC means, 13 MFCC standard deviations, 13 delta means and 13 delta standard deviations, with the documented sample rate, pre-emphasis, frame, hop, FFT and mel settings.

Experiments should then be staged so the source of any improvement is identifiable:

1. **Signal-quality and normalization ablations:** verify that improvements are not caused by excluding difficult samples without reporting coverage.
2. **Prosodic features:** F0 statistics, voiced-frame ratio, energy/loudness and duration, with robust handling of unvoiced/undefined pitch.
3. **Spectral/voice-quality features:** spectral centroid/roll-off/band energy and carefully validated HNR/jitter/shimmer proxies; do not claim biomedical meaning without Tala's review.
4. **Temporal representations:** MFCC deltas/accelerations or compact log-mel summaries, compared against the fixed baseline.
5. **Feature normalization:** fit all scaling/selection inside each training fold; ensure feature order is serialized with the model.

The deployed feature set is selected by actor-disjoint generalization, reproducibility, runtime, memory, and failure behavior—not by the highest score on a repeatedly inspected test result.

## 10. Model improvement experiments

The baseline is currently the preferred integration model because it is the only verified end-to-end research artifact. The target `Macro F1 >= 0.70` is a research goal, not an achieved result.

Experiment order:

- E0: reproduce baseline metrics and predictions exactly.
- E1: verify preprocessing equivalence between research and inference modules.
- E2: baseline SVM regularization and class-weight sensitivity using nested actor-grouped selection.
- E3: controlled acoustic feature additions and ablations.
- E4: compact alternate models with fixed preprocessing.
- E5: optional calibration study, only if the team later needs a confidence output. Calibrated confidence must be evaluated actor-disjointly and is not part of the first interface.
- E6: external/device robustness checks using permitted recordings, reported separately from RAVDESS performance.

Every experiment must report pooled and per-fold macro F1, balanced accuracy, accuracy, per-class precision/recall/F1, confusion matrix, fold variability, extraction/inference time, and sample/actor counts.

## 11. Evaluation methodology

### Required protocol

- Dataset: official RAVDESS audio-only speech subset, four labels and documented selection rules.
- Groups: actor IDs; no actor may appear in both train and test for a fold.
- Primary protocol: preserve the six-fold actor-disjoint split with seed 19 for comparability; use nested group-aware tuning or a separately frozen held-out actor set for new model selection.
- Preprocessing: fit all learned transformations on training data only.
- Predictions: one out-of-fold prediction per recording; deployment model is fitted after evaluation and never used to recreate the evaluation score.
- Reporting: include class imbalance, fold variance, exclusions, quality rejections and limitations.

### Verification of the supplied results

The evidence confirms the stated 672 recordings, 24 actors, four classes, 52 features, six folds, seed 19 and the three supplied Macro F1 results. The precise baseline Macro F1 is `0.5972747881895439`, which rounds to `0.5973`. This is below the target by approximately 0.1027. The tuned SVM and RF both underperform the baseline under the nested actor-disjoint protocol.

### No-leakage rules

- Never split individual recordings randomly while the same actor remains in another split.
- Never calculate global scaling, feature selection, calibration or quality thresholds using held-out actors.
- Never use reference labels, test metrics or repeated test outcomes to choose a deployed prediction.
- Never silently drop difficult samples from the denominator; report exclusions and coverage.

## 12. Integration requirements with Hagar

The supplied interface draft proposes these shared rules, pending team approval:

- Hagar passes one readable temporary local path; the application owns lifecycle and deletion.
- The Voice engine does not delete, move, rename, or write beside the input.
- The engine has no Streamlit import and does not open windows.
- The engine does not need RAVDESS, ground truth or reference labels at inference.
- Model loading is cached once per process and training never occurs in a request.
- Success returns a supported expression; rejection/error returns `expression=None`.
- No confidence probability is returned/displayed until calibrated.
- Engine timing is measured separately from upload/UI/network timing.

The recommended coordination point is Hagar's `feature/streamlit-app` branch if/when it is created or made available. My Voice work should use a separate `feature/voice-engine` branch, based on the latest `main`; the work plan also mentions `feature/voice-analysis`, so the team must choose one name before implementation. Shared backend edits require explicit coordination and small commits.

## 13. Testing strategy

### Unit tests

- WAV signature/header validation and path errors.
- Mono/stereo conversion and 16 kHz resampling.
- Feature vector shape, finite values and fixed order.
- Model cache identity and no-fit inference behavior.
- Result schema invariants for success/rejected/error.

### Fixture tests

- Valid permitted WAV.
- Empty, truncated and corrupt WAV.
- Silent/nearly silent WAV.
- Too-short WAV.
- Clipped and low-level WAV.
- Excessive-noise fixture when a reproducible noise construction is available.
- MP3/M4A only when an approved decoder and fixture exist.

### Integration tests

- Real engine import from a clean environment.
- Voice-only success and video-only success.
- Voice rejection while video result remains available.
- Video rejection while voice result remains available.
- Cleanup after success, rejection, exception and cancellation, owned by the application layer.

### Performance tests

- Cold model-load time and warm inference time.
- Feature extraction time separately from prediction time.
- Memory growth over repeated calls.
- Hagar's end-to-end p95 measurement on the declared environment; mock timings are not evidence.

## 14. Performance requirements

The supplied evidence records roughly 17.83 s for feature extraction/I/O over the 672-recording research subset and very small batched SVM prediction time, but this is not a browser or deployment benchmark. It excludes application upload/network time and must not be presented as the production latency.

Initial engineering targets to confirm with Hagar:

- Voice engine warm inference should fit the application latency budget; measure on the actual target environment.
- Model load occurs once per process, not once per request.
- Audio processing must be bounded by agreed input size and duration limits.
- The application-level target in supplied planning is p95 `<= 3 s` for voice post-capture, but the exact start/end points and environment require approval.
- Quality checks and error handling must not materially hide processing failures or cause unbounded work.

## 15. Risks and limitations

| Risk | Impact | Mitigation/response | Owner |
|---|---|---|---|
| RAVDESS acted speech does not generalize | Wrong labels on natural/user audio | State scope; add external/device validation; reject unsupported quality | Moustafa |
| Actor leakage | Inflated Macro F1 | Group every split by actor; assert disjointness | Moustafa |
| Noisy/clipped/silent input | Fabricated or unstable expression | Quality gate and explicit rejection | Moustafa/Hagar |
| Uncalibrated confidence | Misleading certainty | Do not return probabilities in baseline | Moustafa/Hagar |
| MP3/M4A decoder mismatch | Broken deployment claims | Test before documenting support | Moustafa/Hagar |
| Model artifact trust/path failure | Runtime failure or unsafe loading | Checksum, trusted path, versioned release metadata | Moustafa |
| Data/privacy leakage | Sensitive media exposure | App-owned temp files, deletion tests, no raw media in Git | Hagar/Moustafa |
| Unapproved participant collection | Ethics/compliance issue | Obtain institutional determination before new recordings | Tala/Hagar |
| Target Macro F1 missed | Research target not achieved | Report best valid result and limitations; do not tune against test | Moustafa |
| Branch/contract drift | Integration breakage | Agree branch and schema before shared edits | All |

## 16. Deliverables and acceptance criteria

### Deliverables

- Standalone `src/voice` package with `analyze_voice(path)`.
- Frozen baseline model/config, feature order, checksum and dependency versions.
- Actor-disjoint evaluation scripts/results preserved and reproducible.
- Audio quality/error matrix and fixture tests.
- Format support matrix for WAV and any tested compressed formats.
- Hagar integration handoff with cleanup/independence/timing evidence.
- Model experiment report with target outcome and limitations.
- Documentation of architecture, process, risks and progress in this file.

### Acceptance criteria

- `from src.voice import analyze_voice` works outside Streamlit.
- A permitted real WAV produces a genuine supported expression or an honest rejection.
- No training occurs during inference; model loads once per process.
- Silence, corrupt, too-short, unsupported and severe-quality inputs never receive fabricated expressions.
- Returned dictionaries contain valid ordinary Python values and consistent status/quality/error fields.
- No uncalibrated confidence probabilities are returned.
- Actor-disjoint evaluation is preserved and reported.
- Hagar verifies invocation and workflow independence on her environment.
- Claimed formats, latency, accuracy and privacy behavior have corresponding evidence.
- No raw datasets, participant recordings, secrets or unsupported claims are committed.

## 17. Progress tracking

### Analysis and planning

- [x] Repository inventory completed.
- [x] `main` history and available refs inspected without overwriting work.
- [x] Missing `feature/streamlit-app` ref explicitly recorded.
- [x] ZIP extracted to a temporary workspace.
- [x] Supplied DOCX files, interface contract, final report, evidence files and all 14 PDF pages reviewed.
- [x] Existing Voice metrics verified against code and JSON/CSV evidence.
- [x] Current architecture, ownership boundaries and missing files documented.
- [x] Implementation intentionally not started.
- [ ] Team approves final interface contract and error codes.
- [ ] Team confirms the Voice branch name (`feature/voice-engine` recommended).

### Implementation and validation — future work

- [x] Freeze baseline model artifact/config/checksum and runtime versions for the current branch.
- [x] Create standalone Voice package.
- [x] Add process-level model cache.
- [x] Implement browser-WAV decoding and baseline features.
- [ ] Complete evidence-backed quality thresholds and noise fixtures.
- [x] Run standalone unit, integration, smoke and performance tests.
- [x] Coordinate and merge shared backend integration with Hagar.
- [x] Verify automated cleanup and workflow independence.
- [x] Keep MP3 unsupported; no support claim is made without decoder tests.
- [x] Keep M4A unsupported; no support claim is made without decoder tests.
- [ ] Run controlled model-improvement experiments.
- [ ] Freeze final model and actor-disjoint evaluation.
- [ ] Complete handoff package and release review.

### Current implementation evidence

- Model artifact: `models/voice_model.joblib` (SHA-256: `4e08ef27db2ac4a0ede87d51a60c8c8aac0ac3b5ed2af6e79941612c4f332660`).
- Model configuration: `models/voice_model_config.json` (SHA-256: `d420414e7af0cae446a262e9b1c07333a9f62fccb7bb21f3edcd31cde0211427`).
- Test resource: isolated Windows environment with repository-pinned scikit-learn `1.9.1` and joblib `1.6.0`; the remaining scientific dependencies and pytest are supplied by the existing local environment.
- Test result: `64 passed`. The suite uses a generated PCM WAV and real fitted model artifact, and verifies the real engine through the app wrapper, format validation, timing boundaries, cleanup and workflow independence.
- Reproducible benchmark: run `.venv/bin/python scripts/benchmark_voice.py`. The latest run measured cold inference approximately `0.761 s`, warm mean approximately `0.017 s`, and warm p95 approximately `0.027 s` over 10 calls. These are local engineering measurements, not a phone or end-to-end application guarantee.
- Current quality coverage: duration, WAV validity, finite samples, silence and clipping are implemented; evidence-backed noise assessment and MP3/M4A support remain pending.

## Remaining work

The agreed integration contract and WAV-only implementation are in place on `feature/streamlit-app`. Remaining items are target-browser/device and deployed-site verification, audio-quality research, model source/license provenance, memory benchmarking, Moustafa's handoff/sign-off, and the separate assignment work. The shared feature branch is the team integration branch; do not recreate it.
