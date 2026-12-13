# M09 — Comparisons: GREEN, CHROM and POS

**Project:** VitalSense AI — Team 19\
**Author:** Tala Arnaout, Biomedical Signal Processing & Validation Engineer\
**Task:** M09 — Comparisons\
**Branch:** `feature/biomedical-validation`

## Task and requirements

> **M09 — Comparisons (work plan, p. 10):** Evaluate GREEN, CHROM and POS on identical subjects/windows; use paired comparisons where appropriate. Do not rank methods from one subject.

| Requirement | Where it is done |
|---|---|
| Evaluate GREEN, CHROM and POS | §1 (methods), §2 (results) and `method_metrics_development.csv` |
| On identical subjects/windows | §1: same 25 subjects, same 0–40 s window, same processing after the colour step |
| Use paired comparisons where appropriate | §3 and `paired_comparisons_development.csv` |
| Do not rank methods from one subject | §4: all 25 subjects, leave-one-subject-out check; CHROM vs. POS is **not** ranked |

**Background:** in A2 the three methods were compared on subject 36 only, and all three gave 120.03 BPM. *“A one-subject result is insufficient for method ranking”* (A2 report, Table 19). This task is the full comparison.

---

## 1. Design

| Element | Choice |
|---|---|
| Subjects | The **25 eligible development subjects** (M05), the same for every method. Held-out subjects were not used: choosing a method is a development decision (M05 rule 4), and the script refuses held-out subjects |
| Window | 0–40 s on the video frame-rate grid (as A2) |
| Input | Mean R, G, B of the three A2 face regions (forehead, two cheeks), all 42 RGB files |
| Colour step | Each method turns the RGB of each region into one pulse signal (below) |
| After the colour step | Identical for all methods: combine the three regions, band-pass 0.7–3.5 Hz, Hann window, FFT, largest in-band peak |
| Reference | M04 contact-PPG reference at the video frame rate |
| Processing settings | Two, so that the result does not depend on one setting: **A2** (regions averaged as in A2, 1.5 BPM FFT bins; the frozen baseline) and **M06** (z-score per region, 0.1 BPM FFT bins; the changes proposed in M06) |

**Methods**

| Method | Colour step, per region |
|---|---|
| **GREEN** [1] | Green channel ÷ its mean − 1 (A2 method) |
| **CHROM** [2] | In 1.6 s windows (50 % overlap): each channel ÷ window mean; X = 3R − 2G, Y = 1.5R + G − 1.5B; both band-passed; S = X − (SD X / SD Y) · Y; Hann overlap-add |
| **POS** [3] | In 1.6 s sliding windows: each channel ÷ window mean; S1 = G − B, S2 = −2R + G + B; h = S1 + (SD S1 / SD S2) · S2; zero mean; overlap-add |

CHROM and POS use the colour **direction** of the pulse and cancel changes that affect all three channels equally (light intensity, many motion effects). GREEN does not.

**Implementation checks**

* On subject 36 all three methods give **120.03 BPM**, exactly the A2 smoke-test result.
* GREEN gives exactly the M06 values in both settings: the A2 baseline, and the M06 proposal P1 + P2.

## 2. Results per method (25 development subjects)

| Setting | Method | MAE (BPM) | RMSE | Median AE | Bias | Within ±5 | Errors > 10 |
|---|---|---|---|---|---|---|---|
| A2 | GREEN | 18.25 | 28.43 | 7.51 | −16.93 | 12 / 25 | 11 |
| A2 | **CHROM** | **2.10** | 4.38 | 1.50 | −1.62 | **23 / 25** | 2 |
| A2 | **POS** | **1.98** | 3.41 | 1.50 | −1.26 | **23 / 25** | 1 |
| M06 | GREEN | 7.60 | 14.48 | 1.40 | −7.23 | 17 / 25 | 6 |
| M06 | **CHROM** | **1.48** | 3.92 | 0.60 | −1.28 | **24 / 25** | 1 |
| M06 | **POS** | **1.85** | 3.52 | 0.90 | −1.10 | **22 / 25** | 1 |

## 3. Paired comparisons

Each pair is compared **subject by subject** on the same subjects, using the absolute error of each method:

* difference in MAE, with a paired bootstrap 95 % CI (10 000 resamples of subjects, seed 19);
* how many subjects each method wins (tie = difference of at most one 40 s FFT bin, ≈ 1.5 BPM);
* Wilcoxon signed-rank test, Holm-corrected for the 3 pairs in each setting.

A positive difference means the first method has the larger error.

| Setting | Pair | MAE difference (BPM) | 95 % CI | First better / tie / second better | Wilcoxon p (Holm) |
|---|---|---|---|---|---|
| A2 | GREEN − CHROM | **+16.15** | **8.34 to 25.03** | 0 / 12 / 13 | **0.0002** |
| A2 | GREEN − POS | **+16.27** | **8.52 to 24.91** | 0 / 11 / 14 | **0.0002** |
| A2 | CHROM − POS | +0.12 | −0.36 to 0.72 | 1 / 23 / 1 | 1.00 |
| M06 | GREEN − CHROM | **+6.12** | **1.71 to 11.46** | 1 / 16 / 8 | 0.14 |
| M06 | GREEN − POS | **+5.75** | **1.61 to 10.94** | 0 / 17 / 8 | 0.14 |
| M06 | CHROM − POS | −0.36 | −1.29 to 0.44 | 2 / 22 / 1 | 0.23 |

**Findings**

