# Voice Tone-Based Machine-Learning Improvement Plan

**Project:** VitalSense AI  
**Owner:** Moustafa Ibrahim — Voice AI and Backend Support  
**Branch:** `feature/voice-engine`  
**Scope:** Assignment 2 model improvement planning only  
**Status:** Tone feature extraction and experiment runner implemented; evaluation pending

## Implementation status

- [x] Research-only tone/prosody extractor implemented in `src/voice/tone.py`.
- [x] Stable 41-feature tone vector defined and unit tested.
- [x] Actor-disjoint experiment runner implemented in `scripts/run_tone_experiment.py`.
- [x] Frozen production 52-feature baseline remains unchanged.
- [x] No speech-to-text or word-detection dependency added.
- [x] Tests pass: `8 passed`.
- [x] Ruff checks pass.
- [ ] Run the new experiment on the official RAVDESS audio archive.
- [ ] Compare Macro F1 and fold variance against the verified `0.5973` baseline.
- [ ] Decide whether the tone model is suitable for further validation.

The raw RAVDESS audio archive is not present in the repository or the supplied evidence
bundle. New evaluation results cannot be claimed until the archive is available in an
authorized local workspace.

## 1. Purpose

The current Voice baseline can predict an expression incorrectly for natural speech.
It uses 52 MFCC and delta statistical features with an RBF SVM trained on acted RAVDESS
speech. The verified actor-disjoint baseline Macro F1 is `0.5973`, below the target of
`0.70`.

This plan improves the model using machine learning on the audio signal's tone and
prosody. Speech-to-text and word detection are intentionally excluded from this scope.

The output remains an academic audio-expression classification. It must not be
described as a diagnosis or a reliable assessment of a person's mental state.

## 2. Verified baseline and constraints

| Item | Current evidence |
|---|---|
| Dataset | RAVDESS audio-only selected subset |
| Recordings | 672 recordings from 24 actors |
| Classes | Neutral, Happy, Sad, Angry |
| Baseline features | 52 MFCC/delta statistical features |
| Baseline model | Standardized class-balanced RBF SVM |
| Evaluation | Six actor-disjoint folds |
| Random seed | 19 |
| Baseline Macro F1 | 0.5973 |
| Target | Macro F1 >= 0.70 |
| Current inference | Acoustic features only; no explicit prosody branch |

The baseline must remain reproducible and must be the comparison point for every
experiment. The deployed baseline must remain available as a rollback option.

## 3. Proposed tone-based architecture

```text
Input WAV
   │
   ├── Existing acoustic features
   │     └── MFCC + delta statistics
   │
   ├── Tone/prosody features
   │     ├── pitch/fundamental frequency
   │     ├── energy/loudness
   │     ├── pauses and voiced-frame ratio
   │     ├── speaking-rate proxy
   │     └── spectral and temporal statistics
   │
   └── Machine-learning classifier
         └── Neutral / Happy / Sad / Angry
```

The first candidate is an expanded feature vector containing the existing 52 features
plus validated tone/prosody features. The first model to test is a standardized RBF SVM
because it performed best among the existing small-data experiments.

## 4. Prioritized experiment phases

### Phase 0 — Approval and baseline freeze

**Objective:** agree on the experiment boundary before changing features or models.

**Tasks:**

- [ ] Confirm this plan with the team and supervisor if required.
- [ ] Preserve the current 52-feature baseline and deployed artifact.
- [ ] Confirm the official Assignment 2 requirements.
- [ ] Confirm that only permitted data and recordings may be used.
- [ ] Define the experiment result format and storage location.

**Files:** Documentation only; no production code changes.

**Dependencies:** Assignment 2 brief and permitted RAVDESS evidence.

**Expected output:** Approved tone-based experiment protocol.

**Acceptance criteria:** Baseline, seed, folds, metrics and leakage rules are frozen.

**Estimated effort:** 0.5 day.

### Phase 1 — Baseline reproduction

**Objective:** reproduce the verified baseline before attempting improvement.

**Tasks:**

- [ ] Run the existing research evaluation without changing its logic.
- [ ] Confirm Macro F1 near `0.5973`.
- [ ] Confirm one out-of-fold prediction per recording.
- [ ] Confirm actor IDs do not overlap between train and test folds.
- [ ] Record environment, dependency versions and execution time.

**Files:** Preserve existing research scripts. Add a results note only if needed.

**Dependencies:** RAVDESS evidence bundle and existing experiment environment.

**Expected output:** Reproducible baseline result and audit evidence.

**Acceptance criteria:** Baseline is reproduced or any difference is explained.

**Estimated effort:** 0.5–1 day.

### Phase 2 — Tone and prosody feature extraction

**Objective:** add interpretable information about how the person speaks.

**Candidate features:**

- Fundamental frequency/pitch: median, mean, standard deviation, range and slope.
- Energy/loudness: RMS statistics, dynamic range and energy slope.
- Voiced-frame ratio and pause ratio.
- Speaking-rate proxy, with its limitations documented.
- Zero-crossing rate and spectral centroid, bandwidth and roll-off.
- Temporal variation such as pitch and energy deltas.

**Tasks:**

- [ ] Define exact frame settings and feature order.
- [ ] Implement extraction as a separate research component.
- [ ] Handle unvoiced frames and undefined pitch without fabricated values.
- [ ] Add finite-value, shape and edge-case tests.
- [ ] Run MFCC-only versus MFCC-plus-tone ablations.

**Files:** `src/voice/tone.py`, `tests/test_voice.py`, research experiment configuration,
tests and results.
Do not replace `src/voice/features.py` until a candidate is accepted.

**Dependencies:** Phase 1; approved audio-processing dependencies; quality fixtures.

