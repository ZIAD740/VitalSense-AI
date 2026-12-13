# M12 — Scientific Writing: Video Validation

**Project:** VitalSense AI — Team 19\
**Author:** Tala Arnaout, Biomedical Signal Processing & Validation Engineer\
**Task:** M12 — Scientific writing\
**Branch:** `feature/biomedical-validation`

## Task and requirements

> **M12 — Scientific writing (work plan, p. 10):** Prepare methods, results, limitations and references. Evaluate user understanding after required approval; contribute to the risk register.

| Requirement | Where it is done |
|---|---|
| Methods | §1 |
| Results | §2 |
| Limitations | §3 |
| References | §6 |
| Evaluate user understanding after required approval | §4: procedure ready; **not run**, approval not yet obtained (M11) |
| Contribute to the risk register | §5 |

This text covers the scientific validation of the **video** heart-rate workflow (Tala’s part, tasks M01–M11). It is written to be used directly in the team report. Every number is taken from the output files of the task named in brackets.

---

## 1. Methods

### 1.1 Dataset

The UBFC-rPPG DATASET_2 [1] was used: 42 subjects (IDs 1, 3–5, 8–18, 20, 22–27, 30–49) found in the four project archives. Each subject has an uncompressed facial video (`vid.avi`, 640 × 480) and a reference file `ground_truth.txt` with three rows: contact photoplethysmography (PPG) from a finger pulse oximeter, the oximeter’s heart rate (HR) and timestamps in seconds.

All 42 subjects agreed to data sharing in the dataset agreement. Subject 27 refused the use of their image, and the dataset README forbids facial images of subjects 21 and 27 (subject 21 is not in the archives). No facial image of any subject is shown (M11).

Face-region colour signals were taken from the A2 extractor: per frame, the mean R, G and B of three face regions (forehead and two cheeks). No face was missed and no region was invalid in any of the 42 recordings.

### 1.2 Reference quality audit (M02)

Every reference file was read without modification. For each subject we checked:

* missing values (NaN/inf) in each row;
* sampling rate ((N − 1) / duration, and the median, minimum and maximum interval between samples);
* repeated timestamps (ties) and backward timestamps;
* gaps longer than 250 ms (≈ one beat at the 3.5 Hz upper band limit).

Each check was reported for the whole file and for the 0–40 s analysis window. The audit also flagged oximeter HR values outside 30–220 BPM and runs of ≥ 10 identical PPG samples.

### 1.3 Repeated timestamps (M03)

For every subject with a tie, five rules were compared:

* rejection of the whole file (A2 rule);
* rejection only for ties inside 0–40 s;
* merging tied samples and averaging their PPG (collapse);
* spreading tied samples evenly between their neighbours (spacing). This is rejected if more than two samples share a time, the tie is at the first or last sample, or a timestamp would move by more than 150 ms;
* the spacing rule applied only inside 0–40 s.

The effect of each rule was measured as the change in the reference heart rate. Repaired timestamps were used for sensitivity analysis only, because a repair cannot establish the true sample times.

### 1.4 Reference heart rate (M04)

The contact PPG varies with the blood volume in the finger at each heartbeat, so its dominant frequency is the heart rate [4, 5]. The reference heart rate is the dominant frequency of the contact PPG in the same 0–40 s window and on the same time grid as the video analysis:

1. time zero is the first sample;
2. linear resampling at the video frame rate (N = int(40 · fs));
3. linear detrending and division by the standard deviation;
4. third-order Butterworth band-pass 0.7–3.5 Hz, zero-phase;
5. Hann window and one-sided FFT;
6. the frequency of the largest in-band power bin × 60.

The FFT resolution is ≈ 1.5 BPM. When the video engine uses zero-padding to 0.1 BPM bins (M06), the reference uses the same padding.

The oximeter HR was kept as a separate descriptive mean and never used as the reference. Synchronisation was reviewed in two ways:

* by comparing reference samples with decoded video frames (33 videos decoded in A2);
* by recomputing the reference with video frame times (frame index ÷ fps) instead of the logged timestamps.

