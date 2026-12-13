"""Versioned runtime settings for the Voice inference engine."""

from pathlib import Path

SAMPLE_RATE = 16_000
PRE_EMPHASIS = 0.97
WINDOW_SAMPLES = 400
HOP_SAMPLES = 160
FFT_SIZE = 512
MEL_FILTERS = 40
MFCC_COUNT = 13
FEATURE_SIZE = 52

MIN_DURATION_S = 2.0
MAX_DURATION_S = 15.0
MIN_RMS = 0.005
CLIPPING_RATIO_LIMIT = 0.01

CLASSES = ("Neutral", "Happy", "Sad", "Angry")
MODEL_PATH = Path(__file__).resolve().parents[2] / "models" / "voice_model.joblib"
MODEL_CONFIG_PATH = (
    Path(__file__).resolve().parents[2] / "models" / "voice_model_config.json"
)
