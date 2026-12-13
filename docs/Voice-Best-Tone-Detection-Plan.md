# Best Tone Detection Model Plan

## Purpose

This document defines the plan for improving VitalSense AI's voice-tone classifier. The target is a reliable research model for vocal expression classification. It is not a clinical mood, depression, or mental-health detector.

The model will use acoustic information only. Speech-to-text and word-content detection are out of scope for this plan.

## Current verified baseline

The current production voice model uses 52 MFCC and delta statistical features with a standardized RBF SVM. It predicts four RAVDESS classes:

- `Neutral`
- `Happy`
- `Sad`
- `Angry`

The verified actor-disjoint six-fold result is approximately Macro F1 `0.5973`. The current browser application uses this baseline model. The research tone model combines the existing features with 41 additional prosody and spectral features and reached approximately Macro F1 `0.6084`; it is not yet production-ready.

These results show that changing the classifier alone will not solve the real-world error problem. Natural recordings, label quality, microphone variation, and speaker-disjoint validation are the main priorities.

## Recommended model strategy

The recommended final candidate is a two-stage comparison:

1. **Strong lightweight baseline:** log-Mel spectrogram statistics + MFCC/delta + prosody features, classified with calibrated SVM, Logistic Regression, and gradient-boosted trees.
2. **Best expected accuracy candidate:** frozen pretrained speech embeddings from a model such as wav2vec 2.0, HuBERT, or WavLM, followed by a regularized linear classifier. Fine-tuning is only considered after enough labeled natural speech is available.

The pretrained embedding approach is the best accuracy candidate because it can represent pitch, rhythm, articulation, and spectral patterns more robustly than hand-crafted features. It must still be tested on our data; this is a recommendation, not a verified result for VitalSense.

## Required label policy

The first release should keep only labels that can be collected and validated consistently:

- `Neutral`: ordinary, non-acted speaking tone
- `Happy`: clearly positive vocal expression
- `Sad`: clearly low-energy or negative vocal expression
- `Angry`: clearly tense, forceful, or irritated vocal expression

`Depressed` must not be added as a voice-expression class. Depression is a clinical concept and cannot be inferred safely from a short recording. `Fearful` and `Interested` should remain future research labels until we have enough correctly labeled natural data and a clear annotation protocol.

## Data plan

### Dataset requirements

- Use RAVDESS only as a reproducible benchmark, not as the sole deployment dataset.
- Add natural speech recordings from multiple speakers.
- Collect the same sentence and free speech where possible.
- Include different microphones, rooms, distances, accents, speaking rates, and background-noise levels.
- Record neutral speech as a first-class category; do not treat it as the absence of an emotion.
- Keep speaker identity, recording session, label, device, and environment metadata.

### Minimum collection target

Before production integration, collect at least 20 speakers with multiple recordings per class. A stronger target is 40 or more speakers with balanced classes. The exact target must be confirmed against available project resources.

### Label quality

Each recording should receive labels from at least two independent annotators. Resolve disagreements using a documented rule. Remove ambiguous recordings from the primary training set and retain them for abstention/error analysis.

## Feature and preprocessing plan

All feature extraction must use the same deterministic preprocessing for training and inference:

- Decode PCM WAV at 16 kHz, mono.
- Measure duration, RMS, clipping, silence ratio, and estimated signal-to-noise quality.
- Apply safe loudness normalization without removing expressive pitch or energy information.
- Use log-Mel spectrograms, MFCCs, deltas, delta-deltas, pitch statistics, energy statistics, zero-crossing rate, spectral centroid, bandwidth, roll-off, and voiced/unvoiced ratios.
- Preserve the existing 52-feature vector as a reproducible baseline.
- Avoid features that encode speaker identity, file naming, actor ID, or dataset source.
- Fit every scaler only on the training fold.

## Experiment matrix

Every experiment must use speaker-disjoint outer folds with random seed `19` and report Macro F1, balanced accuracy, per-class recall, confusion matrix, and abstention rate.