Because no common clock or pulse-transit-time calibration exists, only heart **rates** are compared, not waveforms.

### 1.5 Evaluation protocol (M05)

The analysis window is 0–40 s. A subject is eligible when its reference is valid in that window. Reference failures are reported separately from video failures. A video failure or a quality rejection on an eligible subject counts against coverage.

All 42 subject IDs were split into development and held-out sets. The split is stratified by frame rate (≈ 23 Hz or ≈ 30 Hz) and reference status, using a seeded permutation (seed 19, one third held out). The split file is frozen with a SHA-256 hash.

To prevent reference leakage:

* the video engine receives only the video;
* the reference BPM is never used to choose a peak, ROI or method;
* predictions are written before they are joined with the reference, and files that contain reference columns are refused;
* settings are chosen on development subjects and frozen before held-out testing.

### 1.6 Error analysis (M07)

Error is defined as estimate − reference. We report n, MAE, RMSE, median absolute error, bias (mean error), SD, the number of errors within ±5 and ±10 BPM, and Pearson r.

Limits of agreement were computed as bias ± 1.96 SD with approximate 95 % confidence intervals [9, 10]. We checked their assumptions with the Shapiro–Wilk normality test [11] and a regression of difference on mean (proportional bias). Results are given for all subjects, for development and for held-out. Requirement R1 is MAE ≤ 5 BPM.

### 1.7 DSP review (M06)

The A2 GREEN method [2, 3] was re-implemented on the face-region signals and checked against the A2 results. Each processing step was then changed **one at a time** on the 25 eligible development subjects:

* filtering: band edges and filter order;
* normalisation: per-region moving average, and z-score per region before averaging;
* FFT resolution: zero-padding to 0.1 BPM bins;
* half-frequency correction: doubling the peak when the power near 2f is at least θ × the peak power;
* alternative peaks: a harmonic-sum peak choice.

For each wrong estimate we checked whether the true heart rate was among the three largest spectral peaks. Changes with no tuned parameter and no subject made worse were proposed to the engine (implementation: Ziad, V07).

### 1.8 Coverage (M08)

Every subject was placed in exactly one category: reference failure, video-engine failure, quality rejection or valid estimate. Coverage is valid estimates ÷ eligible attempts (R2: ≥ 90 %). The A2 GREEN engine was run on all 42 subjects. The accuracy/coverage trade-off was computed on development subjects by rejecting estimates with the lowest peak power fraction first.

### 1.9 Method comparison (M09)

GREEN [2], CHROM [6] and POS [7] were applied to the same 25 development subjects and the same window. Only the colour step differed:

* CHROM: 1.6 s windows, 50 % overlap, Hann overlap-add;
* POS: 1.6 s sliding window.

All later steps were identical. Two processing settings were used: A2 (frozen baseline) and M06 (z-score per region, 0.1 BPM bins).

Each pair of methods was compared subject by subject on absolute error, with three measures:

* the MAE difference with a paired bootstrap 95 % CI [15] (10 000 resamples of subjects, seed 19);
* the number of subjects each method wins (tie = difference ≤ one 40 s FFT bin, 1.51 BPM);
* the Wilcoxon signed-rank test [16] with Holm correction [17] for the three pairs.

A leave-one-subject-out check tested whether the ranking depends on a single subject.

### 1.10 Quality criteria (M10)

Video-only rejection indicators were defined for the recommended engine (CHROM, M06 setting), each mapped to an error code of the interface contract:

| Indicator | Threshold | Error code |
|---|---|---|
| Duration | < 40 s | `TOO_SHORT` |
| Face coverage (frames with a face and valid regions) | < 0.90 | `NO_FACE` |
| Peak strength (SNR) | < −3.0 dB | `LOW_SIGNAL_QUALITY` |
| \|CHROM − POS\| | > 10 BPM | `LOW_SIGNAL_QUALITY` |

