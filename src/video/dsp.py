"""Video-only M06 colour processing, adapted from Tala Arnaout's M06/M09/M10."""
from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, detrend, sosfiltfilt

WINDOW_S = 40.0
BAND_HZ = (0.7, 3.5)
FACE_MIN = 0.90
SNR_MIN_DB = -3.0
AGREEMENT_MAX_BPM = 10.0
# Across a larger gap even the Nyquist sampling condition for 3.5 Hz is lost.
MAX_GAP_S = 0.5 / BAND_HZ[1]


class VideoProblem(Exception):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def unusable(message):
    return VideoProblem("LOW_SIGNAL_QUALITY", message)


def scale(values, axis=None):
    sd = np.std(values, axis=axis, keepdims=True)
    if not np.all(np.isfinite(sd) & (sd > np.finfo(float).eps)):
        raise unusable("Insufficient colour variation.")
    return (values - np.mean(values, axis=axis, keepdims=True)) / sd


def normalize_channels(window):
    means = window.mean(axis=0)
    if not np.all(np.isfinite(means) & (means > 0)):
        raise unusable("Undefined channel mean.")
    return window / means


def weighted(a, b):
    denominator = b.std()
    if not np.isfinite(denominator) or denominator <= np.finfo(float).eps:
        raise unusable("Undefined colour projection.")
    return (a.std() / denominator) * b


def roi_pulse(rgb, fs, method, sos):
    if method == "GREEN":
        return normalize_channels(rgb)[:, 1] - 1
    width = int(np.ceil(1.6 * fs))
    chrom = method == "CHROM"
    if not chrom and method != "POS":
        raise ValueError("Unknown colour method.")
    if chrom:
        width += width % 2
        if width <= 3 * (2 * len(sos) + 1):
            raise unusable("Too few samples for the CHROM window filter.")
    step = width // 2 if chrom else 1
    out = np.zeros(len(rgb))
    hann = np.hanning(width)
    for start in range(0, len(rgb) - width + 1, step):
        r, g, b = normalize_channels(rgb[start:start + width]).T
        if chrom:
            x = sosfiltfilt(sos, 3*r - 2*g)
            y = sosfiltfilt(sos, 1.5*r + g - 1.5*b)
            contribution = hann * (x - weighted(x, y))
        else:
            x, y = g - b, -2*r + g + b
            h = x + weighted(x, y)
            contribution = h - h.mean()
        out[start:start + width] += contribution
    return out


def estimate(regions, fs, method):
    """Return the filtered M06 signal, in-band spectrum and dominant BPM."""
    sos = butter(3, BAND_HZ, btype="bandpass", fs=fs, output="sos")
    pulses = np.array([roi_pulse(region, fs, method, sos) for region in regions])
    combined = scale(pulses, axis=1).mean(axis=0)
    filtered = sosfiltfilt(sos, scale(detrend(combined)))
    n_fft = max(len(filtered), round(fs * 60 / 0.1))
    f = np.fft.rfftfreq(n_fft, 1 / fs)
    power = abs(np.fft.rfft(filtered * np.hanning(len(filtered)), n_fft)) ** 2
    band = (f >= BAND_HZ[0]) & (f <= BAND_HZ[1])
    f, power = f[band], power[band]
    if not power.size or not np.all(np.isfinite(power)) or power.max() <= 0:
        raise unusable("Undefined in-band spectrum.")
    return filtered, f, power, float(f[power.argmax()] * 60)


def peak_snr(frequency, power, bpm):
    peak = bpm / 60
    signal = (abs(frequency - peak) <= 0.1) | (abs(frequency - 2 * peak) <= 0.1)
    inside, outside = power[signal].sum(), power[~signal].sum()
    if min(inside, outside) <= 0:
        raise unusable("Undefined spectral power ratio.")
    return float(10 * np.log10(inside / outside))


def check_quality(snr_db, difference):
    if not np.isfinite([snr_db, difference]).all():
        raise unusable("Undefined quality indicators.")
    if snr_db < SNR_MIN_DB or difference > AGREEMENT_MAX_BPM:
        raise unusable("Insufficient peak strength or colour-method agreement.")


@dataclass
class Pulse:
    bpm: float
    grid: np.ndarray
    filtered: np.ndarray
    diagnostics: dict


def analyze_rgb(times, rgb, *, final_frame_interval=0.0, diagnostics=None):
    """Times in seconds, RGB as frames x regions x channels. Missing ROIs are NaN.
    
    Research replay uses the timestamp span. Decoders may supply a measured last
    frame interval for the 40 s recording boundary. Both use the same M06 grid.
    """
    info = diagnostics if diagnostics is not None else {}
    t = np.asarray(times, dtype=float)
    values = np.asarray(rgb, dtype=float)
    if t.ndim != 1 or len(t) == 0 or values.shape != (len(t), 3, 3):
        raise VideoProblem("INVALID_FILE", "Missing frame observations.")
    dt = np.diff(t)
    if not np.isfinite(t).all() or np.any(dt <= 0):
        raise VideoProblem("INVALID_FILE", "Unreliable frame timestamps.")
    t = t - t[0]
    duration = float(t[-1] + final_frame_interval)
    info.update(duration_s=duration, decoded_frames=len(t))
    if duration < WINDOW_S - 1e-8:
        raise VideoProblem("TOO_SHORT", "At least 40 seconds of video are required.")
    if duration > 90 + 1e-8:
        raise VideoProblem("INVALID_FILE", "The recording exceeds 90 seconds.")
    fs = float(1 / np.median(dt))
    if not np.isfinite(fs) or fs <= 2 * BAND_HZ[1]:
        raise unusable("Sampling rate cannot resolve the analysis band.")
    mask = t <= WINDOW_S
    valid = np.isfinite(values).all(axis=(1, 2))
    coverage = float(valid[mask].mean())
    info.update(fs_hz=fs, face_coverage=coverage, analysis_frames=int(mask.sum()),
                valid_frames=int(valid[mask].sum()))
    if coverage < FACE_MIN:
        raise VideoProblem("NO_FACE", "Too few frames contain a usable face and three regions.")
    grid = np.arange(int(WINDOW_S * fs)) / fs
    stop = min(np.searchsorted(t, WINDOW_S, side="right") + 1, len(t))
    keep = valid[:stop]
    tv, vv = t[:stop][keep], values[:stop][keep]
    if (tv[0] > MAX_GAP_S or grid[-1] - tv[-1] > MAX_GAP_S
            or np.any(np.diff(tv)[tv[:-1] < grid[-1]] > MAX_GAP_S)):
        raise unusable("A sampling gap interrupts the analysis window.")
    regions = [np.column_stack([np.interp(grid, tv, c) for c in region.T])
               for region in vv.transpose(1, 0, 2)]
    filtered, f, power, bpm = estimate(regions, fs, "CHROM")
    pos_bpm = estimate(regions, fs, "POS")[3]
    snr = peak_snr(f, power, bpm)
    brightness = values[mask & valid].sum(axis=2).mean(axis=1)
    difference = abs(bpm - pos_bpm)
    info.update(chrom_bpm=bpm, pos_bpm=pos_bpm, snr_db=snr,
                chrom_pos_difference_bpm=difference,
                intensity_instability_pct=float(100 * (brightness / brightness.mean()).std()))
    check_quality(snr, difference)
    return Pulse(bpm, grid, filtered, info)

