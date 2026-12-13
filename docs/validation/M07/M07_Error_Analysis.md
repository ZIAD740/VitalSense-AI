# M07 — Error Analysis

**Project:** VitalSense AI — Team 19\
**Author:** Tala Arnaout, Biomedical Signal Processing & Validation Engineer\
**Task:** M07 — Error analysis\
**Branch:** `feature/biomedical-validation`

## Task and requirements

> **M07 — Error analysis (work plan, p. 10):** Calculate MAE, RMSE, median absolute error, bias and correlation where useful, with sample counts. Produce scatter and Bland–Altman plots and limits of agreement, noting assumptions and limitations.

| Requirement | Where it is done |
|---|---|
| MAE, RMSE, median absolute error, bias | §2 and `error_metrics.csv` |
| Correlation where useful | §2 and §5 |
| With sample counts | `n` in every row of §2 and `error_metrics.csv` |
| Scatter plot | §3, Figure 1 (`fig_scatter.png`) |
| Bland–Altman plot and limits of agreement | §3 and §4, Figure 2 (`fig_bland_altman.png`) |
| Assumptions and limitations | §4 and §7 |
| Final deliverable (p. 10): reproducible figures, R1 assessment, reasons for missed targets | Figures from `error_analysis.py`; §6 |

---

## 1. Data analysed

| Input | Source |
|---|---|
| Video estimates | A2 GREEN baseline (`hr_results.csv`). Only the video columns are used; the reference columns are dropped before pairing (M05 rule) |
| Reference | M04 `reference_hr.csv` (contact-PPG FFT, 0–40 s) |
| Eligibility and split | M05 `subject_split.csv` |

* Eligible subjects (M05): **37**.
* Scored pairs (eligible, valid reference, video estimate available): **33** (22 development, 11 held-out).
* Eligible but not scored: subjects **10, 18, 37, 49**. A2 never ran the video for them, because the old whole-file reference rule rejected them (M03). They are not scored here. Their effect on coverage is handled in M08.

Error = video estimate − reference. A negative error means the video **under-estimates** the heart rate.

## 2. Metrics

| Metric | All | Development | Held-out |
|---|---|---|---|
| **n (pairs)** | **33** | **22** | **11** |
| **MAE** (BPM) | **18.14** | 17.12 | 20.19 |
| **RMSE** (BPM) | **28.37** | 26.40 | 31.94 |
| **Median absolute error** (BPM) | **4.50** | 5.25 | 4.50 |
| **Bias** (mean error, BPM) | **−17.51** | −16.58 | −19.37 |
| SD of errors (BPM) | 22.66 | 21.03 | 26.64 |
| 95 % limits of agreement (BPM) | −61.9 to +26.9 | −57.8 to +24.6 | −71.6 to +32.8 |
| Within ±5 BPM | 18 / 33 | 11 / 22 | 7 / 11 |
| Within ±10 BPM | 20 / 33 | 13 / 22 | 7 / 11 |
| Pearson r | 0.41 | 0.54 | 0.02 |

These values reproduce the A2 report exactly (MAE 18.14, RMSE 28.37, median 4.50, bias −17.51, SD 22.66, 18/33 and 20/33).

## 3. Figures

![Figure 1. Video estimate vs. contact-PPG reference. Shaded band = ±5 BPM around the identity line; dashed line = half of the reference.](fig_scatter.png)

![Figure 2. Bland–Altman plot: difference (estimate − reference) vs. mean of the two, with bias and 95 % limits of agreement.](fig_bland_altman.png)

## 4. Limits of agreement and their assumptions

The limits of agreement (bias ± 1.96 SD) describe the range expected to contain 95 % of differences **if** their assumptions hold.

| Assumption | Check | Result |
|---|---|---|
| Differences approximately normal | Shapiro–Wilk test | **Not met** (p ≤ 0.003 in all groups). The errors are bimodal: most are close to 0, and a separate group lies between −16.5 and −67.5 BPM |
| No proportional bias (error does not change with heart rate) | Regression of difference on mean | Not detected (slope 0.30, p = 0.21) |
| One independent pair per subject | Design | Met: one 40 s window per subject |
| Enough pairs for stable limits | 95 % CI of each limit | ± 13.9 BPM (all), ± 31.0 BPM (held-out, n = 11): wide |

