# M08 — Coverage

**Project:** VitalSense AI — Team 19\
**Author:** Tala Arnaout, Biomedical Signal Processing & Validation Engineer\
**Task:** M08 — Coverage\
**Branch:** `feature/biomedical-validation`

## Task and requirements

> **M08 — Coverage (work plan, p. 10):** Calculate coverage over eligible attempts and distinguish reference failure from video-engine failure. Report errors, rejection and accuracy/coverage trade-offs to avoid hiding failures.

> **R1/R2 (work plan, p. 14):** MAE ≤ 5 BPM and coverage ≥ 90% of eligible attempts. Report valid counts, failures and reference causes separately.

| Requirement | Where it is done |
|---|---|
| Calculate coverage over eligible attempts | §2 and `coverage_summary.csv` |
| Distinguish reference failure from video-engine failure | §3 and `coverage_by_subject.csv` (column `category`) |
| Report errors | §4 |
| Report rejection | §5 |
| Report accuracy/coverage trade-offs | §6, Figure 1 and `tradeoff_development.csv` |
| Avoid hiding failures | §2 (why the A2 coverage figure was misleading), §5, §6 |
| R2 assessment; valid counts, failures and reference causes separately | §2, §3 and §7 |

---

## 1. Engine, data and definitions

* **Engine evaluated:** the A2 GREEN method (frozen baseline, work plan V07). It was run on the RGB signals of **all 42 subjects**. On the 33 subjects that A2 processed it gives exactly the A2 results (same estimate and same error for each subject).
* **Reference:** M04 contact-PPG reference, 0–40 s, at the video frame rate.
* **Eligible attempt (M05):** a subject whose reference is valid in 0–40 s. Each eligible subject is one attempt.
* **Coverage** = valid estimates ÷ eligible attempts.

Every subject falls into exactly one category:

| Category | Meaning | In the coverage denominator? |
|---|---|---|
| Reference failure | The reference cannot be used in 0–40 s | **No.** Not an eligible attempt |
| Video-engine failure | The engine gives no estimate (no RGB, missing face or ROI in 0–40 s, bad or short video) | Yes, counts **against** coverage |
| Quality rejection | The engine rejects its own estimate (quality gate) | Yes, counts **against** coverage |
| Valid estimate | The engine gives a heart rate | Yes |

## 2. Coverage over eligible attempts

| | All | Development | Held-out |
|---|---|---|---|
| Subjects | 42 | 28 | 14 |
| Reference failures | 5 | 3 | 2 |
| **Eligible attempts** | **37** | **25** | **12** |
| Video-engine failures | 0 | 0 | 0 |
| Quality rejections | 0 | 0 | 0 |
| **Valid estimates** | **37** | **25** | **12** |
| **Coverage** | **100 %** | **100 %** | **100 %** |

**Comparison with A2.** A2 reported coverage **78.6 %** (33 of 42). That figure was misleading in two ways:

1. **It counted reference failures as engine failures.** All 9 A2 failures were *“Invalid reference data”*. The video engine itself never failed.
2. **4 of those 9 were not real reference problems** for the 0–40 s analysis. Subjects 10, 18, 37 and 49 have their repeated timestamp after 50 s (M03). They are eligible attempts and now have estimates.

## 3. Reference failures vs. video-engine failures

**Reference failures (5)**, not eligible attempts:

| Subject | Split | Reference cause |
|---|---|---|
| 1 | development | `TIE_IN_0_40S`: repeated timestamp inside 0–40 s |
| 4 | development | `TIE_IN_0_40S` |
| 9 | development | `TIE_IN_0_40S` |
| 5 | held-out | `TIE_IN_0_40S` |
| 46 | held-out | `TIE_IN_0_40S` |

**Video-engine failures: 0.** On the eligible attempts, a face was detected and all three regions were valid in every frame (RGB extraction log: 0 missed faces, 0 invalid ROIs, 0 empty values in all 42 recordings).

## 4. Errors of the valid estimates

| Metric | All | Development | Held-out |
|---|---|---|---|
| n (valid estimates) | 37 | 25 | 12 |
| MAE (BPM) | 19.02 | 18.25 | 20.63 |
| RMSE (BPM) | 29.44 | 28.43 | 31.45 |
| Median absolute error (BPM) | 4.50 | 7.51 | 4.50 |
| Bias (BPM) | −17.89 | −16.93 | −19.88 |
| Within ±5 BPM | 19 / 37 | 12 / 25 | 7 / 12 |
| Within ±10 BPM | 21 / 37 | 14 / 25 | 7 / 12 |

These include the 4 subjects that A2 did not process: 10 (−69.0 BPM), 18 (+10.5), 37 (0.0) and 49 (−25.5). On the other 33 subjects the values are identical to M07 (MAE 18.14 BPM).

## 5. Rejection

The A2 GREEN engine has **no quality gate**. It never rejects a measurement and reports a heart rate for every attempt. Of the 37 reported values, **16 are wrong by more than 10 BPM** (subjects 3, 8, 10, 11, 13, 15, 18, 20, 27, 30, 32, 38, 41, 43, 48, 49; 15 too low, 1 too high; from −69.0 to +10.5 BPM).

