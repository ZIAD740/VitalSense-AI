# Assignment 2 — Tone-Based Voice Machine Learning

**Owner:** Moustafa Ibrahim  
**Role:** Voice AI and Backend Support Engineer  
**Branch:** `feature/voice-engine`  
**Status:** Feature extraction and experiment runner implemented; RAVDESS evaluation pending

## Objective

Improve the Voice expression model using machine learning on how a person speaks,
without speech-to-text or word detection. The target is Macro F1 `>= 0.70`, evaluated
without actor leakage.

## Label decision

The project will not use `Depressed` as a prediction label. Depression is a clinical
condition and cannot be established from one short voice recording. The model will use
non-clinical vocal-expression labels only. `Neutral` is the closest current class for
normal talking. New labels such as `Fear` or `Engaged` require suitable labeled training
data and separate validation before they can be added.

## Verified baseline

- Dataset: RAVDESS audio-only subset.
- Selected recordings: 672.
- Actors: 24.
- Classes: Neutral, Happy, Sad, Angry.
- Baseline features: 52 MFCC/delta statistical features.
- Baseline model: standardized class-balanced RBF SVM.
- Evaluation: six actor-disjoint folds.
- Random seed: 19.
- Verified baseline Macro F1: `0.5973`.

## Proposed tone features

- Pitch/fundamental frequency statistics.
- Energy and loudness statistics.
- Voiced-frame ratio.
- Pause ratio.
- Speaking-rate proxy.
- Zero-crossing rate.
- Spectral centroid, bandwidth and roll-off.
- Temporal slopes for selected features.

The current tone extractor produces a stable 41-feature vector. It is research-only and
does not replace the production 52-feature baseline.

## Completed implementation

- [x] `src/voice/tone.py` added.
- [x] Tone feature names and stable feature ordering added.
- [x] Unvoiced and low-confidence pitch handling added.
- [x] Finite-value and shape validation added.
- [x] Tone feature unit tests added.
- [x] `scripts/run_tone_experiment.py` added.
- [x] Six actor-disjoint folds with seed 19 enforced.
- [x] Archive MD5 verification added.
- [x] Baseline versus MFCC/delta-plus-tone comparison implemented.
- [x] Progress and workflow documentation updated.

## Experiment command

The authorized raw RAVDESS archive is required and must remain outside Git:

```bash
.venv/bin/python scripts/run_tone_experiment.py \
  --archive /path/to/Audio_Speech_Actors_01-24.zip
```

Results are written to the ignored directory `results/tone_experiment/`.

## Remaining tasks

- [ ] Place the authorized raw RAVDESS ZIP in a local data directory.
- [x] Reproduce the baseline with the new runner.
- [x] Run the MFCC/delta-plus-tone experiment.
- [x] Compare multiple algorithms with nested actor-disjoint validation.
- [x] Record Macro F1, balanced accuracy, per-class metrics and confusion matrices.
- [x] Record fold variance for the algorithm search.
- [ ] Run tone-only and feature-ablation experiments.
- [ ] Record complete runtime and memory comparison.
- [ ] Test permitted browser/device recordings separately from RAVDESS metrics.
- [ ] Decide whether the new model is better than the baseline.
- [ ] Promote a new model only after review and Hagar's contract approval.

## Leakage and acceptance rules

- Actor IDs must be disjoint between training and test folds.
- Scaling, tuning, feature selection and calibration must use training data only.
- The held-out fold must not guide feature or model selection.
- No raw recordings or transcripts are committed.
- No Macro F1 result is claimed until the archive run completes successfully.
- The `0.70` target is reported honestly; it must not be forced by changing the protocol.

## Acceptance criteria

- [x] Tone feature extractor passes unit tests.
- [x] Experiment runner checks actor leakage.
- [x] Baseline result is reproduced.
- [x] Tone model is evaluated on the authorized archive.
- [x] Results and limitations are documented.
- [ ] A deployment decision is made using actor-disjoint evidence.
