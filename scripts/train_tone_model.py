"""Train the research-only MFCC/delta-plus-tone Voice model on all records."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import joblib
import numpy as np
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.run_tone_experiment import EVALUATION_SEED, load_dataset
from src.voice.tone import tone_feature_names


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument(
        "--model-path",
        type=Path,
        default=PROJECT_ROOT / "models" / "voice_tone_model.joblib",
    )
    parser.add_argument(
        "--config-path",
        type=Path,
        default=PROJECT_ROOT / "models" / "voice_tone_model_config.json",
    )
    return parser.parse_args()


def md5(path: Path) -> str:
    digest = hashlib.md5(usedforsecurity=False)
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    args = parse_args()
    baseline, tone, labels, _actors, _recordings = load_dataset(args.archive)
    features = np.concatenate((baseline, tone), axis=1)
    model = make_pipeline(
        StandardScaler(),
        SVC(C=10, kernel="rbf", gamma="scale", class_weight="balanced"),
    )
    model.fit(features, labels)

    args.model_path.parent.mkdir(parents=True, exist_ok=True)
    args.config_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, args.model_path)
    config = {
        "status": "research_only_not_connected_to_live_inference",
        "feature_size": int(features.shape[1]),
        "baseline_feature_size": int(baseline.shape[1]),
        "tone_feature_size": int(tone.shape[1]),
        "tone_feature_names": list(tone_feature_names()),
        "model": "standardized RBF SVM, C=10, gamma=scale, balanced class weights",
        "classes": sorted(str(label) for label in np.unique(labels)),
        "training_records": int(features.shape[0]),
        "training_actors": int(np.unique(_actors).size),
        "evaluation_seed": EVALUATION_SEED,
        "source_archive_md5": md5(args.archive),
        "production_replacement": False,
    }
    args.config_path.write_text(json.dumps(config, indent=2))
    print(json.dumps(config, indent=2))


if __name__ == "__main__":
    main()