**The 100 % coverage therefore hides failures:** these 16 are failures reported as valid results. For a user, a wrong value is worse than an honest *“measurement failed, please retry”*.

## 6. Accuracy/coverage trade-off

**Test:** what happens to accuracy if the engine rejects its least reliable estimates? The indicator used is the **peak power fraction**: the share of in-band spectral power in the chosen peak. It is computed from the video only, and A2 already logged it. Estimates are rejected from the lowest fraction upwards.

The trade-off is computed on **development subjects only** (25), so that the held-out subjects remain available to verify a quality gate later (M10).

| Coverage kept | Lowest fraction kept | MAE (BPM) | Errors > 10 BPM |
|---|---|---|---|
| 100 % (25/25) | 0.034 | 18.25 | 11 |
| 92 % (23/25) | 0.046 | 18.07 | 10 |
| 88 % (22/25) | 0.051 | 18.76 | 10 |
| 80 % (20/25) | 0.057 | 16.66 | 8 |
| 72 % (18/25) | 0.067 | 14.59 | 6 |
| 60 % (15/25) | 0.084 | 6.70 | 3 |
| 40 % (10/25) | 0.114 | 6.90 | 2 |
| **28 % (7/25)** | **0.127** | **0.86** | **0** |
| 20 % (5/25) | 0.165 | 1.20 | 0 |

![Figure 1. Accuracy/coverage trade-off of A2 GREEN on the development subjects, rejecting the lowest peak power fraction first. Shaded: R1 (MAE ≤ 5 BPM). Dashed: R2 (coverage ≥ 90 %).](fig_tradeoff_development.png)

**Findings**

1. **No point meets R1 and R2 together.** At ≥ 90 % coverage the MAE stays around 18 BPM. MAE ≤ 5 BPM is reached only at **28 % coverage**.
2. The indicator carries real information: wrong estimates have a lower peak power fraction than correct ones (median 0.067 vs 0.145). But the two groups overlap, so rejecting by this indicator alone removes many correct estimates before the wrong ones are gone.

## 7. R2 assessment and reasons

**R2 (coverage ≥ 90 % of eligible attempts): formally MET**, with 100 % (37/37; development 25/25, held-out 12/12). Valid counts, failures and reference causes are reported separately (§2, §3).

**But R1 and R2 together are NOT MET**, and the 100 % is reached only because nothing is rejected:

1. **No quality gate:** 16 of 37 reported values are wrong by > 10 BPM (§5).
2. **Wrong peaks can be strong:** a single spectral indicator cannot separate wrong from correct estimates well enough (§6).
3. **The signal processing itself loses accuracy:** M06 shows that two changes (z-score per ROI and finer FFT bins) reduce the development MAE from 18.25 to 7.60 BPM *before any rejection*. With a better engine, much less rejection is needed to reach R1.

**Next steps:** implement the M06 changes (V07), develop video-only quality indicators with Ziad (V08/M10), then recompute this coverage table and trade-off for the new engine. The aim is a point with MAE ≤ 5 BPM at coverage ≥ 90 %.

## 8. Limitations

* **Offline engine:** the engine was run on extracted RGB files. Failures that occur only in the live app (camera errors, a short clip, no face during capture) are not represented. In the app they will count as video-engine failures.
* **One indicator, 25 subjects:** the trade-off uses one indicator on 25 development subjects. Its shape is an estimate. The final quality gate is calibrated and verified in M10.
* **Baseline only:** these results describe the A2 GREEN baseline, not the improved engine.

## 9. Files and where they go on GitHub

| File | What it is | Path in the repository |
|---|---|---|
| `coverage.py` | The code: attempts, failure categories, coverage, errors, trade-off | `src/validation/coverage.py` |
| `test_coverage.py` | 8 automated tests (synthetic data) | `tests/validation/test_coverage.py` |
| `coverage_by_subject.csv` | One row per subject (42): category, reference cause, video status, estimate, error | `docs/validation/M08/coverage_by_subject.csv` |
| `coverage_summary.csv` | Coverage and errors for all / development / held-out | `docs/validation/M08/coverage_summary.csv` |
| `tradeoff_development.csv` | Accuracy vs. coverage (development) | `docs/validation/M08/tradeoff_development.csv` |
| `fig_tradeoff_development.png` | Figure 1 | `docs/validation/M08/fig_tradeoff_development.png` |
| `M08_Coverage.md` | This report (GitHub version) | `docs/validation/M08/M08_Coverage.md` |
| `M08_Coverage.docx` | This report (Word version, for submission) | `docs/validation/M08/M08_Coverage.docx` |

The RGB files are UBFC data and are **not** committed (M11).

From the repository root (needs `reference_audit.py`, `reference_hr.py` and `dsp_review.py` in `src/validation/`, and the M05 split file):

```
python src/validation/coverage.py --rgb <local RGB_Features folder> --ground-truth Working_Data/DATASET_2
python -m pytest tests/validation
```
