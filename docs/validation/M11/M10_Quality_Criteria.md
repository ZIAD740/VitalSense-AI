# M10 — Quality Criteria: Video-Only Rejection Indicators

**Project:** VitalSense AI — Team 19\
**Author:** Tala Arnaout, Biomedical Signal Processing & Validation Engineer\
**Task:** M10 — Quality criteria\
**Branch:** `feature/biomedical-validation`

## Task and requirements

> **M10 — Quality criteria (work plan, p. 10):** Agree on video-only rejection indicators with Ziad. Calibrate on development subjects and verify on held-out subjects. Review Hagar’s quality messages without medical claims.

Related lines in the work plan:

* **V08 — Quality gate (Ziad, p. 4):** “With Tala, develop video-only quality indicators such as face coverage, motion and peak strength. Reject unreliable signals rather than report misleading values.”
* **Interface contract (p. 12):** agreed error cases `INVALID_FILE, UNSUPPORTED_FORMAT, TOO_SHORT, NO_FACE, LOW_SIGNAL_QUALITY, SILENT_AUDIO, PROCESSING_ERROR`. For a rejected or error status, `heart_rate_bpm` is `null` and `error_code` and `message` are included. “Never return a fabricated health result when analysis fails.”
* **U05 — UI states (Hagar, p. 7):** “Provide actionable messages, e.g. better lighting or rerecord.”

| Requirement | Where it is done |
|---|---|
| Video-only rejection indicators, agreed with Ziad | §1 and `quality_gate.py`: four indicators, each mapped to an agreed error code; implementation in the engine: Ziad, V08 |
| Calibrate on development subjects | §2, `quality_indicators_development.csv`, `threshold_grid_development.csv`; thresholds frozen in `quality_gate_config.json` |
| Verify on held-out subjects | §3, `verification_heldout.csv`, `verification_summary.csv` (run once, after freezing) |
| Review Hagar’s quality messages without medical claims | §4: review criteria and the reviewed message set for each error code |

---

## 1. Video-only rejection indicators

**Engine.** The gate is defined for the engine recommended in M09: **CHROM** with the M06 processing (z-score per face region, FFT resolution 0.1 BPM, band 0.7–3.5 Hz, window 0–40 s).

**Rule.** Every indicator is computed from the **video only**: the face-detection flags and the mean R, G, B of the three A2 face regions. The contact-PPG reference is never used to accept or reject a video, or to choose the reported BPM. It is used only to calibrate (development) and to verify (held-out).

| Indicator (V08 term) | Definition | Threshold (frozen) | Error code |
|---|---|---|---|
| Recording length | Duration of the video | < 40 s | `TOO_SHORT` |
| **Face coverage** | Share of frames in 0–40 s with a detected face **and** valid face regions | < 0.90 | `NO_FACE` |
| **Peak strength** (SNR) | Power within ±0.1 Hz of the chosen peak and of its 2nd harmonic, divided by the rest of the 0.7–3.5 Hz power, in dB | < −3.0 dB | `LOW_SIGNAL_QUALITY` |
| Method agreement | \|CHROM BPM − POS BPM\| on the same video; two independent colour methods should find the same pulse | > 10.0 BPM | `LOW_SIGNAL_QUALITY` |
| **Motion** / lighting (intensity instability) | SD of the mean skin brightness in 0–40 s, % of its mean | reported only | — |

The checks are applied in this order: `TOO_SHORT`, then `NO_FACE`, then `LOW_SIGNAL_QUALITY`. When a check fails, the engine returns `status: "rejected"`, `heart_rate_bpm: null`, the `error_code` and a message (§4). It does not return a BPM.

**Motion.** The A2 bundle has no face-box positions or raw frames, so head motion cannot be measured directly. Brightness instability is the closest video-only proxy. It is reported but not used to reject, because it showed no relation to the error (§2). Ziad’s engine has the face box and can add a true motion measure in V08. It must be calibrated with the same procedure.

The remaining codes are file-level and are not signal-quality decisions: `INVALID_FILE` and `UNSUPPORTED_FORMAT` (file checks, B01/U08), and `PROCESSING_ERROR` (unexpected failure). `SILENT_AUDIO` belongs to the voice engine.

## 2. Calibration on development subjects

**Data.** The 25 eligible development subjects (M05 split, seed 19). The held-out subjects were not opened during calibration. The script reads them only in the `verify` step, and that step refuses to run until the frozen configuration exists.

**Indicators on development** (`quality_indicators_development.csv`):

| Indicator | Range on 25 subjects | Spearman ρ with \|error\| |
|---|---|---|
| Face coverage | 1.00 for all subjects | — (constant) |
| Duration | 60.9–68.6 s (all ≥ 40 s) | — |
| Peak strength (SNR) | −2.24 to 7.48 dB | −0.04 (p = 0.86) |
| CHROM–POS difference | 0.0–7.4 BPM | 0.13 (p = 0.53) |
| Intensity instability | 0.35–3.65 % | −0.24 (p = 0.24) |