Brightness instability was recorded as a motion proxy. The thresholds were calibrated on the development subjects only, frozen in a configuration file with its SHA-256, and then verified **once** on the held-out subjects. The user messages for each error code were reviewed against eight criteria, including no diagnosis, no BPM on rejection and an actionable next step.

### 1.11 Software

Python 3 with NumPy, SciPy [12], pandas and Matplotlib. All steps are scripts in `src/validation/`, each with automated tests on synthetic data (95 tests in total for M02–M10). Every table and figure is regenerated by one command per task.

## 2. Results

### 2.1 Reference quality (M02)

* All 42 files were complete, with no NaN and no backward time, and all were longer than 40 s (46.2–68.6 s).
* Sampling rate: 23.18–29.97 Hz, with three subjects at ≈ 23 Hz. The intervals between samples were irregular (10–40 ms jitter).
* **9 subjects had repeated timestamps** (11 tied pairs). These are exactly the 9 A2 “Invalid reference data” failures. In 5 subjects (1, 4, 5, 9, 46) the tie lies inside 0–40 s; in 4 subjects (10, 18, 37, 49) it lies only after 50 s.
* 9 subjects had a gap > 250 ms inside the window (largest 952 ms).
* The oximeter HR contained dropout values (1–2.7 BPM) in 4 subjects.

### 2.2 Repeated timestamps (M03)

Every rule that accepted a subject gave the **same reference heart rate (difference 0.00 BPM)**. The spacing rule reproduced the A2 decisions and timestamp shifts exactly (20–88 ms). The rules accepted:

* whole-file rule: 0/9;
* window rule: 4/9;
* collapse: 9/9;
* spacing: 6/9;
* window spacing: 9/9.

### 2.3 Reference definition (M04)

* **37 of 42 references were valid.** For the 33 A2 subjects they reproduced the A2 reference exactly (largest difference 6 × 10⁻¹² BPM).
* The oximeter mean differed from the PPG reference by more than 10 BPM in 5 subjects. In 3 of these the cause was dropouts; for example, subject 20 shows 51.1 BPM instead of 132.0 BPM.
* Synchronisation: there was one reference sample per video frame in 33/33 videos. However, the logged reference times differed from the frame times by up to 661 ms inside the window (median of the per-subject maximum: 207 ms). Recomputing the reference with frame times changed it by 0 BPM in 17, 1.5 BPM in 13 and 3.0 BPM in 3 subjects.

### 2.4 Protocol (M05)

37 subjects were eligible. The split has 28 development subjects (25 eligible) and 14 held-out subjects (12 eligible). The 5 ineligible subjects (1, 4, 9 development; 5, 46 held-out) all have a repeated timestamp inside 0–40 s.

### 2.5 Error analysis of the A2 GREEN baseline (M07)

The A2 results cover 33 subjects:

| Metric | All | Development | Held-out |
|---|---|---|---|
| n | 33 | 22 | 11 |
| MAE (BPM) | 18.14 | 17.12 | 20.19 |
| RMSE (BPM) | 28.37 | 26.40 | 31.94 |
| Median absolute error (BPM) | 4.50 | 5.25 | 4.50 |
| Bias (BPM) | −17.51 | −16.58 | −19.37 |
| 95 % limits of agreement (BPM) | −61.9 to +26.9 | −57.8 to +24.6 | −71.6 to +32.8 |
| Within ±5 / ±10 BPM | 18 / 20 of 33 | 11 / 13 of 22 | 7 / 7 of 11 |
| Pearson r | 0.41 | 0.54 | 0.02 |

* **R1 (MAE ≤ 5 BPM) was not met** by the baseline.
* The errors were not normally distributed (Shapiro–Wilk p ≤ 0.003), so the limits of agreement are descriptive only. No proportional bias was found (slope 0.30, p = 0.21).
* The error came from 13 large under-estimates (−16.5 to −67.5 BPM). The other 20 subjects had MAE 2.4 BPM. In 4 of the 13 (subjects 13, 20, 38, 48) the estimate was close to half the reference, which indicates a sub-harmonic spectral peak.

