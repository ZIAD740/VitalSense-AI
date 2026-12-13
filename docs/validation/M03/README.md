# M03 — Timestamp issues

**VitalSense AI — Team 19** · Tala Arnaout · Branch `feature/biomedical-validation`

> **Task (work plan, p. 9):** Review the nine repeated-timestamp cases in A2. Compare strict rejection with documented collapse or spacing sensitivity rules. Repair does not establish original clock accuracy; log rejected cases.

**Deliverable (work plan, p. 10):** timestamp repair log → [`timestamp_repair_log.csv`](timestamp_repair_log.csv)

## The nine cases

In A2, subjects **1, 4, 5, 9, 10, 18, 37, 46, 49** failed with “Invalid reference data”. In each file two adjacent samples have exactly the same timestamp (a *tie*). The files have no other defect (M02).

* Tie **inside** the 0–40 s analysis window: **1, 4, 5, 9, 46**
* Tie **only after 50 s**, outside the analysis: **10, 18, 37, 49**

## Rules compared

| Rule | What it does | Accepted |
|---|---|---|
| `strict_file` | A2: any tie in the file → reject | 0 / 9 |
| `strict_window` | Reject only if the tie is inside 0–40 s (no data change) | 4 / 9 |
| `collapse` | Merge the tied samples and average their PPG values | 9 / 9 |
| `spacing` | Spread the tied samples evenly between their neighbours. Reject if > 2 samples share a time, the tie is at the first/last sample, or a timestamp moves > 150 ms (A2 rule) | 6 / 9 |
| `spacing_window` | Spacing applied only inside 0–40 s | 9 / 9 |

## Result

* **Every rule that accepts a subject gives the same reference heart rate (difference 0.00 BPM).** The repair method does not change the reference.
* The `spacing` rule reproduces A2 report Table 17 exactly (same accept/reject decisions and same timestamp shifts, 20–88 ms).
* **Rejected cases** (full list in the log):
  * `strict_file`: all 9
  * `strict_window`: 1, 4, 5, 9, 46
  * `spacing`: 10 and 49 (tie at the last sample), 46 (3 samples share one time)
* **A repair does not establish the original clock accuracy.** The timestamps already jitter by 10–40 ms (M02), so when two samples share a time their true times are unknown. Repaired timestamps are an assumption and are used for sensitivity analysis only.

## Decision

| Analysis | Rule | Usable subjects (of 42) |
|---|---|---|
| **Primary** | `strict_window`, no data change | **37** |
| Comparison with A2 | `strict_file` | 33 |
| Sensitivity | `spacing_window`, repaired and labelled | 42 |

Subjects 1, 4, 5, 9 and 46 are counted as **reference failures** in the primary analysis, never as video failures.

## Log columns

`subject`, `tie_times_s`, `samples_sharing_time`, `tie_inside_0_40s`, `grid_rate_hz`, `rule`, `result` (accepted / rejected), `rejection_reason`, `data_changed`, `max_time_shift_ms`, `reference_bpm`, `a2_table17_result`, `a2_table17_shift_ms`, `a2_table17_bpm` (A2 values, on the `spacing` rows).

## Files and where they go on GitHub

| File | What it is | Path in the repository |
|---|---|---|
| `timestamp_repair.py` | The code: rules, comparison, log | `src/validation/timestamp_repair.py` |
| `test_timestamp_repair.py` | 13 automated tests (synthetic data) | `tests/validation/test_timestamp_repair.py` |
| `timestamp_repair_log.csv` | The timestamp repair log (45 rows) | `docs/validation/M03/timestamp_repair_log.csv` |
| `README.md` | This page | `docs/validation/M03/README.md` |

## Reproduce

From the repository root. This needs `src/validation/reference_audit.py` (M02) and `src/validation/reference_hr.py` (M04) in the same folder.

```
python src/validation/timestamp_repair.py --ground-truth Working_Data/DATASET_2
python -m pytest tests/validation
```