| Candidate | Input | Purpose | Production condition |
|---|---|---|---|
| Existing RBF SVM | 52 MFCC/delta features | Reproducible baseline | Already available |
| Feature RBF SVM | MFCC/delta + prosody/spectral features | Lightweight improvement | Must beat baseline on natural held-out speakers |
| Logistic Regression | Same engineered features | Stable, interpretable comparison | Use if it is more balanced than SVM |
| Gradient-boosted trees | Engineered features | Nonlinear comparison | Check overfitting carefully |
| Frozen speech embeddings + linear classifier | wav2vec 2.0/HuBERT/WavLM embeddings | Best expected accuracy candidate | Requires offline model availability and held-out gains |
| Fine-tuned speech encoder | Full waveform | Higher ceiling with enough data | Only after sufficient natural labeled data |

The final choice must be based on held-out speaker performance, not training accuracy or a single successful recording.

## Validation and anti-leakage rules

- Split by speaker before feature extraction and model selection.
- Use nested cross-validation for hyperparameter selection.
- Keep one untouched speaker-disjoint test set for the final report.
- Do not normalize, augment, or tune using test speakers.
- Report confidence intervals or fold variability when possible.
- Test separately on RAVDESS and natural recordings.
- Add an out-of-distribution test using microphone and environment combinations absent from training.
- Do not expose uncalibrated probabilities through the API.

## Rejection and uncertainty policy

The model must not force a label for unusable or unfamiliar audio. The engine should return a rejection when:

- The file is silent, clipped, corrupted, too short, or too noisy.
- The model's calibrated confidence is below the agreed threshold.
- The recording is outside the supported duration or format limits.

If calibrated confidence is later added, it must be calibrated on validation data and documented. Until then, return only the expression label and quality state.

## Phased implementation roadmap

### Phase 0 — Freeze the reproducible baseline

**Objective:** Preserve a known reference before changing the model.

**Tasks:**

- Record the current model configuration, feature schema, dataset checksum, and evaluation result.
- Verify the existing six-fold actor-disjoint scripts.
- Add a fixed prediction regression set from held-out speakers.

**Files:**

- Modify `docs/Voice-Tone-Experiment-Results.md`.
- Preserve `src/voice/features.py`, `src/voice/engine.py`, and existing research scripts.

**Dependencies:** Existing RAVDESS archive and current Python environment.

**Expected output:** Reproducible baseline report.

**Acceptance criteria:** Baseline Macro F1 remains approximately `0.5973` with no leakage.

**Estimated effort:** 0.5–1 day.

### Phase 1 — Collect and label natural tone data

**Objective:** Reduce the mismatch between training data and browser recordings.

**Tasks:**

- Define recording instructions and consent language.
- Collect balanced natural recordings from multiple speakers.
- Store metadata separately from audio.
- Apply double annotation and remove ambiguous samples from the primary set.

**Files:**

- Create a dataset README and annotation schema after the data location is confirmed.
- Do not commit private audio or personal metadata to Git.

**Dependencies:** Volunteer speakers, storage, annotation process, and consent approval.

**Expected output:** Versioned, balanced, speaker-grouped dataset.

**Acceptance criteria:** At least 20 speakers, all four labels represented, and no speaker appears in more than one evaluation split.

**Estimated effort:** 1–3 weeks, depending on recruitment.

### Phase 2 — Build the strongest lightweight model

**Objective:** Improve performance without requiring a large neural model at runtime.

**Tasks:**

- Add deterministic log-Mel, prosody, spectral, and voice-quality features.
- Compare RBF SVM, Logistic Regression, and gradient-boosted trees.
- Use nested speaker-disjoint validation.
- Add augmentation only inside training folds: controlled noise, gain, and small time perturbations.

**Files:**

- Modify `src/voice/features.py` only through versioned feature schemas.
- Create a dedicated experiment script under `scripts/`.
- Add unit and evaluation tests under `tests/`.

**Dependencies:** Phase 1 dataset and existing preprocessing tests.

**Expected output:** Auditable lightweight model and comparison report.

**Acceptance criteria:** It beats the baseline on the untouched natural-speaker test set and does not lose unacceptable performance on RAVDESS.