### 2.6 DSP review of GREEN (M06)

The re-implementation reproduced the A2 estimate for all 33 A2 subjects (largest difference 6 × 10⁻¹² BPM). On the 25 development subjects, A2 GREEN has MAE 18.25 BPM with 11 errors > 10 BPM. In 7 of these 11 the true heart rate was the 2nd or 3rd largest peak; in 4 it was not among the top 3.

| Change (one at a time) | MAE (BPM) | Errors > 10 BPM |
|---|---|---|
| None (A2 GREEN) | 18.25 | 11 |
| Upper band 3.0 Hz, or filter order 5 | 18.25 | 11 |
| Lower band 0.8 Hz | 13.51 | 9 |
| **z-score per region (P1)** | **8.04** | 7 |
| Zero-padding to 0.1 BPM (P2) | 16.16 | 9 |
| **P1 + P2** | **7.60** | **6** |
| Harmonic-sum peak choice | 18.61–23.59 | 11–13 |

* P1 + P2 fixed 5 subjects and made none worse. Neither has a tuned parameter, so both were proposed for the engine.
* The 0.8 Hz band was not proposed: it would hide heart rates below 48 BPM and was tuned to this dataset.
* The half-frequency check gave no gain after P1 + P2.
* The harmonic-sum rule made results worse.

### 2.7 Coverage (M08)

| | All | Development | Held-out |
|---|---|---|---|
| Subjects | 42 | 28 | 14 |
| Reference failures | 5 | 3 | 2 |
| Eligible attempts | 37 | 25 | 12 |
| Video-engine failures / quality rejections | 0 / 0 | 0 / 0 | 0 / 0 |
| **Coverage** | **100 %** | **100 %** | **100 %** |
| MAE of A2 GREEN (BPM) | 19.02 | 18.25 | 20.63 |

* The A2 figure of 78.6 % coverage counted reference failures as engine failures. In addition, 4 of its 9 failures (10, 18, 37, 49) have their tie after 50 s and are eligible.
* With no quality gate, 16 of 37 GREEN values were wrong by more than 10 BPM.
* Rejecting by peak power fraction reached MAE ≤ 5 BPM only at 28 % coverage (development).
* R2 was formally met, but R1 and R2 were **not met together** by the baseline.

### 2.8 Method comparison (M09)

**MAE on the 25 development subjects:**

| Setting | GREEN | CHROM | POS |
|---|---|---|---|
| A2 | 18.25 | 2.10 | 1.98 |
| M06 | 7.60 | **1.48** | 1.85 |

**Paired comparisons:**

| Setting | Pair | MAE difference (95 % CI) | Wins / ties / wins | Wilcoxon p (Holm) |
|---|---|---|---|---|
| A2 | GREEN − CHROM | +16.15 (8.34 to 25.03) | 0 / 12 / 13 | 0.0002 |
| A2 | GREEN − POS | +16.27 (8.52 to 24.91) | 0 / 11 / 14 | 0.0002 |
| A2 | CHROM − POS | +0.12 (−0.36 to 0.72) | 1 / 23 / 1 | 1.00 |
| M06 | GREEN − CHROM | +6.12 (1.71 to 11.46) | 1 / 16 / 8 | 0.14 |
| M06 | GREEN − POS | +5.75 (1.61 to 10.94) | 0 / 17 / 8 | 0.14 |
| M06 | CHROM − POS | −0.36 (−1.29 to 0.44) | 2 / 22 / 1 | 0.23 |

* CHROM and POS were clearly better than GREEN with A2 processing. With M06 processing the CI still excluded zero, but the Holm-corrected test was not significant.
* CHROM and POS could not be told apart. Their order flips when subject 3 is removed (A2 setting), so they were **not ranked** against each other.
* On subject 36 all three methods gave 120.03 BPM, as in the A2 smoke test.
* **CHROM with M06 processing was frozen** for the held-out test: lowest development MAE and 24/25 within ±5 BPM.

