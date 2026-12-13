# Voice Tone Experiment Results

**Date:** 13 December 2026  
**Branch:** `feature/voice-engine`  
**Dataset:** Official RAVDESS audio archive  
**Archive MD5:** `bc696df654c87fed845eb13823edef8a`  
**Records:** 672 recordings from 24 actors  
**Evaluation:** Six actor-disjoint folds, seed `19`

## 1. Scope

This experiment evaluates explicit tone/prosody features without speech-to-text or word
detection. The existing production baseline remains unchanged.

The tone vector contains 41 features covering RMS energy, zero-crossing rate, spectral
statistics, pitch, pitch confidence, temporal slopes, duration, voiced ratio and pause
ratio. The combined research vector contains 93 features:

- 52 existing MFCC/delta features.
- 41 tone/prosody features.

## 2. Controlled baseline comparison

| Configuration | Macro F1 | Accuracy | Evaluation |
|---|---:|---:|---|
| Existing MFCC/delta RBF SVM | 0.5973 | 0.6220 | Actor-disjoint, seed 19 |
| MFCC/delta + tone RBF SVM | 0.6084 | 0.6354 | Actor-disjoint, seed 19 |

The tone-enhanced fixed RBF SVM improves Macro F1 by approximately `0.0112`, but it
does not reach the target of `0.70`.

## 3. Nested algorithm search

The algorithm search used six outer actor-disjoint folds and four inner actor-disjoint
folds for model selection. Scaling and hyperparameter selection were fitted inside the
training data only.

| Algorithm | Macro F1 | Accuracy | Notes |
|---|---:|---:|---|
| RBF SVM, nested search | 0.5916 | Not selected for summary | Two-value C/gamma grid |
| Linear SVM | 0.5895 | Not selected for summary | C grid |
| Logistic Regression | 0.6038 | 0.6176 | Best nested-search candidate |
| Random Forest | 0.5655 | Not selected for summary | 100 trees, small grid |

The fixed tone RBF SVM score of `0.6084` is the strongest tested configuration in this
run. The nested Logistic Regression result is lower at `0.6038`. No candidate reaches
Macro F1 `0.70`.

## 4. Decision

- [x] Keep the existing production model unchanged.
- [x] Train a separate research-only tone artifact for future analysis.
- [x] Document the experiment and limitations.
- [ ] Do not connect the tone artifact to `analyze_voice()` yet.
- [ ] Do not claim that the target Macro F1 has been achieved.
- [ ] Obtain additional natural, permitted recordings before making a deployment claim.

RAVDESS is acted speech and does not establish performance on natural user speech,
microphone conditions or clinical states. The current result supports further research,
not production replacement.

## 5. Research-only artifact

The artifact was trained on all 672 selected records only after the actor-disjoint
evaluation was completed. It is not connected to the live Voice engine.

- Model: `models/voice_tone_model.joblib`
- Config: `models/voice_tone_model_config.json`
- Model SHA-256: `f3fb8baeb1e3234d786b8d3a246a3572cb6e55d4468f57cfca5f6a69a4f978fc`
- Config SHA-256: `8e988980ebb314ca60a8c4f296578a0cc1d5e76b45d927efbb8ba8bb8e26bd0c`
- Model: standardized class-balanced RBF SVM, `C=10`, `gamma=scale`
- Classes: `Neutral`, `Happy`, `Sad`, `Angry`

## 6. Reproduction commands

```bash
.venv/bin/python scripts/run_tone_experiment.py \
  --archive /home/khatab/training_data/Audio_Speech_Actors_01-24.zip

.venv/bin/python scripts/compare_tone_algorithms.py \
  --archive /home/khatab/training_data/Audio_Speech_Actors_01-24.zip

.venv/bin/python scripts/train_tone_model.py \
  --archive /home/khatab/training_data/Audio_Speech_Actors_01-24.zip
```

The dataset remains outside Git. Derived experiment results are written under ignored
`results/` directories.
