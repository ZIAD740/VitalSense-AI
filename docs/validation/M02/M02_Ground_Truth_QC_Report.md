# M02 — Ground Truth QC Report (UBFC-rPPG DATASET_2)

**Project:** VitalSense AI — Team 19\
**Author:** Tala Arnaout, Biomedical Signal Processing & Validation Engineer\
**Task:** M02 — Reference audit\
**Branch:** `feature/biomedical-validation`

## Task and requirements

> **M02 — Reference audit (work plan, p. 9):** Read ground_truth.txt (PPG, HR, timestamps). Check NaN, ties, gaps and sampling rates for every subject. Produce reproducible QC table.

| Requirement | Where it is done |
|---|---|
| Read ground_truth.txt (PPG, HR, timestamps) | `src/validation/reference_audit.py` → `read_reference()`; 42/42 files read (§3.1) |
| Check NaN | Columns `ppg_nan`, `hr_nan`, `time_nan` (§3.1) |
| Check ties | Columns `n_ties`, `tie_times_s`, `ties_in_window`, `longest_tie_run` (§3.2) |
| Check gaps | Columns `n_gaps_over_250ms`, `gaps_in_window`, `max_interval_ms` (§3.3) |
| Check sampling rates | Columns `sampling_rate_hz`, `median_interval_ms`, `min/max_interval_ms` (§3.1) |
| For every subject | `reference_qc.csv`: one row per subject, 42 rows |
| Reproducible QC table | One command regenerates the table (§7); 11 automated tests (`tests/validation/test_reference_audit.py`) |

---

## 1. Data

* 42 reference files (`ground_truth.txt`) from the four UBFC-rPPG DATASET_2 archives, as collected in the A2 evidence bundle (`Ground_Truth/subjectN.txt`).
* Subjects present: 1, 3–5, 8–18, 20, 22–27, 30–49. Subjects 2, 6, 7, 19, 21, 28 and 29 are not in the archives.
* Each file has three rows: **PPG** (contact pulse oximeter waveform), **HR** (heart rate displayed by the oximeter, BPM) and **time** (seconds).
* The files are only read. Nothing is modified.

## 2. Checks performed

| Check | How | Why it matters |
|---|---|---|
| Structure | 3 rows of equal length | A malformed file must fail loudly |
| **NaN** | Count of NaN/inf in each row | NaN breaks interpolation and the FFT |
| **Sampling rate** | (N − 1) / duration; median, min and max interval between samples | Must be known to resample the reference onto the video time grid |
| **Ties** | Adjacent samples with the **same** timestamp; time and location (inside or outside the 0–40 s analysis window) | Interpolation needs strictly increasing time. These caused the 9 A2 failures |
| Backward time | Adjacent samples where time decreases | Same reason |
| **Gaps** | Intervals longer than 250 ms (≈ one beat at the 3.5 Hz upper band limit), whole file and inside 0–40 s | A gap can hide part of a heartbeat |
| HR dropouts (extra) | Oximeter HR < 30 or > 220 BPM | Shows whether the oximeter HR can be trusted |
| PPG flat line (extra) | ≥ 10 identical consecutive PPG samples | Saturation or probe loss |

**Analysis window.** The project analyses the first 40 s of each recording (0–40 s after the first sample). The audit reports each problem for the whole file **and** for that window, because a defect at 60 s does not affect a 0–40 s analysis. *What to do* with a flagged subject is decided in M03 (timestamps) and M05 (eligibility). M02 only reports the facts.

## 3. Results

### 3.1 Overview

| Item | Result |
|---|---|
| Files read | **42 / 42**, all with 3 rows of equal length |
| Samples per file | 1368 – 2052 |
| Duration | 46.2 – 68.6 s. **All 42 are longer than 40 s** |
| **NaN** | **0** in PPG, HR and time for every subject |
| **Sampling rate** | 23.18 – 29.97 Hz. Three subjects (25, 26, 27) are ≈ 23 Hz; the other 39 are 28.7 – 30.0 Hz |
| Interval between samples | Median 33 – 43 ms; smallest non-zero 10 ms. The timestamps are irregular (logging time with jitter), not a fixed clock |
| Backward time | **0** |
| Subjects with no flag (`OK`) | **23** |

### 3.2 Ties (repeated timestamps)

**9 subjects, 11 tied pairs.** No other timestamp defects.

| Subject | Tie time (s) | Inside 0–40 s? |
|---|---|---|
| 1 | 16.75 | yes |
| 4 | 29.02 | yes |
| 5 | 0.67 | yes |
| 9 | 23.22 | yes |
| 46 | 18.85 and 62.28 (3 equal timestamps) | yes (18.85) |
| 10 | 67.72 | no |
| 18 | 55.82 | no |
| 37 | 50.62 | no |
| 49 | 68.30 | no |

5 subjects have a tie inside the analysis window. **4 subjects (10, 18, 37, 49) have ties only after 50 s, outside the window.**

### 3.3 Gaps