### 2.9 Quality gate and held-out result (M10)

**Calibration (development).** No video-only indicator separated the one wrong development estimate (subject 3, −19.0 BPM) from the correct ones (Spearman ρ with |error| between −0.24 and 0.13, all p ≥ 0.24). Removing it would have required an agreement limit of 5 BPM, which also rejects two correct subjects and lowers coverage to 88 %. The thresholds were therefore set just outside the development range (SNR minimum −2.24 dB, CHROM–POS maximum 7.4 BPM, face coverage 1.00).

**Verification (held-out, one run after freezing).** CHROM + M06 with the frozen gate:

| Metric | Development (25) | Held-out (12) |
|---|---|---|
| Accepted / rejected | 25 / 0 | 12 / 0 |
| **Coverage** | 100 % | **100 %** |
| **MAE (BPM)** | 1.48 | **1.84** |
| RMSE (BPM) | 3.92 | 3.27 |
| Median absolute error (BPM) | 0.60 | 0.70 |
| Bias (BPM) | −1.28 | −1.08 |
| Within ±5 / ±10 BPM | 24 / 24 | 11 / 11 |
| Pearson r | 0.98 | 0.97 |

* **R1 (MAE ≤ 5 BPM) and R2 (coverage ≥ 90 %) were both met on the held-out subjects.**
* One held-out error was large: subject 43, −10.2 BPM, with indicators inside the accepted range.
* This result was produced by the offline implementation on the A2 face-region signals. It becomes final R1/R2 evidence when the engine (implementation: Ziad, V07/V08) reproduces it on the same subjects.

### 2.10 Ethics (M11)

* No facial images were published.
* The repository `.gitignore` did not block the UBFC data folders from the A2 bundle; the lines to add are given in M11 §3.
* No ethics approval exists for new recordings, and the Turkish data-protection requirements (Law No. 6698 [14]) still have to be confirmed with the institution.

## 3. Limitations

1. **Small sample:** 25 development and 12 held-out subjects. The held-out MAE of 1.84 BPM has wide uncertainty; one more error like subject 43 would raise it by about 0.8 BPM.
2. **Held-out set not fully blind:** the A2 GREEN results were known for all subjects before this work. The CHROM + M06 engine and the quality gate were chosen on development subjects only and tested once on the held-out subjects, which limits but does not remove this bias.
3. **Offline implementation:** the M06, M09 and M10 results come from Tala’s re-implementation on extracted colour signals. Failures that occur only in the live app (camera errors, short clips, no face during capture) are not represented.
4. **Reference uncertainty:** FFT resolution 1.5 BPM (0.1 BPM with padding). The choice of time base shifts the reference by up to 3 BPM. The reference timestamps come from a logging clock with jitter and gaps, and timestamp repairs cannot recover the true sample times.
5. **Rate, not waveform:** there is no common clock and no calibration of the pulse transit time between finger and face, and the facial signal partly has a different physical origin [13]. Waveform agreement (correlation, phase, shape) is therefore not assessed.
6. **One window per subject:** variation of the error within a recording is not measured. The heart rate changes during DATASET_2 recordings [1], and one value per 40 s summarises a changing rate.
7. **The quality gate cannot detect every error:** subjects 3 and 43 passed all checks with a wrong value. UBFC contains no recording bad enough to be rejected, so the thresholds were not tuned on real failures.
8. **Dataset scope:** UBFC-rPPG was recorded indoors under controlled conditions, with little motion, a small non-diverse group and one camera. The results do not transfer to phone cameras, other lighting, motion or skin tones without new testing [8].
9. **No ethics approval** for new recordings, so no user evaluation has been done (§4).

## 4. User understanding evaluation (R8)

**Status: NOT RUN.** The work plan [18] allows this evaluation only *“after institutional clearance”* (R8, p. 14), and no approval exists yet (M11 §4). This section gives the procedure, ready to run once approval is given. The work plan asks Tala and Hagar to review the comprehension test procedure *“before demo”* (p. 11).

