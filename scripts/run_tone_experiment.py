"""Run actor-disjoint baseline versus tone-feature Voice experiments."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from scipy.io import wavfile
from sklearn.base import clone
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.voice.features import extract_features
from src.voice.tone import extract_tone_features, tone_feature_names

LABELS = {1: "Neutral", 3: "Happy", 4: "Sad", 5: "Angry"}
CLASS_ORDER = tuple(LABELS.values())
EXPECTED_ARCHIVE_MD5 = "bc696df654c87fed845eb13823edef8a"
EVALUATION_SEED = 19
FOLD_COUNT = 6


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--archive",
        type=Path,
        required=True,
        help="Path to the official RAVDESS audio ZIP archive.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=PROJECT_ROOT / "results" / "tone_experiment",
        help="Directory for derived metrics and predictions.",
    )
    parser.add_argument(
        "--skip-md5",
        action="store_true",
        help="Skip the official archive checksum verification.",
    )
    return parser.parse_args()


def archive_md5(path: Path) -> str:
    digest = hashlib.md5(usedforsecurity=False)
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def decode_archive_audio(archive: ZipFile, name: str) -> tuple[np.ndarray, int]:
    rate, audio = wavfile.read(io.BytesIO(archive.read(name)))
    if audio.dtype != np.int16 or audio.size == 0 or not np.isfinite(audio).all():
        raise ValueError(f"Unsupported audio data in {name}")
    if audio.ndim == 2:
        audio = audio.astype(np.float64).mean(axis=1)
    elif audio.ndim != 1:
        raise ValueError(f"Unsupported audio shape in {name}: {audio.shape}")
    return audio.astype(np.float64) / 32768.0, int(rate)


def load_dataset(
    archive_path: Path,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, list[str]]:
    baseline_vectors: list[np.ndarray] = []
    tone_vectors: list[np.ndarray] = []
    labels: list[str] = []
    actors: list[int] = []
    recordings: list[str] = []

    with ZipFile(archive_path) as archive:
        names = sorted(name for name in archive.namelist() if name.lower().endswith(".wav"))
        for name in names:
            fields = Path(name).stem.split("-")
            if len(fields) != 7:
                continue
            mode, channel, emotion, _intensity, _statement, _repetition, actor = map(
                int, fields
            )
            if (mode, channel) != (3, 1) or emotion not in LABELS:
                continue
            signal, rate = decode_archive_audio(archive, name)
            if not np.any(signal):
                continue
            baseline_vectors.append(extract_features(signal, rate))
            tone_vectors.append(extract_tone_features(signal, rate))
            labels.append(LABELS[emotion])
            actors.append(actor)
            recordings.append(name)

    if not labels:
        raise ValueError("No valid RAVDESS records were found in the archive.")
    return (
        np.asarray(baseline_vectors),
        np.asarray(tone_vectors),
        np.asarray(labels, dtype=object),
        np.asarray(actors, dtype=int),
        recordings,
    )


def evaluate_model(
    estimator: object,
    features: np.ndarray,
    labels: np.ndarray,
    actors: np.ndarray,
    splits: list[tuple[np.ndarray, np.ndarray]],
) -> tuple[dict[str, object], np.ndarray]:
    predictions = np.empty(labels.shape, dtype=object)
    fold_scores: list[float] = []
    for fold, (train, test) in enumerate(splits, start=1):
        if set(actors[train]).intersection(actors[test]):
            raise AssertionError(f"Actor leakage detected in fold {fold}.")
        fitted = clone(estimator).fit(features[train], labels[train])
        predictions[test] = fitted.predict(features[test])
        fold_scores.append(float(f1_score(labels[test], predictions[test], average="macro")))

    report = classification_report(
        labels,
        predictions,
        labels=CLASS_ORDER,
        output_dict=True,
        zero_division=0,
    )
    metrics = {
        "recordings": int(labels.size),
        "actors": int(np.unique(actors).size),
        "folds": len(splits),
        "accuracy": float(accuracy_score(labels, predictions)),
        "balanced_accuracy": float(balanced_accuracy_score(labels, predictions)),
        "macro_f1": float(f1_score(labels, predictions, average="macro")),
        "fold_macro_f1": fold_scores,
        "fold_macro_f1_mean": float(np.mean(fold_scores)),
        "fold_macro_f1_std": float(np.std(fold_scores, ddof=1)),
        "classification_report": report,
        "confusion_matrix": confusion_matrix(
            labels, predictions, labels=CLASS_ORDER
        ).tolist(),
    }
    return metrics, predictions


def main() -> None:
    args = parse_args()
    if not args.archive.is_file():
        raise SystemExit(f"Archive not found: {args.archive}")
    checksum = archive_md5(args.archive)
    if not args.skip_md5 and checksum != EXPECTED_ARCHIVE_MD5:
        raise SystemExit(
            "Archive MD5 does not match the expected official RAVDESS evidence archive. "
            "Use --skip-md5 only when the archive provenance is documented."
        )

    baseline, tone, labels, actors, recordings = load_dataset(args.archive)
    splitter = StratifiedGroupKFold(
        n_splits=FOLD_COUNT,
        shuffle=True,
        random_state=EVALUATION_SEED,
    )
    splits = list(splitter.split(baseline, labels, actors))
    estimator = make_pipeline(
        StandardScaler(),
        SVC(C=10, kernel="rbf", gamma="scale", class_weight="balanced"),
    )

    baseline_metrics, baseline_predictions = evaluate_model(
        estimator, baseline, labels, actors, splits
    )
    combined = np.concatenate((baseline, tone), axis=1)
    tone_metrics, tone_predictions = evaluate_model(
        estimator, combined, labels, actors, splits
    )

    args.output_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "recording": recordings,
        "actor": actors.tolist(),
        "label": labels.tolist(),
        "baseline_prediction": baseline_predictions.tolist(),
        "tone_prediction": tone_predictions.tolist(),
    }
    (args.output_dir / "predictions.json").write_text(json.dumps(manifest, indent=2))
    metrics = {
        "archive": str(args.archive),
        "archive_md5": checksum,
        "evaluation_seed": EVALUATION_SEED,
        "folds": FOLD_COUNT,
        "baseline_feature_size": int(baseline.shape[1]),
        "tone_feature_size": int(tone.shape[1]),
        "tone_feature_names": list(tone_feature_names()),
        "combined_feature_size": int(combined.shape[1]),
        "baseline": baseline_metrics,
        "mfcc_delta_plus_tone": tone_metrics,
    }
    (args.output_dir / "metrics.json").write_text(json.dumps(metrics, indent=2))
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
