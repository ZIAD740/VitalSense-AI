# M05 — Evaluation Protocol

**Project:** VitalSense AI — Team 19\
**Author:** Tala Arnaout, Biomedical Signal Processing & Validation Engineer\
**Task:** M05 — Evaluation protocol\
**Branch:** `feature/biomedical-validation`

## Task and requirements

> **M05 — Evaluation protocol (work plan, p. 9):** Predefine eligibility, window and exclusions. Allocate development and held-out subjects by ID. Prevent reference leakage into video BPM selection.

| Requirement | Section |
|---|---|
| Predefine the window | §1 Window |
| Predefine eligibility | §2 Eligibility |
| Predefine exclusions | §3 Exclusions |
| Allocate development and held-out subjects by ID | §4 Subject split and `subject_split.csv` |
| Prevent reference leakage into video BPM selection | §5 Leakage prevention and `check_predictions()` in `protocol.py` |

This protocol is fixed **before** any new video method is evaluated, and it is the basis of the subject split agreed with Ziad (work plan V09). It uses the reference files only. No video estimate or video error was used to define it.

## 1. Window

* **0–40 s** of each recording.
* Time zero = first video frame (video) = first reference sample (reference).
* One video estimate and one reference value per subject, from this same window (reference definition: M04).

## 2. Eligibility

A subject is **eligible** if its reference is valid in the 0–40 s window (M04). That means the recording is at least 40 s long and, inside 0–40 s, the reference has no repeated time, no backward time and no missing values.

* **Eligible: 37 of 42 subjects.**
* The accuracy (MAE) and coverage targets (R1, R2) are computed on eligible subjects only.

## 3. Exclusions

| Excluded | Subjects | Reason | Counted as |
|---|---|---|---|
| Not in the dataset archives | 2, 6, 7, 19, 21, 28, 29 | No files | — |
| Reference failure | 1, 4, 5, 9, 46 | Repeated timestamp inside 0–40 s (M03) | **Reference failure**, never a video failure |

**Not an exclusion:** a video failure on an eligible subject (unreadable file, no face, rejected by the quality check, any error status). It stays in the denominator and **counts against coverage**. Excluding it would hide failures.

## 4. Subject split

Subjects are allocated **by subject ID**. There is one video per subject, so no subject can appear in both sets.

* **All 42 subjects are split**, eligible or not, so a later change in eligibility cannot reshuffle the split.
* **Stratified** so that both sets contain similar recordings. The strata use reference metadata only:
  * frame rate: ≈ 23 Hz (subjects 25, 26, 27) or ≈ 30 Hz
  * reference: usable or unusable in 0–40 s
* Inside each stratum, a random permutation with fixed seed **19** sends round(⅓ × n) subjects to held-out.

| Set | Subjects | Total | Eligible |
|---|---|---|---|
| **Development** | 1, 3, 4, 8, 9, 10, 14, 15, 16, 17, 18, 20, 23, 24, 26, 27, 30, 31, 33, 34, 36, 37, 38, 41, 42, 44, 47, 48 | 28 | 25 |
| **Held-out** | 5, 11, 12, 13, 22, 25, 32, 35, 39, 40, 43, 45, 46, 49 | 14 | 12 |

| Stratum | Development | Held-out |
|---|---|---|
| fps30, reference usable | 23 | 11 |
| fps30, reference unusable | 3 | 2 |
| fps23, reference usable | 2 | 1 |

**Frozen split:** `subject_split.csv`, SHA-256 `531d8dd59442b2536b9376a826a500b5af82540525cbb3be5bd472321ff779f6`. If the file changes, the hash changes, which shows the split was modified.

## 5. Leakage prevention

The reference must never influence how the video BPM is chosen.

1. **The video engine never sees the reference.** `analyze_video(path)` receives only the video file (interface contract, work plan p. 12). The video code does not read `ground_truth.txt`.
2. **No choice based on the reference.** The engine must not choose between spectral peaks, harmonics, ROIs or methods by their distance to the reference BPM (work plan V07: *“Never use reference BPM to choose the inference result.”*).
3. **Predictions first, scoring second.** The engine writes one estimate per subject (`subject, status, heart_rate_bpm, …`) before the file is joined with the reference. `check_predictions()` refuses a prediction file that contains reference columns (`reference…`, `ppg…`, `sensor…`, `gt_…`, `ground_truth…`) or more than one estimate per subject.
4. **Choices on development only.** Method, ROI weighting, filter settings and quality thresholds are chosen on **development** subjects only.
5. **Freeze, then test once.** The settings are frozen (commit ID recorded) before the **held-out** subjects are scored. Held-out results are never used to change settings. Any re-test is reported with its reason.
6. **Known limit:** the A2 GREEN results for all 42 subjects are already known to the team. The held-out set therefore protects against tuning *new* settings, but it is not fully blind to A2. Per-subject held-out A2 errors are not used when designing changes.

## Files and where they go on GitHub

| File | What it is | Path in the repository |
|---|---|---|
| `protocol.py` | The code: eligibility, split, leakage check | `src/validation/protocol.py` |
| `test_protocol.py` | 10 automated tests (synthetic data) | `tests/validation/test_protocol.py` |
| `subject_split.csv` | Frozen split: one row per subject (42 rows) | `docs/validation/M05/subject_split.csv` |
| `M05_Evaluation_Protocol.md` | This protocol (GitHub version) | `docs/validation/M05/M05_Evaluation_Protocol.md` |
| `M05_Evaluation_Protocol.docx` | This protocol (Word version, for submission) | `docs/validation/M05/M05_Evaluation_Protocol.docx` |

**`subject_split.csv` columns:** `subject`, `eligible` (True/False), `exclusion_reason`, `stratum`, `split` (development / heldout).

## Reproduce

From the repository root. This needs `src/validation/reference_audit.py` (M02) and `src/validation/reference_hr.py` (M04) in the same folder.

```
python src/validation/protocol.py --ground-truth Working_Data/DATASET_2
python -m pytest tests/validation
```