| Item | Procedure |
|---|---|
| Target | R8: ≥ 8 of 10 participants correctly explain **each** result |
| Participants | 10 adults, recruited only under the approved consent form |
| Material | The app’s two result cards: (1) heart rate with quality or rejection message (M10 §4), (2) vocal expression. Prepared example results are used, so no new face or voice is recorded unless the approval covers it |
| Task (teach-back) | For each card the participant answers in their own words: (a) *What does this result tell you?* (b) *Is this a medical diagnosis?* (c) *What should you do if it says the measurement failed?* |
| Correct answer, heart-rate card | (a) an estimated pulse rate from the video, (b) no, not a medical result, (c) retry with better light and less movement, or ignore it |
| Correct answer, expression card | (a) the vocal expression class of this audio clip, (b) no, it is not a statement about mood or mental health, (c) re-record if requested |
| Scoring | A result is understood if all three answers are correct. Record per participant and per card. Count the participants (of 10) who understood each card |
| Pass | ≥ 8/10 for the heart-rate card **and** ≥ 8/10 for the expression card |
| Data kept | Answers and scores only, no names and no recordings. Delete as the approval specifies |
| Owners | Tala (procedure and scoring), Hagar (app and cards) |

## 5. Contribution to the risk register

Updates to the A2 risk register (Tables 8 and 13 of the A2 report) with the evidence from M02–M11. Likelihood (L) and impact (I) use the A2 scale 1–5; score = L × I.

| ID | Risk | Evidence (task) | L / I / score | Mitigation | Owner | Residual |
|---|---|---|---|---|---|---|
| K1 | Inaccurate BPM | GREEN MAE 19.02 BPM, 16/37 errors > 10 BPM (M08). CHROM + M06: development 1.48, held-out 1.84 BPM (M09, M10) | **2** / 4 / **8** (was 4 / 4 / 16), once the engine reproduces M10 | CHROM + M06 in the engine (V07); quality gate (V08, M10); reproduction check on the same subjects | BME / CE | Low–medium |
| K4 | Reassurance or anxiety from a wrong result | Undetected errors remain (subjects 3 and 43, M10) | 3 / 4 / 12 (unchanged) | Reviewed messages without medical claims, BPM shown as an estimate, not a medical measurement (M10 §4); R8 teach-back (§4) | BME / Hagar | Medium |
| K7 | Dataset terms breach | `.gitignore` did not block `Ground_Truth/`, `RGB_Features/`, `Agreement.xlsx` (M11) | **3** / 5 / **15** (was 2 / 5 / 10) | Add the M11 lines to `.gitignore`; no facial images of any subject | BME → repository owner | Low after fix |
| K8 | Unequal accuracy | One indoor dataset, small and non-diverse group (M07–M10) | 4 / 4 / 16 (unchanged) | State scope; test new conditions only after approval | BME / CE | Medium |
| K10 | Unapproved collection | No ethics approval documented (A2, M11) | **3** / 5 / **15** (was 2 / 5 / 10) | No new recordings until the 5 institutional questions are answered (M11 §4) | BME | Low after approval |
| K11 | Repeated reference timestamp | 9 subjects; 4 outside the window; repairs change BPM by 0.00 (M02, M03) | **2** / 2 / **4** (was 4 / 3 / 12) | Window-scoped rule; repairs as sensitivity only; repair log | BME | Low |
| K12 | Reference-definition disagreement | Oximeter mean > 10 BPM off in 5 subjects, dropouts in 3 (M04) | **2** / 4 / **8** (was 4 / 4 / 16) | Contact-PPG FFT reference fixed; oximeter descriptive only | BME | Low |
| **K13 (new)** | Reference timing uncertainty | Logged vs. frame time differs up to 661 ms; reference shifts up to 3 BPM (M04) | 4 / 2 / 8 | Report reference uncertainty next to MAE; same grid, time base and FFT padding for video and reference | BME / CE | Medium |
| **K14 (new)** | Held-out set not blind | A2 GREEN results already known for all subjects (M05, M07) | **2** / 3 / **6** (was 5 / 3 / 15) | Engine and gate chosen on development only (M06, M09, M10); configuration frozen with SHA-256; held-out run once | BME / CE | Low |
| **K15 (new)** | Quality gate misses wrong values or does not fit phone video | Subjects 3 and 43 pass with errors of −19.0 and −10.2 BPM; thresholds set on UBFC only (M10) | 3 / 4 / 12 | Estimate wording on success screen; recalibrate the gate on approved phone recordings with the same development/held-out procedure | BME / CE | Medium |