1. **CHROM and POS are clearly better than GREEN.** With A2 processing the MAE is lower by about 16 BPM, the CI is far from zero, and p = 0.0002. Of the 11 subjects with a GREEN error above 10 BPM, **CHROM and POS each bring 9 within 5 BPM** (8, 15, 18, 20, 27, 30, 38, 41, 48). With A2 processing, **no subject is worse** with CHROM or POS than with GREEN by more than one FFT bin.
2. With M06 processing, GREEN is already much better (7.60 BPM), so the gap is smaller (about 6 BPM). The CI still excludes zero, but after Holm correction the Wilcoxon test is not significant (p = 0.14): most subjects are now ties, and the gain comes from 8 subjects. In this setting CHROM is worse than GREEN on one subject (subject 3: 19.0 vs 13.2 BPM).
3. **CHROM and POS cannot be told apart.** 22–23 of 25 subjects are ties, the CI includes zero, and p ≥ 0.23.

## 4. No ranking from one subject

The ranking uses all 25 subjects. In addition, every subject was removed in turn to see whether the MAE ranking changes:

| Setting | Ranking (MAE, all subjects) | Removing one subject changes the ranking? |
|---|---|---|
| A2 | POS < CHROM < GREEN | **Yes:** without subject 3, CHROM comes before POS |
| M06 | CHROM < POS < GREEN | No |

**Conclusion:** the order of CHROM and POS **depends on the processing setting and on a single subject**. CHROM and POS are therefore **not ranked against each other**. The only robust ranking is **CHROM and POS ahead of GREEN**, which holds in both settings and does not depend on any single subject.

![Figure 1. Absolute error of each method for the 25 development subjects. Lines join the same subject; orange bars are medians; dashed line = 5 BPM.](fig_paired_errors_development.png)

## 5. Conclusions for the engine

1. **Replace GREEN with a chrominance-based method** (CHROM or POS) in the video engine (V07: *“complete CHROM and POS comparisons”*). On development subjects this reduces the MAE from 18.25 to about 2 BPM, without any rejection.
2. **Which one:** there is no evidence that one is better. Recommended for freezing: **CHROM with M06 processing**, which has the lowest development MAE (1.48 BPM) and the most subjects within ±5 BPM (24/25). POS is an equivalent alternative.
3. **GREEN's “weak signal” cases were GREEN-specific.** M06 found no pulse peak for subjects 27, 30 and 48 in the GREEN signal. CHROM and POS recover all three (error ≤ 4.5 BPM with A2 processing). The pulse was present in the colour direction but hidden by intensity changes in the green channel.
4. **Still difficult:** subjects 3 and 10, where all methods under-estimate.
5. **R1 outlook:** the development MAE of CHROM and POS (1.5–2.1 BPM) is below the 5 BPM target. This is **not yet R1 evidence**. The chosen method must be frozen and then tested once on the held-out subjects (M05). Only that result counts.

## 6. Limitations

* **25 subjects, one dataset:** UBFC-rPPG was recorded indoors, with little motion and a small, non-diverse group. The size of the gain can differ under other conditions.
* **Implementation choices:** CHROM and POS use the usual 1.6 s window and are applied per region before combining. Other choices (one combined skin region, other window lengths) were not tested.
* **Selection on development:** choosing the method with the lowest development MAE can slightly overstate its advantage. The held-out test corrects for this.

## References

1. Verkruysse, W., Svaasand, L. O., Nelson, J. S. (2008). Remote plethysmographic imaging using ambient light. *Optics Express*, 16(26), 21434–21445.
2. de Haan, G., Jeanne, V. (2013). Robust pulse rate from chrominance-based rPPG. *IEEE Transactions on Biomedical Engineering*, 60(10), 2878–2886. https://doi.org/10.1109/TBME.2013.2266196
3. Wang, W., den Brinker, A. C., Stuijk, S., de Haan, G. (2017). Algorithmic principles of remote PPG. *IEEE Transactions on Biomedical Engineering*, 64(7), 1479–1491.

## Files and where they go on GitHub

| File | What it is | Path in the repository |
|---|---|---|
| `method_comparison.py` | The code: GREEN, CHROM, POS, paired statistics, figure | `src/validation/method_comparison.py` |
| `test_method_comparison.py` | 12 automated tests (synthetic data) | `tests/validation/test_method_comparison.py` |
| `method_errors_development.csv` | Estimate and error per subject, method and setting (150 rows) | `docs/validation/M09/method_errors_development.csv` |
| `method_metrics_development.csv` | Metrics per method and setting | `docs/validation/M09/method_metrics_development.csv` |
| `paired_comparisons_development.csv` | Paired comparison per method pair and setting, with the leave-one-out check | `docs/validation/M09/paired_comparisons_development.csv` |
| `fig_paired_errors_development.png` | Figure 1 | `docs/validation/M09/fig_paired_errors_development.png` |
| `M09_Comparisons.md` | This report (GitHub version) | `docs/validation/M09/M09_Comparisons.md` |
| `M09_Comparisons.docx` | This report (Word version, for submission) | `docs/validation/M09/M09_Comparisons.docx` |

The RGB files are UBFC data and are **not** committed (M11).

From the repository root (needs `reference_audit.py`, `reference_hr.py` and `dsp_review.py` in `src/validation/`, and the M05 split file):

```
python src/validation/method_comparison.py --rgb <local RGB_Features folder> --ground-truth Working_Data/DATASET_2
python -m pytest tests/validation
```
