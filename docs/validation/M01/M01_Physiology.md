# M01 — Physiology of PPG and rPPG

**Project:** VitalSense AI — Team 19\
**Author:** Tala Arnaout, Biomedical Signal Processing & Validation Engineer\
**Task:** M01 — Physiology\
**Branch:** `feature/biomedical-validation`

## Task and requirements

> **M01 — Physiology (work plan, p. 9):** Explain PPG and rPPG, blood-volume-related light changes, limits of facial pulse measurement, motion, illumination and signal quality.

| Requirement | Where it is done |
|---|---|
| Explain PPG | §1 |
| Explain rPPG | §2 |
| Blood-volume-related light changes | §1 (AC/DC components), §2 (green channel) |
| Limits of facial pulse measurement | §3 table (9 limitations) |
| Motion | §3 row “Motion” |
| Illumination | §3 row “Illumination changes” |
| Signal quality | §4 |

---

## 1. What a PPG measures

Photoplethysmography (PPG) measures how much light is absorbed or scattered by tissue over time. With each heartbeat the left ventricle ejects blood into the arteries; the pressure wave distends the small arteries and arterioles, so the **volume of blood in the illuminated tissue rises and falls with every cardiac cycle** [1]. Blood (mainly haemoglobin) absorbs light much more strongly than the surrounding tissue, so a larger blood volume means less light returns to the detector.

The received light therefore has two parts:

| Component | Origin | Typical size | Use |
|---|---|---|---|
| **DC** (quasi-static) | Skin, bone, venous blood, non-pulsatile arterial blood | Large | Normalisation only |
| **AC** (pulsatile) | Beat-to-beat arterial blood-volume change | A small fraction of the DC level in a finger contact sensor; much smaller again in facial video | Heart rate |
| Slow modulations (< 0.5 Hz) | Respiration, vasomotion, thermoregulation | Variable | Removed by the band-pass |

One cycle of the AC component is one heartbeat, so the **fundamental frequency of the AC component is the heart rate** (1 Hz = 60 BPM). The PPG waveform is not a sine wave: a sharp systolic upstroke, a peak, and often a dicrotic notch/diastolic shoulder. That shape puts energy at **harmonics** (2×, 3× the heart rate), which matters for FFT peak picking (M06).

**Contact PPG (the UBFC reference).** A pulse oximeter clip on the finger uses its own LEDs at fixed red/infrared wavelengths, with the probe pressed against the skin. Ambient light is mostly blocked and the optical path is stable, so the signal-to-noise ratio is high. The UBFC-rPPG DATASET_2 reference was recorded with a CMS50E transmissive pulse oximeter [2].

## 2. Remote PPG (rPPG) from facial video

rPPG uses an ordinary RGB camera and ambient light instead of a dedicated light source and detector [3]. The same blood-volume pulse in the facial skin microvasculature changes the skin colour very slightly. The effect is strongest in the **green channel**, because oxy- and deoxy-haemoglobin absorb strongly around 540–580 nm and green light still penetrates into the vascular dermis. Red penetrates deeper but is absorbed less; blue barely reaches the vessels [3, 4].