**Error on development (no gate).** CHROM + M06 has MAE **1.48 BPM**, median 0.6 BPM, and 24 of 25 subjects within 5 BPM. Only **subject 3** is wrong (−19.0 BPM; video 82.2, reference 101.2 BPM).

**Main finding.** No video-only indicator separates subject 3 from the correct subjects:

* Subject 3 has SNR −0.94 dB. Four correct subjects have the same or a lower SNR: subject 10 (−2.24), 27 (−1.40), 30 (−1.14) and 24 (−0.94).
* Subject 3 has a CHROM–POS difference of 5.8 BPM. Two correct subjects have a larger one: subject 10 (7.4) and 30 (6.1).
* No correlation is significant (table above).

**Threshold grid** (`threshold_grid_development.csv`, 7 SNR × 5 agreement values):

| SNR min (dB) | Agreement max (BPM) | Accepted | Coverage | MAE (BPM) | Errors > 5 BPM |
|---|---|---|---|---|---|
| none | none | 25 | 100 % | 1.48 | 1 |
| **−3.0** | **10.0** | **25** | **100 %** | **1.48** | **1** |
| −2.0 | 10.0 | 24 | 96 % | 1.50 | 1 |
| −3.0 | 5.0 | 22 | 88 % | 0.76 | 0 |
| −1.0 | 10.0 | 22 | 88 % | 1.62 | 1 |
| 0.0 | 10.0 | 19 | 76 % | 0.75 | 0 |
| 1.0 | 10.0 | 18 | 72 % | 0.74 | 0 |

Removing subject 3 requires an agreement limit of 5 BPM. That limit also rejects two correct subjects (10 and 30), so coverage falls to **88 %**, below the R2 target of 90 %. It would also mean tuning a threshold to one subject, which M09 forbids for method choice and which applies equally here.

**Frozen decision.** The thresholds are set **just outside the range seen on development**:

* SNR ≥ −3.0 dB (development minimum −2.24 dB);
* CHROM–POS difference ≤ 10.0 BPM (development maximum 7.4 BPM);
* face coverage ≥ 0.90 (development: 1.00 for all);
* duration ≥ 40 s.

On development the gate rejects no subject: 25/25 accepted, MAE 1.48 BPM. Its job is to reject recordings **worse than anything in UBFC**: no face, a very weak pulse peak, or two methods that disagree strongly. This matches V08 (“reject unreliable signals rather than report misleading values”) without giving up coverage. Subject 3 remains a known error that the gate cannot detect (§5).

The thresholds, the development ranges, the development result and the SHA-256 of `quality_gate.py` are stored in `quality_gate_config.json`. The configuration was frozen **before** the held-out run.

## 3. Verification on held-out subjects

**Data.** The 12 eligible held-out subjects (11, 12, 13, 22, 25, 32, 35, 39, 40, 43, 45, 49). Subjects 5 and 46 are excluded by the reference rules (tie in 0–40 s, M02/M05), not by the gate. The script checks that the thresholds it uses equal the frozen ones and records the SHA-256 of the configuration (`3d6e56e2…8b8d17`) in the summary. The verification was run **once**, with no changes afterwards.

**Result** (`verification_summary.csv`):

| Measure | Held-out (12 subjects) | Development (25 subjects) |
|---|---|---|
| Accepted / rejected | 12 / 0 | 25 / 0 |
| Coverage of eligible attempts | **100 %** | 100 % |
| MAE | **1.84 BPM** | 1.48 BPM |
| Median absolute error | 0.70 BPM | 0.60 BPM |
| Errors > 5 BPM | 1 (subject 43) | 1 (subject 3) |
| Errors > 10 BPM | 1 (subject 43) | 1 (subject 3) |
| R1: MAE ≤ 5 BPM | **met** | — |
| R2: coverage ≥ 90 % | **met** | — |

**Indicators on held-out.** SNR ranged from −1.29 to 6.11 dB and the CHROM–POS difference from 0.0 to 5.8 BPM (subject 45, error −1.6 BPM). Face coverage was 1.00 for all. All values are inside the development range, so no held-out subject came near a threshold.

**The one large error.** Subject 43: video 90.4 BPM, reference 100.6 BPM, error −10.2 BPM. Its SNR (−1.29 dB) is the lowest of the held-out set but above the threshold, and its CHROM–POS difference is 0.2 BPM. Like subject 3, it is an error that the video-only indicators do not detect. Both show that a high-quality signal can still sit at the wrong frequency.

**Status of this result.** It is the held-out result of the frozen CHROM + M06 engine with the frozen gate, computed by the offline implementation in `quality_gate.py` on the A2 RGB features. It counts as R1/R2 evidence only after Ziad’s engine (V07/V08) reproduces it on the same subjects with the same settings: same estimates within 0.1 BPM, same accept/reject decisions. With 12 subjects, the MAE has wide uncertainty; one more error like subject 43 would raise it by about 0.8 BPM.

## 4. Review of Hagar’s quality messages (no medical claims)