* 12 subjects have at least one interval > 250 ms somewhere in the file. **9 have one inside 0–40 s:** 9, 15, 18, 24, 25, 33, 36, 46, 47.
* Largest inside the window: subject 24 (952 ms), subject 15 (878 ms), subject 9 (746 ms). The largest in any file is subject 23 (1005 ms, after 40 s).

### 3.4 Extra checks

* **Oximeter HR dropouts** in 4 subjects, with values of 1–2.7 BPM: 11 (418 samples, 106 inside 0–40 s), 18 (250, none inside), 20 (1030, 689 inside), 24 (331, all inside). The oximeter HR row is therefore **not** reliable as a reference. This supports deriving the reference from the PPG waveform (M04).
* **PPG flat line** in subjects 12 (24 samples) and 40 (21 samples), both after 50 s, outside the window.

### 3.5 Agreement with A2

| Compared with | Result |
|---|---|
| A2 `ground_truth_quality.csv` (samples, NaN, repeated and backward timestamps, duration, sampling rate) | **Identical for all 42 subjects** |
| A2 “Invalid reference data” failures (`hr_results.csv`) | The 9 subjects that fail the A2 rule (`a2_rule_pass = False`: NaN or non-increasing time) are **exactly** the 9 A2 failures: 1, 4, 5, 9, 10, 18, 37, 46, 49 |

![Figure 1. Largest interval between reference samples per subject: whole file (light blue) and inside 0–40 s (dark blue). Triangles mark repeated timestamps: orange = inside 0–40 s, grey = outside only. Dashed line = 250 ms gap flag.](fig_timestamp_intervals.png)


## 4. Findings

1. **The reference files are complete.** No NaN, no backward time, all longer than 40 s.
2. **The only timestamp defect is repeated timestamps (9 subjects).** This fully explains the 9 A2 failures.
3. **4 of these 9 have the problem outside the 0–40 s window**, so the A2 whole-file rule rejected them for a defect the analysis never uses. → handled in **M03**.
4. **Gaps up to ~0.95 s exist inside the window** in 3 subjects (9, 15, 24). They are flagged, and their effect is reviewed with the error analysis (M07).
5. **The oximeter HR row contains dropouts** and must stay a descriptive measure only. → **M04**.
6. Timestamps have 10–40 ms jitter, so they come from a logging clock. No timestamp repair can recover the true sample times. → **M03**.

## 5. QC table columns (`reference_qc.csv`)

| Column | Meaning |
|---|---|
| `subject` | Subject ID |
| `samples`, `rows_equal_length` | Number of samples; whether the 3 rows have equal length |
| `ppg_nan`, `hr_nan`, `time_nan` | Number of NaN/inf values in each row |
| `duration_s`, `covers_40s` | Last − first timestamp; whether ≥ 40 s |
| `sampling_rate_hz` | (samples − 1) / duration |
| `median_interval_ms`, `min_interval_ms`, `max_interval_ms` | Interval between consecutive samples |
| `n_ties`, `longest_tie_run`, `tie_times_s`, `ties_in_window` | Repeated timestamps: count, longest run, where (s), how many inside 0–40 s |
| `n_backward`, `strictly_increasing` | Time decreases; whether time always increases |
| `n_gaps_over_250ms`, `gaps_in_window`, `max_interval_in_window_ms` | Gaps in the file and inside 0–40 s |
| `hr_min`, `hr_max`, `hr_dropouts`, `hr_dropouts_in_window` | Oximeter HR range and implausible values (< 30 or > 220 BPM) |
| `ppg_longest_flat_run` | Longest run of identical PPG values |
| `qc_flags` | `OK`, or a list of: `NAN`, `UNEQUAL_ROWS`, `TIES_IN_WINDOW`, `TIES_OUTSIDE_WINDOW`, `BACKWARD_TIME`, `GAP_IN_WINDOW`, `SHORTER_THAN_40S`, `HR_DROPOUTS`, `PPG_FLAT_RUN` |
| `a2_rule_pass` | A2 rule: no NaN and strictly increasing time |

## 6. Files and where they go on GitHub

| File | What it is | Path in the repository |
|---|---|---|
| `reference_audit.py` | The audit script | `src/validation/reference_audit.py` |
| `test_reference_audit.py` | 11 automated tests (synthetic data) | `tests/validation/test_reference_audit.py` |
| `reference_qc.csv` | The QC table (42 rows) | `docs/validation/M02/reference_qc.csv` |
| `fig_timestamp_intervals.png` | Figure 1 | `docs/validation/M02/fig_timestamp_intervals.png` |
| `M02_Ground_Truth_QC_Report.md` | This report (GitHub version) | `docs/validation/M02/M02_Ground_Truth_QC_Report.md` |
| `M02_Ground_Truth_QC_Report.docx` | This report (Word version, for submission) | `docs/validation/M02/M02_Ground_Truth_QC_Report.docx` |

## 7. How to reproduce

From the repository root (Python ≥ 3.10 with numpy, pandas, matplotlib and pytest):

Run the audit: `python src/validation/reference_audit.py --ground-truth Working_Data/DATASET_2`

Run the tests: `python -m pytest tests/validation`

The dataset itself (`Working_Data/`, `Data/`) is not committed. The outputs contain derived numbers only.
