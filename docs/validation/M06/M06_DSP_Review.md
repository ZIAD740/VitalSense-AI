# M06 — DSP Review

**Project:** VitalSense AI — Team 19\
**Author:** Tala Arnaout, Biomedical Signal Processing & Validation Engineer\
**Task:** M06 — DSP review\
**Branch:** `feature/biomedical-validation`

## Task and requirements

> **M06 — DSP review (work plan, p. 9):** Review 0.7–3.5 Hz filtering, normalization, FFT resolution, half-frequency and alternative-peak problems. Propose testable changes for Ziad to implement.

| Requirement | Where it is done |
|---|---|
| Review 0.7–3.5 Hz filtering | §3.1 |
| Review normalization | §3.2 |
| Review FFT resolution | §3.3 |
| Review half-frequency problems | §2 (diagnosis), §3.4 |
| Review alternative-peak problems | §2 (diagnosis), §3.5 |
| Propose testable changes for Ziad to implement | §4 (changes with exact specification), §6 (verification plan) |

---

## 1. What was reviewed

**Method under review:** the A2 GREEN heart-rate method (`evaluate_video.py`):

1. take the mean green value of three face regions (forehead, two cheeks) per frame;
2. use the 0–40 s window at the video frame rate;
3. divide each region by its mean, subtract 1, and average the three regions;
4. linear detrend, divide by SD, Butterworth band-pass 0.7–3.5 Hz (order 3, zero-phase);
5. Hann window and FFT (resolution ≈ 1.5 BPM);
6. the largest in-band peak × 60 = heart rate.

**Data:** RGB signals of all 42 subjects (`RGB_Features/`, extracted with the A2 extractor; no missing faces or empty values). The reference is the M04 contact-PPG reference at the video frame rate.

**Reproduction check:** re-running the A2 method on these RGB files gives the **same estimate as A2 for all 33 A2 subjects** (largest difference 6 × 10⁻¹² BPM). The data and the re-implementation are therefore correct.

**Development subjects only (M05):** every test uses the **25 eligible development subjects**. The held-out subjects were not used, and the script refuses them, so they stay a clean final test.

Each item was changed **one at a time**, with everything else kept as in A2. Error = video estimate − reference.

## 2. Diagnosis of the A2 errors

On the development subjects, A2 GREEN has MAE 18.25 BPM, with 11 errors larger than 10 BPM. For each of these 11, we checked where the true heart rate lies among the three largest spectral peaks:

| True heart rate is… | Subjects | Meaning |
|---|---|---|
| the 2nd peak | 5 (10, 18, 20, 38, 41) | The pulse is in the signal; the wrong peak was chosen |
| the 3rd peak | 2 (3, 8) | Same |
| not in the top 3 | 4 (15, 27, 30, 48) | The pulse is too weak in the signal |

Most of the wrong peaks are **low (43–67 BPM)**. In 3 subjects (20, 38, 48) the wrong peak is close to **half** the true heart rate.

## 3. Review of each item (25 development subjects)

| Item | Variant tested | MAE (BPM) | Median AE | Within ±5 | Errors > 10 |
|---|---|---|---|---|---|
| — | **A2 GREEN (no change)** | **18.25** | 7.51 | 12 | 11 |
| 3.1 Filtering | band 0.7–3.0 Hz | 18.25 | 7.51 | 12 | 11 |
| 3.1 Filtering | band 0.8–3.5 Hz | 13.51 | 3.00 | 14 | 9 |
| 3.1 Filtering | filter order 5 | 18.25 | 7.51 | 12 | 11 |
| 3.2 Normalization | 1 s moving-average | 17.29 | 3.00 | 13 | 11 |
| 3.2 Normalization | **z-score per ROI** | **8.04** | **1.50** | **17** | **7** |
| 3.3 FFT resolution | zero-pad to 0.1 BPM | 16.16 | 2.50 | 14 | 9 |
| 3.4 Half-frequency | 2× check, θ = 0.3 | 17.71 | 3.00 | 13 | 11 |
| 3.4 Half-frequency | 2× check, θ = 0.5 | 15.61 | 3.00 | 13 | 10 |
| 3.4 Half-frequency | 2× check, θ = 0.7 | 15.61 | 3.00 | 13 | 10 |
| 3.5 Alternative peaks | harmonic sum, weight 0.5 | 18.61 | 7.51 | 12 | 11 |
| 3.5 Alternative peaks | harmonic sum, weight 1.0 | 23.59 | 10.51 | 10 | 13 |