**Estimated effort:** 2–4 days after data is available.

### Phase 3 — Evaluate pretrained speech embeddings

**Objective:** Test the best expected accuracy approach.

**Tasks:**

- Extract frozen embeddings offline from wav2vec 2.0, HuBERT, or WavLM.
- Train regularized linear and shallow nonlinear classifiers.
- Compare CPU extraction cost, model size, latency, and accuracy.
- Keep the encoder version and checksum documented.

**Files:**

- Create `scripts/run_embedding_experiment.py`.
- Create a versioned embedding configuration under `models/` only after evaluation.
- Update this plan and the experiment report.

**Dependencies:** Natural labeled data, compatible model weights, disk space, and a reproducible offline environment.

**Expected output:** Evidence-based comparison against the lightweight model.

**Acceptance criteria:** A consistent improvement on unseen speakers justifies the added dependency and latency.

**Estimated effort:** 3–7 days.

### Phase 4 — Select, calibrate, and integrate

**Objective:** Turn the best validated candidate into a safe inference artifact.

**Tasks:**

- Freeze the selected model and preprocessing configuration.
- Calibrate uncertainty on validation data if probabilities are needed.
- Add rejection thresholds and quality gates.
- Keep training completely outside `analyze_voice()`.
- Integrate only through the existing `src.voice.analyze_voice` contract.
- Coordinate the integration commit with Hagar before changing the Streamlit branch.

**Files:**

- Modify `src/voice/model.py`, `src/voice/config.py`, and related feature modules only after approval.
- Add model metadata and update `docs/Voice-Architecture.md`.
- Add regression and integration tests.

**Dependencies:** Completed validation and selected model artifact.

**Expected output:** Versioned production candidate.

**Acceptance criteria:** Correct contract behavior, no training during inference, process-level model caching, acceptable latency, and no fabricated labels for rejected audio.

**Estimated effort:** 2–4 days.

### Phase 5 — Browser validation and monitoring

**Objective:** Verify behavior through the real Streamlit workflow.

**Tasks:**

- Test browser-recorded WAV files on supported browsers.
- Test silent, noisy, clipped, short, corrupt, and unsupported files.
- Compare app results with direct engine results.
- Record latency and failure rates without storing private audio.
- Document known limitations for the team.

**Files:**

- Update `docs/Moustafa-Hagar-Voice-Integration.md`.
- Update the shared test checklist.

**Dependencies:** Hagar's integration branch and a selected production candidate.

**Expected output:** Integration sign-off or a documented blocker list.

**Acceptance criteria:** Direct engine and Streamlit results agree for the same file, and all rejection cases display safe errors.

**Estimated effort:** 1–2 days.

## Recommended release gate

Do not label the model as reliable until all conditions below are met:

- [ ] Natural speaker-disjoint test Macro F1 meets the project target or the limitation is explicitly approved.
- [ ] No class has unacceptable recall hidden by the macro average.
- [ ] Neutral speech is represented and tested separately.
- [ ] Results are stable across microphones and environments.
- [ ] The model rejects low-quality and unfamiliar recordings safely.
- [ ] The selected model is faster and more maintainable than its accuracy benefit justifies.
- [ ] Hagar has an updated interface contract and manual test checklist.

## Progress tracking

- [x] Existing baseline documented.
- [x] Existing tone experiment documented.
- [ ] Natural dataset collection plan approved.
- [ ] Natural recordings collected and labeled.
- [ ] Lightweight feature model evaluated.
- [ ] Pretrained embedding candidates evaluated.
- [ ] Final model selected using speaker-disjoint held-out data.
- [ ] Rejection policy calibrated and tested.
- [ ] Production artifact integrated with `analyze_voice`.
- [ ] Streamlit integration verified with Hagar.

## Current recommendation

Do not replace the current model with the experimental tone model yet. First collect natural, speaker-disjoint data and evaluate the lightweight model and frozen pretrained speech embeddings under the same protocol. The best model is the one that improves unseen-speaker performance and remains safe and usable in the browser—not necessarily the model with the highest training score.