## 6. References

1. Bobbia, S., Macwan, R., Benezeth, Y., Mansouri, A., Dubois, J. (2019). Unsupervised skin tissue segmentation for remote photoplethysmography. *Pattern Recognition Letters*, 124, 82–90. https://doi.org/10.1016/j.patrec.2017.10.017
2. Verkruysse, W., Svaasand, L. O., Nelson, J. S. (2008). Remote plethysmographic imaging using ambient light. *Optics Express*, 16(26), 21434–21445.
3. Team 19 (2026). *VitalSense AI — Assignment 2: Project Analysis and Concept Selection* (A2 Final report).
4. Allen, J. (2007). Photoplethysmography and its application in clinical physiological measurement. *Physiological Measurement*, 28(3), R1–R39.
5. Sun, Y., Thakor, N. (2016). Photoplethysmography revisited: from contact to noncontact, from point to imaging. *IEEE Transactions on Biomedical Engineering*, 63(3), 463–477.
6. de Haan, G., Jeanne, V. (2013). Robust pulse rate from chrominance-based rPPG. *IEEE Transactions on Biomedical Engineering*, 60(10), 2878–2886. https://doi.org/10.1109/TBME.2013.2266196
7. Wang, W., den Brinker, A. C., Stuijk, S., de Haan, G. (2017). Algorithmic principles of remote PPG. *IEEE Transactions on Biomedical Engineering*, 64(7), 1479–1491.
8. Dasari, A., Prakash, S. K. A., Jeni, L. A., Tucker, C. S. (2021). Evaluation of biases in remote photoplethysmography methods. *npj Digital Medicine*, 4, 91.
9. Bland, J. M., Altman, D. G. (1986). Statistical methods for assessing agreement between two methods of clinical measurement. *The Lancet*, 327(8476), 307–310.
10. Bland, J. M., Altman, D. G. (1999). Measuring agreement in method comparison studies. *Statistical Methods in Medical Research*, 8(2), 135–160.
11. Shapiro, S. S., Wilk, M. B. (1965). An analysis of variance test for normality (complete samples). *Biometrika*, 52(3–4), 591–611.
12. Virtanen, P., et al. (2020). SciPy 1.0: fundamental algorithms for scientific computing in Python. *Nature Methods*, 17, 261–272.
13. Kamshilin, A. A., et al. (2015). A new look at the essence of the imaging photoplethysmography. *Scientific Reports*, 5, 10494.
14. Turkish Personal Data Protection Authority. Personal Data Protection Law No. 6698 (KVKK).
15. Efron, B., Tibshirani, R. J. (1993). *An Introduction to the Bootstrap*. Chapman & Hall/CRC.
16. Wilcoxon, F. (1945). Individual comparisons by ranking methods. *Biometrics Bulletin*, 1(6), 80–83.
17. Holm, S. (1979). A simple sequentially rejective multiple test procedure. *Scandinavian Journal of Statistics*, 6(2), 65–70.
18. Team 19 (2026). *Team responsibilities & execution plan* (work plan), 6 December 2026.

## 7. Files and where they go on GitHub

| File | What it is | Path in the repository |
|---|---|---|
| `M12_Scientific_Writing.md` | This document (GitHub version) | `docs/validation/M12/M12_Scientific_Writing.md` |
| `M12_Scientific_Writing.docx` | This document (Word version, for submission) | `docs/validation/M12/M12_Scientific_Writing.docx` |
