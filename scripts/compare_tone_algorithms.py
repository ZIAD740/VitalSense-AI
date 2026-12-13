"""Compare tone-feature classifiers with nested actor-disjoint validation."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from sklearn.model_selection import GridSearchCV, StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC, LinearSVC

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.run_tone_experiment import CLASS_ORDER, EVALUATION_SEED, load_dataset

OUTER_FOLDS = 6
INNER_FOLDS = 4
INNER_SEED = 271


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=PROJECT_ROOT / "results" / "tone_algorithm_search",
    )
    return parser.parse_args()


def model_specs() -> dict[str, tuple[object, dict[str, list[object]]]]:
    return {
        "rbf_svm": (
            make_pipeline(
                StandardScaler(),
                SVC(class_weight="balanced", kernel="rbf"),
            ),
            {
                "svc__C": [1.0, 10.0],
                "svc__gamma": ["scale"],
            },
        ),
        "linear_svm": (
            make_pipeline(
                StandardScaler(),
                LinearSVC(class_weight="balanced", max_iter=5000),
            ),
            {"linearsvc__C": [0.1, 1.0]},
        ),
        "logistic_regression": (
            make_pipeline(
                StandardScaler(),
                LogisticRegression(class_weight="balanced", max_iter=3000),
            ),
            {"logisticregression__C": [0.1, 1.0]},
        ),
        "random_forest": (
            RandomForestClassifier(
                class_weight="balanced",
                n_jobs=1,
                random_state=EVALUATION_SEED,
            ),
            {
                "n_estimators": [100],
                "max_features": ["sqrt"],
                "min_samples_leaf": [1, 3],
                "max_depth": [None, 12],
            },
        ),
    }


def evaluate_nested(
    name: str,
    estimator: object,
    grid: dict[str, list[object]],
    features: np.ndarray,
    labels: np.ndarray,
    actors: np.ndarray,
    splits: list[tuple[np.ndarray, np.ndarray]],
) -> tuple[dict[str, object], np.ndarray]:
    predictions = np.empty(labels.shape, dtype=object)
    fold_scores: list[float] = []
    selected_parameters: dict[str, dict[str, object]] = {}

    for fold, (train, test) in enumerate(splits, start=1):
        print(f"{name}: starting fold {fold}/{len(splits)}", flush=True)
        if set(actors[train]).intersection(actors[test]):
            raise AssertionError(f"Actor leakage detected in fold {fold}.")
        inner = list(
            StratifiedGroupKFold(
                n_splits=INNER_FOLDS,
                shuffle=True,
                random_state=INNER_SEED,
            ).split(features[train], labels[train], actors[train])
        )
        search = GridSearchCV(
            estimator,
            grid,
            scoring="f1_macro",
            cv=inner,
            n_jobs=1,
            refit=True,
        )
        search.fit(features[train], labels[train])
        predictions[test] = search.predict(features[test])
        fold_scores.append(float(f1_score(labels[test], predictions[test], average="macro")))
        selected_parameters[str(fold)] = {
            key: (None if value is None else value)
            for key, value in search.best_params_.items()
        }

    report = classification_report(
        labels,
        predictions,
        labels=CLASS_ORDER,
        output_dict=True,
        zero_division=0,
    )
    metrics = {
        "model": name,
        "recordings": int(labels.size),
        "actors": int(np.unique(actors).size),
        "outer_folds": len(splits),
        "inner_folds": INNER_FOLDS,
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
        "selected_parameters": selected_parameters,
    }
    return metrics, predictions


def main() -> None:
    args = parse_args()
    if not args.archive.is_file():
        raise SystemExit(f"Archive not found: {args.archive}")
    baseline, tone, labels, actors, recordings = load_dataset(args.archive)
    features = np.concatenate((baseline, tone), axis=1)
    splits = list(
        StratifiedGroupKFold(
            n_splits=OUTER_FOLDS,
            shuffle=True,
            random_state=EVALUATION_SEED,
        ).split(features, labels, actors)
    )

    results: dict[str, object] = {
        "archive": str(args.archive),
        "evaluation_seed": EVALUATION_SEED,
        "outer_folds": OUTER_FOLDS,
        "inner_folds": INNER_FOLDS,
        "feature_size": int(features.shape[1]),
        "recordings": int(features.shape[0]),
        "actors": int(np.unique(actors).size),
        "class_order": list(CLASS_ORDER),
        "models": {},
    }
    predictions: dict[str, list[str]] = {"recording": recordings}
    for name, (estimator, grid) in model_specs().items():
        metrics, model_predictions = evaluate_nested(
            name, estimator, grid, features, labels, actors, splits
        )
        results["models"][name] = metrics
        predictions[name] = model_predictions.tolist()
        print(f"{name}: macro_f1={metrics['macro_f1']:.6f}")

    best_name = max(
        results["models"], key=lambda key: results["models"][key]["macro_f1"]
    )
    results["best_model"] = best_name
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "metrics.json").write_text(json.dumps(results, indent=2))
    (args.output_dir / "predictions.json").write_text(json.dumps(predictions, indent=2))
    print(json.dumps({"best_model": best_name, "metrics": results["models"][best_name]}, indent=2))


if __name__ == "__main__":
    main()
