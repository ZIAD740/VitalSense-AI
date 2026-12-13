# M04 — Reference definition

**VitalSense AI — Team 19** · Tala Arnaout · Branch `feature/biomedical-validation`

> **Task (work plan, p. 9):** Agree with Ziad on contact PPG FFT in the same 40-second window. Keep mean sensor HR as a separate descriptive measure. Review synchronization; no waveform agreement claims without calibration.

| Requirement | Section |
|---|---|
| Contact PPG FFT in the same 40-second window (agreed with Ziad) | [1. Reference definition](#1-reference-definition) |
| Mean sensor HR kept separate and descriptive | [2. Sensor HR](#2-sensor-hr-descriptive-only) |
| Review synchronization | [3. Synchronization review](#3-synchronization-review) |
| No waveform agreement claims without calibration | [4. Waveform agreement](#4-waveform-agreement-not-claimed) |

## 1. Reference definition

The reference heart rate of a subject is the **dominant frequency of the contact PPG** (row 1 of `ground_truth.txt`) in **the same 40-second window and on the same time grid as the video analysis**:

| Step | Definition |
|---|---|
| Window | 0–40 s. Time zero = first reference sample, matching the first video frame |
| Time grid | Linear resampling at the video frame rate `fs`: N = int(40 · fs) samples. Video and reference therefore have the same FFT frequencies |
| Pre-processing | Linear detrend; divide by the standard deviation |
| Filter | Butterworth band-pass 0.7–3.5 Hz (42–210 BPM), order 3, zero-phase |
| Spectrum | Hann window, one-sided FFT |
| Reference BPM | Frequency of the largest in-band power peak × 60 |
| Resolution | 60 · fs / N ≈ **1.5 BPM** |
| Invalid window | Repeated time, backward time or NaN inside 0–40 s, or a recording shorter than 40 s → no reference (M03 decision) |

* The reference **never** uses the video estimate.
* This is the A2 reference. For the 33 subjects valid in A2 it gives the same value as A2 (largest difference 6 × 10⁻¹² BPM).
* For the 9 subjects whose video was never decoded in A2 (1, 4, 5, 9, 10, 18, 37, 46, 49), the video rate is unknown. The reference's own rate (29.2–29.9 Hz) is used instead, and this is marked in `grid_rate_source`.

**Result:** **37 / 42 valid references** (60.0–132.0 BPM). Invalid: 1, 4, 5, 9, 46 (`TIE_IN_0_40S`, see M03).

## 2. Sensor HR (descriptive only)

Row 2 of `ground_truth.txt` is the heart rate displayed by the pulse oximeter. It is reported in separate columns and **never** used as the reference:

* `sensor_mean_hr_bpm`: mean over 0–40 s of all values, as in A2 (identical to A2 for all 33 subjects).
* `sensor_mean_hr_without_dropouts_bpm`: the same mean without dropout values (< 30 or > 220 BPM).

Why the sensor HR is not used as the reference: it differs from the PPG reference by more than 10 BPM in 5 subjects.

| Subject | PPG reference | Sensor mean | Sensor mean without dropouts | Dropout samples (0–40 s) |
|---|---|---|---|---|
| 10 | 117.1 | 106.8 | 106.8 | 0 |
| 11 | 121.5 | 108.6 | 119.0 | 106 |
| 14 | 70.6 | 81.9 | 81.9 | 0 |
| 20 | 132.0 | 51.1 | 115.2 | 689 |
| 24 | 129.1 | 73.0 | 101.2 | 331 |

In subjects 11, 20 and 24 the oximeter output dropout values of 1–3 BPM. The oximeter also averages HR over time internally. The PPG waveform is the direct measurement.

## 3. Synchronization review

Based on the 33 videos decoded in A2 (`video_metadata.csv`):

| Check | Result |
|---|---|
| Reference samples = video frames | **33 / 33**. Each reference sample corresponds to one video frame |
| Recording length, reference vs. video | Differ by −121 to +41 ms over ≈ 68 s |
| Offset between the reference timestamp and the video frame time (frame index ÷ fps) inside 0–40 s | Largest offset per subject: median **207 ms**, range 15–661 ms (largest: subject 23). It exceeds 100 ms in 27 / 33 subjects |
| Effect of the time base on the reference BPM | Same value in 17 / 33. Differs by 1.5 BPM (one FFT bin) in 13 and by 3.0 BPM in 3 (11, 36, 47) |

**Findings**

1. Reference and video start together and have the same number of samples, so the overall alignment is good.
2. **Inside the recording the two clocks do not agree exactly.** The reference timestamps are irregular (10–40 ms jitter and gaps up to 0.95 s, M02), while the video time is frame index ÷ fps. If sample *k* belongs to frame *k*, the two time axes differ locally by up to 0.66 s.
3. For a 40 s **heart-rate** comparison this matters little: at most 2 FFT bins (3 BPM), and none in about half of the subjects.
4. **Decision:** the reference uses the logged reference timestamps, as in A2. The time-base effect (±1.5–3 BPM) is a known reference uncertainty and is reported next to the error metrics.

## 4. Waveform agreement: not claimed

The project compares **heart rate (BPM) only**. No agreement between the rPPG and contact-PPG **waveforms** (correlation, phase, shape) is claimed, because:

1. There is no calibrated common clock. The two time axes differ locally by up to 0.66 s (§3).
2. The pulse reaches the finger later than the face (pulse transit time). This delay is not measured.
3. The two signals come from different sensors (contact infrared/red vs. camera RGB), so their shapes differ even when perfectly aligned.

Any plot that shows both signals on one time axis must be labelled *“nominal alignment, not calibrated”*.

## Files and where they go on GitHub

| File | What it is | Path in the repository |
|---|---|---|
| `reference_hr.py` | The code: reference definition, sensor HR, synchronization review | `src/validation/reference_hr.py` |
| `test_reference_hr.py` | 12 automated tests (synthetic data) | `tests/validation/test_reference_hr.py` |
| `reference_hr.csv` | Reference per subject (42 rows) | `docs/validation/M04/reference_hr.csv` |
| `sync_review.csv` | Synchronization review (33 rows) | `docs/validation/M04/sync_review.csv` |
| `README.md` | This page | `docs/validation/M04/README.md` |

**`reference_hr.csv`**: `subject`, `status` (valid / invalid), `invalid_reason`, `grid_rate_hz`, `grid_rate_source` (video_fps / reference_rate), `reference_bpm`, `fft_resolution_bpm`, `sensor_mean_hr_bpm`, `sensor_mean_hr_without_dropouts_bpm`, `sensor_dropouts_0_40s`, `sensor_minus_reference_bpm`.

**`sync_review.csv`**: `subject`, `reference_samples`, `video_frames`, `one_sample_per_frame`, `reference_duration_s`, `video_duration_s`, `duration_difference_ms`, `reference_rate_hz`, `video_fps`, `offset_at_40s_ms`, `max_abs_offset_0_40s_ms`, `reference_bpm_reference_timestamps`, `reference_bpm_video_frame_times`, `timebase_difference_bpm`.

## Reproduce

From the repository root. This needs `src/validation/reference_audit.py` (M02) in the same folder, and the A2 file `video_metadata.csv`.

```
python src/validation/reference_hr.py --ground-truth Working_Data/DATASET_2 --video-metadata <path to video_metadata.csv>
python -m pytest tests/validation
```