The messages are shown in the Streamlit application (U05) for each error code returned by the engines. The review applies the criteria below to every message and to the success screen. The reviewed message set follows; Hagar’s interface uses these texts, or texts that meet the same criteria.

**Review criteria**

| # | Criterion | Not allowed (examples) |
|---|---|---|
| C1 | No diagnosis and no health judgement | “normal”, “abnormal”, “healthy”, “tachycardia”, “bradycardia”, “arrhythmia”, “your heart is fine” |
| C2 | No advice to change medical care | “no need to see a doctor”, “consult a doctor about this result” as a reaction to a BPM value |
| C3 | No BPM when the analysis is rejected | any number, estimate or “approximately” on a rejected screen (interface contract) |
| C4 | Actionable: says what the user can do | “error”, “failed” with no next step (U05) |
| C5 | Correct cause, in plain language | blaming the user for a processing error; technical terms (SNR, ROI, FFT) |
| C6 | No technical or private details | stack traces, file paths, subject IDs (interface contract) |
| C7 | Calm and short | alarming words (“warning”, “danger”), more than two sentences |
| C8 | Success screen states the limits | a BPM shown without “estimate” and “not a medical measurement” |

**Reviewed message set**

| Error code | Cause (from the engine) | Message to the user |
|---|---|---|
| `TOO_SHORT` | Video shorter than 40 s | “The video is too short. Please record at least 40 seconds, keeping your face in view.” |
| `NO_FACE` | Face found in < 90 % of frames | “We could not see your face clearly for enough of the video. Face the camera, keep still and make sure your whole face is in the frame.” |
| `LOW_SIGNAL_QUALITY` | Weak pulse peak or methods disagree | “The video quality was not good enough for an estimate. Try again in even, bright light, without moving or talking.” |
| `INVALID_FILE` | File cannot be read | “This file could not be opened. Please record or choose the video again.” |
| `UNSUPPORTED_FORMAT` | Format not supported | “This file type is not supported. Please use a supported video format (e.g. MP4 or MOV).” |
| `PROCESSING_ERROR` | Unexpected engine failure | “Something went wrong on our side. Please try again. If it happens again, try a different video.” |
| success | BPM estimated | “Estimated pulse rate: **NN BPM** (from video). This is an estimate for demonstration only and is not a medical measurement.” |

The success screen shows the BPM rounded to a whole number. The engine resolution is 0.1 BPM, but the expected error is larger, so one decimal place would suggest more precision than the method has. The screen does not colour or label the value as low, normal or high (C1).

## 5. Limitations

* **No indicator detects the remaining errors.** Subject 3 (development) and subject 43 (held-out) pass every check with a wrong BPM. The gate removes clearly unusable recordings; it does not guarantee a correct value.
* **Thresholds were set outside the observed range.** UBFC contains no recording bad enough to reject, so the thresholds could not be tuned on real failures. Phone recordings (more motion, poorer light) must be checked with the same procedure: collect development recordings, calibrate, freeze, verify.
* **Small samples:** 25 development and 12 held-out subjects, one dataset, indoor recordings, a non-diverse group.
* **Motion** is measured only by a brightness proxy (§1).
* **Offline implementation:** the gate was computed on the A2 RGB features. The engine implementation (Ziad, V08) must reproduce it (§3).

## Files and where they go on GitHub

| File | What it is | Path in the repository |
|---|---|---|
| `quality_gate.py` | The code: indicators, decision rule, calibration and verification | `src/validation/quality_gate.py` |
| `test_quality_gate.py` | 11 automated tests (synthetic data) | `tests/validation/test_quality_gate.py` |
| `quality_indicators_development.csv` | Indicators, estimate and error per development subject | `docs/validation/M10/quality_indicators_development.csv` |
| `threshold_grid_development.csv` | Coverage and error for each threshold pair (development) | `docs/validation/M10/threshold_grid_development.csv` |
| `quality_gate_config.json` | The frozen gate: thresholds, development ranges and result, code SHA-256 | `docs/validation/M10/quality_gate_config.json` |
| `verification_heldout.csv` | Indicators, decision, estimate and error per held-out subject | `docs/validation/M10/verification_heldout.csv` |
| `verification_summary.csv` | Held-out summary, configuration SHA-256, R1/R2 | `docs/validation/M10/verification_summary.csv` |
| `M10_Quality_Criteria.md` | This report (GitHub version) | `docs/validation/M10/M10_Quality_Criteria.md` |
| `M10_Quality_Criteria.docx` | This report (Word version, for submission) | `docs/validation/M10/M10_Quality_Criteria.docx` |

The RGB files and reference files are UBFC data and are **not** committed (M11).

From the repository root (needs `reference_audit.py`, `reference_hr.py`, `dsp_review.py` and `method_comparison.py` in `src/validation/`, and the M05 split file):

```
python src/validation/quality_gate.py calibrate --rgb <local RGB_Features folder> --ground-truth Working_Data/DATASET_2
python src/validation/quality_gate.py verify    --rgb <local RGB_Features folder> --ground-truth Working_Data/DATASET_2
python -m pytest tests/validation
```