The camera-side pipeline (Ziad's engine) is: face detection → skin region of interest (ROI) → spatial mean of each colour channel per frame → a colour time series → combination (GREEN, CHROM [5], POS [6]) → band-pass → spectral peak.

There is also evidence that part of the facial signal comes from ballistic/mechanical effects of the pulse wave on the capillary bed and not only from blood absorption [7]. In practice this means the rPPG signal is **not** simply a scaled copy of the finger PPG.

## 3. Why facial rPPG is much harder than contact PPG

| Limitation | Physiological / physical reason | Effect on the signal | Consequence for this project |
|---|---|---|---|
| **Tiny pulsatile amplitude** | The facial signal under ambient light is much weaker than a finger contact PPG | Camera noise and 8-bit quantisation can be comparable to the pulse | Spatial averaging over a large skin ROI is essential |
| **Motion** | Head movement, talking, blinking change the ROI position, angle and the light reflected from the surface (specular reflection) | Large, often periodic artefacts that can fall inside 0.7–3.5 Hz | The FFT peak may be motion, not pulse → quality gate (V08/M10) |
| **Illumination changes** | Ambient light is not controlled; flicker (50 Hz mains aliased by the frame rate), auto-exposure and auto-white-balance | Brightness steps and slow drifts; aliased flicker can create spurious in-band peaks | Normalise each ROI by its mean; detrend; check the spectrum for narrow non-physiological peaks |
| **Skin tone** | Melanin absorbs strongly in the same visible band | Lower pulsatile amplitude for darker skin, especially in green | Accuracy can differ between people [8]; UBFC subjects are not representative → limitation to report |
| **ROI composition** | Hair, eyebrows, glasses and background contain no pulse | Dilutes the signal and adds motion artefacts | Box-relative ROIs from A2 are a known weakness (V05) |
| **Pulse transit time** | The pulse wave reaches the finger later than the face | A time offset between the reference and rPPG waveforms that is not measured in this dataset | **Waveform-to-waveform agreement cannot be claimed without calibration**; we compare heart *rate*, not waveform shape (M04) |
| **Physiological variability** | HR changes within the 40 s window (UBFC DATASET_2 includes a mental-arithmetic task designed to raise HR [2]) | The spectral peak broadens or splits | One BPM per 40 s window is a summary of a rate that changes; the reference resolution is about 1.5 BPM (M04) |
| **Harmonics and sub-harmonics** | Non-sinusoidal pulse shape; dicrotic notch | Energy at 2× HR; motion can add energy near HR/2 | Half/double-frequency errors (A2: large negative errors, e.g. subject 48: 43.5 vs 87.1 BPM) → M06 |
| **Camera timing** | Variable frame interval, dropped frames, compression | Wrong time axis → frequency scale error | Need real timestamps, not just frame index / nominal FPS (see M04 sync review) |

## 4. Signal quality — what “good” means here

A heart-rate value should only be reported when the signal supports it. Useful, physiologically motivated indicators (to be calibrated on development subjects in M10, not assumed):

* **Spectral concentration:** fraction of in-band power in the dominant peak (A2 already logs `peak_power_fraction`). A clean pulse gives one sharp peak plus harmonics.
* **Harmonic consistency:** is there power at 2× the chosen peak (expected for a real pulse) or is the chosen peak itself the harmonic of a stronger component at half the frequency?
* **Time-domain regularity:** beat-to-beat interval variability. The heart rhythm of a healthy adult at rest is fairly regular; very irregular intervals usually indicate noise or motion.
* **Face/ROI coverage and motion:** fraction of frames with a stable face and ROI; ROI displacement.
* **Plausible range:** 42–210 BPM corresponds to the 0.7–3.5 Hz band. Values near the band edges deserve extra scrutiny.

The same reasoning is applied to the **reference** itself in M02/M04: a contact PPG can also be corrupted (motion of the finger, probe dropouts). The oximeter's own HR output in UBFC contains dropout values of 1–3 BPM in four subjects (M02), which is why the sensor HR is only descriptive.

## 5. Implications carried into the other tasks

1. The reference is a **heart rate derived from the contact-PPG waveform** in the same window, not the oximeter's displayed HR (M04).
2. Comparison is **rate-to-rate**, not waveform-to-waveform; no claim about waveform morphology agreement is made without calibration of pulse transit time and clock offset.
3. Any rejection rule must use **video-only** information at inference time; the reference is used only for offline evaluation (M05).
4. A measurement that fails the quality gate is **reported as a failure**, never replaced by a guess. A false heart rate can cause unwarranted reassurance or anxiety (A2, risk K1/K4).
5. This is an academic prototype. It is **not** a medical device and its output is not a diagnosis.

## References

1. Allen, J. (2007). Photoplethysmography and its application in clinical physiological measurement. *Physiological Measurement*, 28(3), R1–R39.
2. Bobbia, S., Macwan, R., Benezeth, Y., Mansouri, A., Dubois, J. (2019). Unsupervised skin tissue segmentation for remote photoplethysmography. *Pattern Recognition Letters*, 124, 82–90. https://doi.org/10.1016/j.patrec.2017.10.017
3. Verkruysse, W., Svaasand, L. O., Nelson, J. S. (2008). Remote plethysmographic imaging using ambient light. *Optics Express*, 16(26), 21434–21445.
4. Sun, Y., Thakor, N. (2016). Photoplethysmography revisited: from contact to noncontact, from point to imaging. *IEEE Transactions on Biomedical Engineering*, 63(3), 463–477.
5. de Haan, G., Jeanne, V. (2013). Robust pulse rate from chrominance-based rPPG. *IEEE TBME*, 60(10), 2878–2886.
6. Wang, W., den Brinker, A. C., Stuijk, S., de Haan, G. (2017). Algorithmic principles of remote PPG. *IEEE TBME*, 64(7), 1479–1491.
7. Kamshilin, A. A., Nippolainen, E., Sidorov, I. S., et al. (2015). A new look at the essence of the imaging photoplethysmography. *Scientific Reports*, 5, 10494.
8. Dasari, A., Prakash, S. K. A., Jeni, L. A., Tucker, C. S. (2021). Evaluation of biases in remote photoplethysmography methods. *npj Digital Medicine*, 4, 91.

## File and where it goes on GitHub

| File | What it is | Path in the repository |
|---|---|---|
| `M01_Physiology.md` | This document (GitHub version) | `docs/validation/M01/M01_Physiology.md` |
| `M01_Physiology.docx` | This document (Word version, for submission) | `docs/validation/M01/M01_Physiology.docx` |