### 3.1 Filtering

The upper band limit (3.5 → 3.0 Hz) and a steeper filter (order 5) **change nothing**. The errors are not caused by high-frequency noise.

Raising the lower limit to 0.8 Hz (48 BPM) improves the result, because it removes some low wrong peaks. **It is not recommended**, for two reasons:

* it would hide every true heart rate below 48 BPM (for example, a fit person at rest);
* the value was chosen by looking at this dataset, whose heart rates are all above 60 BPM.

The A2 band (0.7–3.5 Hz, 42–210 BPM) is kept.

### 3.2 Normalization

In A2 each region is divided by its own mean and the three are averaged. A region with a large artefact (motion, hair, light change) therefore has a large relative variation and **dominates the average**.

Scaling each region to the same standard deviation before averaging (**z-score per ROI**) gives each region an equal vote. This is the largest improvement: **MAE 18.25 → 8.04 BPM. It fixed 5 subjects (15, 18, 20, 38, 41) and made none worse.** It has no parameter to tune, so it is not fitted to this dataset.

The 1 s moving-average normalization gives only a small gain.

### 3.3 FFT resolution

A 40 s window gives 1.5 BPM bins. A peak that falls between two bins loses part of its height, so a neighbouring wrong peak can win. Zero-padding to 0.1 BPM bins (applied to video **and** reference) removes this loss: **MAE 18.25 → 16.16 BPM**, and on top of z-score **8.04 → 7.60 BPM**. It has no parameter to tune.

### 3.4 Half-frequency detection

Rule tested: if the power near twice the chosen peak is at least θ × the peak power, take twice the frequency. On its own it helps a little (18.25 → 15.61 BPM). **On top of z-score and zero-padding it changes nothing** (7.60 → 7.60), and it adds a tuned threshold. Not recommended now.

### 3.5 Alternative peaks

Rule tested: among the 5 largest peaks, choose the one with the most power at f plus its harmonic 2f. **This made results worse** (18.61 and 23.59 BPM). A low wrong peak at half the heart rate also has a strong “harmonic”, namely the true heart rate, so the rule tends to favour the wrong peak. Not recommended.

## 4. Proposed changes for the video engine (implementation: Ziad, V07)

| # | Change | Evidence (25 development subjects) | Recommendation |
|---|---|---|---|
| **P1** | **z-score each ROI before averaging** | MAE 18.25 → 8.04; fixed 5, worse 0; no parameter | **Implement** |
| **P2** | **Zero-pad the FFT to 0.1 BPM bins**, in video **and** reference (M04) | With P1: MAE 8.04 → 7.60, errors > 10 BPM 7 → 6; no parameter | **Implement** |
| — | Band 0.8–3.5 Hz | Better here, but hides heart rates < 48 BPM; tuned to this dataset | Do not implement |
| — | Half-frequency 2× check | No gain after P1 + P2; adds a threshold | Do not implement now |
| — | Harmonic sum | Worse | Do not implement |

**Result of P1 + P2 on development:** MAE **7.60 BPM** (from 18.25), median absolute error 1.40, 17/25 within ±5 BPM, 6 errors > 10 BPM. It fixed 5 subjects and made none worse.

**Exact specification**

P1. In the GREEN signal, replace the region average:

```
z = values / values.mean(axis=1, keepdims=True) - 1          # as in A2
z = (z - z.mean(axis=1, keepdims=True)) / z.std(axis=1, keepdims=True)   # NEW
raw = z.mean(axis=0)
```

P2. In the spectrum, for video and reference alike:

```
n_fft = max(len(x), round(fs * 60 / 0.1))                    # 0.1 BPM bins
power = abs(rfft(x * hanning(len(x)), n=n_fft)) ** 2
freqs = rfftfreq(n_fft, 1 / fs)
```

Everything else (window, band, filter, peak = largest in-band power) stays as in A2.

## 5. Errors that remain after P1 + P2

6 development subjects still have errors larger than 10 BPM:

| Subject | Reference (0.1 BPM bins) | Error after P1 + P2 | True heart rate among top 3 peaks? | Next step |
|---|---|---|---|---|
| 3 | 101.2 | −13.2 | yes | Peak selection |
| 8 | 114.2 | −39.8 | yes | Peak selection |
| 10 | 117.1 | −11.7 | yes | Peak selection |
| 27 | 83.8 | −16.6 | no | Signal too weak → quality gate (M10) |
| 30 | 96.5 | −30.5 | no | Signal too weak → quality gate (M10) |
| 48 | 87.7 | −44.3 | no | Signal too weak → quality gate (M10) |

For the last three, no peak rule can recover the heart rate. These measurements should be **rejected** by a video-only quality check instead of being reported (M10). Other colour combinations (CHROM, POS) may also help, and are compared in M09.

## 6. Verification plan

1. **Implementation:** P1 and P2 are implemented in the video engine exactly as specified in §4 (Ziad, V07).
2. **Implementation check on development:** the engine is expected to give MAE 7.60 BPM on the 25 development subjects (per-subject values in `dsp_review_development.csv`, variant “P1 + P2”). A different value indicates that the implementation differs from the specification.
3. **Freeze:** the settings are frozen and the commit ID is recorded before any held-out test (M05, rule 5).
4. **Held-out test:** the frozen engine is run once on the held-out subjects, producing one result per subject (`subject, status, heart_rate_bpm`).
5. **Independent scoring:** the results are scored against the reference with `error_analysis.py` (M07), and R1 is reported.

## 7. Limitations

* **25 development subjects:** the improvements are estimates with wide uncertainty. Only the held-out test (§6) confirms them.
* **Several variants were tried:** choosing the best of many can look better than it is. P1 and P2 have no tuned parameter and fixed subjects without making any worse, which reduces this risk. Variants with thresholds were not recommended.
* **Same face regions as A2:** the ROI positions themselves were not reviewed here (Ziad, V05).
* **Reference for subjects 10, 18 and 37:** now computed at the video frame rate, which became available with the RGB files (M04 used the reference's own rate for these three; the difference is at most 0.1 BPM, well below the 1.5 BPM FFT bin).

## 8. Files and where they go on GitHub

| File | What it is | Path in the repository |
|---|---|---|
| `dsp_review.py` | The code: A2 method, the five reviewed items, the proposed changes | `src/validation/dsp_review.py` |
| `test_dsp_review.py` | 11 automated tests (synthetic signals) | `tests/validation/test_dsp_review.py` |
| `dsp_review_development.csv` | Result of every variant for every development subject (15 × 25 rows) | `docs/validation/M06/dsp_review_development.csv` |
| `M06_DSP_Review.md` | This review (GitHub version) | `docs/validation/M06/M06_DSP_Review.md` |
| `M06_DSP_Review.docx` | This review (Word version, for submission) | `docs/validation/M06/M06_DSP_Review.docx` |

The RGB files are UBFC data and are **not** committed (M11). The script reads them from a local folder.

From the repository root (needs `reference_audit.py` and `reference_hr.py` in `src/validation/`, and the M05 split file):

```
python src/validation/dsp_review.py --rgb <local RGB_Features folder> --ground-truth Working_Data/DATASET_2
python -m pytest tests/validation
```