**Consequence:** because the differences are not normal, the limits −61.9 to +26.9 BPM are **descriptive only** and should not be read as a prediction interval. The median absolute error and the counts within ±5 / ±10 BPM describe this error distribution better.

## 5. Correlation

Pearson r = 0.41 (0.54 development, 0.02 held-out). Correlation measures whether estimate and reference rise together, **not whether they agree**. A method can correlate well and still be biased. Here r is pulled down by the large under-estimates. With n = 11 the held-out value is very unstable. Correlation is therefore reported for completeness and is **not** used for acceptance.

## 6. R1 assessment and reasons for the missed target

**R1: MAE ≤ 5 BPM on valid estimates → NOT MET** (MAE 18.14 BPM, n = 33; development 17.12, held-out 20.19).

Why the target was missed:

1. **The error comes from a small group of large under-estimates.** 13 / 33 subjects have an error below −10 BPM (−16.5 to −67.5 BPM): subjects 3, 8, 11, 13, 15, 20, 27, 30, 32, 38, 41, 43, 48. The other **20 subjects have MAE 2.4 BPM** (largest error 9.0 BPM). The method usually works, but when it fails it fails by a lot.
2. **Some failures are at half the heart rate.** In 4 of the 13 (subjects 13, 20, 38, 48), twice the estimate is within 6 BPM of the reference. The FFT picked a peak near half the true frequency (Figure 1, dashed line). This points to the spectral peak selection (M06).
3. **The other 9 large errors are not explained by a simple harmonic.** Motion, lighting changes or noise peaks inside 0.7–3.5 Hz are plausible causes (M01). They cannot be confirmed without the RGB signals (M06/M10).
4. **No quality gate.** The A2 baseline reports every estimate, including ones from weak signals. A video-only quality check (M10) could reject some of these instead of reporting a wrong value. The effect on coverage is assessed in M08.
5. **Reference resolution.** The FFT reference has a resolution of about 1.5 BPM, and the time base can shift it by up to 3 BPM (M04). This matters for small errors but does not explain errors of 16–68 BPM.

## 7. Limitations

* **Small sample:** 33 pairs, 11 held-out. All estimates have wide uncertainty (§4).
* **Baseline, not a new method:** these are the A2 GREEN results, which the team already knows for all subjects. The held-out split will only be a true test for a **new**, frozen method (M05).
* **One window per subject:** the results do not show how the error varies within a recording.
* **Dataset scope:** UBFC-rPPG was recorded in controlled indoor conditions with a small and not diverse group. The results do not apply to phone cameras, other lighting or other skin tones without new testing.
* **4 eligible subjects without an estimate** (10, 18, 37, 49) are not part of these metrics.

## 8. Files and where they go on GitHub

| File | What it is | Path in the repository |
|---|---|---|
| `error_analysis.py` | The code: pairing, metrics, figures | `src/validation/error_analysis.py` |
| `test_error_analysis.py` | 7 automated tests (synthetic numbers) | `tests/validation/test_error_analysis.py` |
| `error_metrics.csv` | Metrics with sample counts: all / development / held-out | `docs/validation/M07/error_metrics.csv` |
| `fig_scatter.png` | Figure 1 | `docs/validation/M07/fig_scatter.png` |
| `fig_bland_altman.png` | Figure 2 | `docs/validation/M07/fig_bland_altman.png` |
| `M07_Error_Analysis.md` | This report (GitHub version) | `docs/validation/M07/M07_Error_Analysis.md` |
| `M07_Error_Analysis.docx` | This report (Word version, for submission) | `docs/validation/M07/M07_Error_Analysis.docx` |

## 9. How to reproduce

From the repository root. This needs `protocol.py` (M05) in `src/validation/`, and the M04 and M05 output files.

Run on the A2 baseline: `python src/validation/error_analysis.py --a2-hr-results <path to hr_results.csv>`

Run on a new video result file (columns `subject, status, heart_rate_bpm`): `python src/validation/error_analysis.py --predictions <file> --label "<method name>"`

Run the tests: `python -m pytest tests/validation`