**Expected output:** Versioned tone feature matrix and controlled experiment results.

**Current implementation:** `extract_tone_features()` returns 41 finite features and is
covered by unit tests. The production inference path does not use it yet.

**Acceptance criteria:** No leakage, no invalid-value imputation based on test data,
and results include Macro F1, fold variance and per-class metrics.

**Estimated effort:** 2–3 days.

### Phase 3 — Tone-based model comparison

**Objective:** identify a resource-appropriate machine-learning model for the expanded
acoustic feature set.

**Candidate models:**

1. Standardized RBF SVM — primary candidate.
2. Linear SVM — regularized comparison.
3. Logistic Regression — comparison after proper calibration.
4. Random Forest or gradient boosting — secondary comparison only.

**Tasks:**

- [ ] Use grouped, actor-disjoint evaluation for every candidate.
- [ ] Tune only inside training folds.
- [ ] Keep a small predefined search space.
- [ ] Record training, inference and memory resource use.
- [ ] Reject models that improve one fold but reduce overall reliability.

**Files:** `scripts/run_tone_experiment.py`, research evaluation configuration, result
tables and experiment report.

**Dependencies:** Phase 2 feature matrix.

**Expected output:** Ranked tone-based candidates with reproducible metrics.

**Current implementation:** The runner compares the frozen baseline with the combined
MFCC/delta-plus-tone vector using six actor-disjoint folds, seed `19`, and fold-local
standardization. It requires the official RAVDESS ZIP and does not fabricate results
when the archive is missing.

**Acceptance criteria:** Candidate selection uses actor-disjoint evidence and does not
repeatedly inspect test results to choose settings.

**Estimated effort:** 1–2 days.

### Phase 4 — Feature ablation and robustness testing

**Objective:** identify which tone features genuinely help and whether they survive
realistic recording conditions.

**Tasks:**

- [ ] Compare MFCC only, tone only and MFCC-plus-tone models.
- [ ] Remove one feature family at a time to measure contribution.
- [ ] Test controlled noise, silence, clipping and volume changes.
- [ ] Test permitted browser/device recordings separately from RAVDESS metrics.
- [ ] Record failure cases instead of forcing predictions.

**Files:** Ablation configuration, quality fixtures, robustness results and report.

**Dependencies:** Phases 1–3; permitted test recordings.

**Expected output:** Feature contribution table and robustness assessment.

**Acceptance criteria:** Improvements are repeatable across actor-disjoint folds and do
not introduce fabricated predictions for unreliable audio.

**Estimated effort:** 1–2 days.

### Phase 5 — Candidate model review and deployment decision

**Objective:** decide whether an improved tone-based model can replace the baseline.

**Tasks:**

- [ ] Compare candidate and baseline on identical folds.
- [ ] Review class-specific errors and confusion matrices.
- [ ] Review external/device recordings separately from RAVDESS metrics.
- [ ] Verify model artifact, feature configuration and dependency compatibility.
- [ ] Update the inference contract only after Hagar agrees.
- [ ] Keep the baseline available as a rollback artifact.

**Files:** Model configuration, artifact metadata, final report and contract updates.

**Dependencies:** Completed experiments and team approval.

**Expected output:** Accepted tone-based candidate or documented decision to retain the
baseline.

**Acceptance criteria:** No model is promoted solely because it reaches `0.70` on a
leaked or non-actor-disjoint evaluation.

**Estimated effort:** 1 day.

## 5. Evaluation protocol

All experiments must use:

- Six actor-disjoint folds.
- `random_state=19`.
- Training-only fitting for scalers, feature selection, tuning and calibration.
- Macro F1 as the primary metric.
- Accuracy and balanced accuracy as secondary metrics.
- Per-class precision, recall and F1.
- Confusion matrix.
- Fold mean and standard deviation.
- Runtime and memory measurements.

Held-out actor data must not influence feature design, threshold selection, model
tuning or calibration.

## 6. Machine-learning recommendation

The recommended first implementation is:

1. Extract the existing 52 MFCC/delta features.
2. Extract validated pitch, energy, pause, speaking-rate and spectral features.
3. Concatenate the feature groups.
4. Fit scaling only on each training fold.
5. Train a class-balanced RBF SVM.
6. Evaluate with the fixed six actor-disjoint folds.
7. Compare against the frozen baseline.

Deep end-to-end models are not the first choice because 672 recordings are too few for
reliable training from scratch. A frozen pretrained audio representation may be a later
experiment only if the assignment resources, license and compute budget allow it.

## 7. Risks and limitations

- RAVDESS is acted speech and may not represent natural sadness or anger.
- Pitch extraction can fail for unvoiced or noisy audio.
- Speaking-rate estimates may be approximate without speech transcription.
- A higher score on RAVDESS does not prove reliable real-user performance.
- Adding features can improve the score while reducing robustness or interpretability.
- Device and microphone differences may change tone features.
- The model must never present an unreliable prediction as a fact.

## 8. Deliverables and acceptance criteria

The Assignment 2 work is complete only when it contains:

- [ ] Reproduced baseline evidence.
- [x] Versioned tone feature definitions.
- [ ] Actor-disjoint experiment results.
- [ ] Ablation table for acoustic and tone feature groups.
- [ ] Per-class metrics and confusion matrices.
- [ ] Runtime and memory measurements.
- [ ] Leakage and reproducibility audit.
- [ ] Decision on whether the `0.70` target is achieved.
- [ ] Model artifact/configuration provenance if a candidate is promoted.
- [ ] Updated limitations and deployment recommendation.

## 9. Approval gate

No production implementation, model replacement or Streamlit contract change should
begin until this plan is approved and the Assignment 2 requirements are confirmed.
