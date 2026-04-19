from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.pipeline import Pipeline
import warnings

from src.config import (
    BUNDLED_MODEL_LATEST_PATH,
    BUNDLED_MODELS_DIR,
    MODEL_LATEST_PATH,
    MODELS_DIR,
    ensure_project_dirs,
)
from src.data.feature_engineering import create_modeling_dataset
from src.data.preprocessing import build_preprocessor, time_based_train_test_split
from src.data.schema import MODEL_CATEGORICAL_FEATURES, MODEL_FEATURE_COLUMNS, MODEL_NUMERIC_FEATURES
from src.models.evaluator import calculate_regression_metrics, extract_feature_importance
from src.models.registry import create_estimator, model_label


@dataclass
class TrainingResult:
    artifact: dict[str, Any]
    artifact_path: Path
    engineered_rows: int


@dataclass
class ModelLoadResult:
    artifact: dict[str, Any] | None
    message: str | None = None


def _sanitize_dataframe_for_persistence(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Convert pandas extension dtypes to portable Python/numpy-backed dtypes.

    This avoids deployment-time unpickle failures from optional backends such as
    pyarrow when model artifacts are loaded in a lean runtime.
    """
    safe_frame = dataframe.copy()
    for column in safe_frame.columns:
        dtype = safe_frame[column].dtype
        if pd.api.types.is_string_dtype(dtype):
            safe_frame[column] = safe_frame[column].astype(object)
    safe_frame.columns = pd.Index([value for value in safe_frame.columns], dtype=object)
    if pd.api.types.is_string_dtype(safe_frame.index.dtype):
        safe_frame.index = pd.Index([value for value in safe_frame.index], dtype=object)
    return safe_frame


def _sanitize_series_for_persistence(series: pd.Series) -> pd.Series:
    safe_series = series.copy()
    if pd.api.types.is_string_dtype(safe_series.dtype):
        safe_series = safe_series.astype(object)
    if pd.api.types.is_string_dtype(safe_series.index.dtype):
        safe_series.index = pd.Index([value for value in safe_series.index], dtype=object)
    return safe_series


def _sanitize_artifact_for_persistence(artifact: dict[str, Any]) -> dict[str, Any]:
    safe_artifact: dict[str, Any] = {}
    for key, value in artifact.items():
        if isinstance(value, pd.DataFrame):
            safe_artifact[key] = _sanitize_dataframe_for_persistence(value)
        elif isinstance(value, pd.Series):
            safe_artifact[key] = _sanitize_series_for_persistence(value)
        else:
            safe_artifact[key] = value
    return safe_artifact


def _save_artifact(artifact: dict[str, Any]) -> Path:
    ensure_project_dirs()
    timestamp = pd.Timestamp.utcnow().strftime("%Y%m%d_%H%M%S")
    model_key = artifact["model_name"]
    snapshot_path = MODELS_DIR / f"demand_model_{model_key}_{timestamp}.joblib"
    safe_artifact = _sanitize_artifact_for_persistence(artifact)
    latest_temp_path = MODEL_LATEST_PATH.with_suffix(".tmp")
    joblib.dump(safe_artifact, snapshot_path)
    joblib.dump(safe_artifact, latest_temp_path)
    latest_temp_path.replace(MODEL_LATEST_PATH)
    return snapshot_path


def _load_compatible_artifact(path: Path) -> ModelLoadResult:
    try:
        with warnings.catch_warnings(record=True) as caught_warnings:
            warnings.simplefilter("always")
            artifact = joblib.load(path)
    except Exception as exc:
        return ModelLoadResult(
            artifact=None,
            message=f"Saved model `{path.name}` could not be loaded in this environment ({exc}). Retrain the model to refresh the artifact.",
        )

    version_warnings = [warning for warning in caught_warnings if warning.category.__name__ == "InconsistentVersionWarning"]
    trained_version = artifact.get("sklearn_version", "unknown")
    current_version = sklearn.__version__

    if version_warnings:
        return ModelLoadResult(
            artifact=None,
            message=(
                f"Ignored saved model `{path.name}` because it was trained with scikit-learn {trained_version} "
                f"and the current environment is using {current_version}. Retrain the model in this environment."
            ),
        )

    if trained_version != "unknown" and trained_version != current_version:
        return ModelLoadResult(
            artifact=None,
            message=(
                f"Ignored saved model `{path.name}` because its recorded scikit-learn version is {trained_version} "
                f"but the current environment is {current_version}. Retrain the model in this environment."
            ),
        )

    return ModelLoadResult(artifact=artifact)


def _candidate_model_paths() -> list[Path]:
    candidates: list[Path] = []

    for direct_candidate in (MODEL_LATEST_PATH, BUNDLED_MODEL_LATEST_PATH):
        if direct_candidate.exists() and direct_candidate not in candidates:
            candidates.append(direct_candidate)

    snapshot_directories = []
    for directory in (MODELS_DIR, BUNDLED_MODELS_DIR):
        if directory not in snapshot_directories:
            snapshot_directories.append(directory)

    for directory in snapshot_directories:
        snapshots = sorted(directory.glob("demand_model_*.joblib"), key=lambda path: path.stat().st_mtime, reverse=True)
        for snapshot in snapshots:
            if snapshot not in candidates:
                candidates.append(snapshot)

    return candidates


def load_latest_model_artifact() -> ModelLoadResult:
    candidates = _candidate_model_paths()

    if not candidates:
        return ModelLoadResult(artifact=None)

    messages: list[str] = []
    for candidate in candidates:
        result = _load_compatible_artifact(candidate)
        if result.artifact is not None:
            if messages and result.message:
                messages.append(result.message)
            if messages:
                return ModelLoadResult(artifact=result.artifact, message=" ".join(messages))
            return result
        if result.message:
            messages.append(result.message)

    return ModelLoadResult(artifact=None, message=" ".join(messages) if messages else None)


def train_demand_model(dataframe: pd.DataFrame, model_name: str, test_fraction: float = 0.2) -> TrainingResult:
    engineered = create_modeling_dataset(dataframe)
    train_frame, test_frame = time_based_train_test_split(engineered, test_fraction=test_fraction)

    preprocessor = build_preprocessor(MODEL_NUMERIC_FEATURES, MODEL_CATEGORICAL_FEATURES)
    pipeline = Pipeline(
        steps=[
            ("preprocessor", preprocessor),
            ("model", create_estimator(model_name)),
        ]
    )

    X_train = train_frame[MODEL_FEATURE_COLUMNS]
    y_train = train_frame["trip_count"]
    X_test = test_frame[MODEL_FEATURE_COLUMNS]
    y_test = test_frame["trip_count"]

    pipeline.fit(X_train, y_train)

    train_predictions = np.clip(pipeline.predict(X_train), a_min=0, a_max=None)
    test_predictions = np.clip(pipeline.predict(X_test), a_min=0, a_max=None)

    metrics = calculate_regression_metrics(y_test, test_predictions)
    train_metrics = calculate_regression_metrics(y_train, train_predictions)
    benchmark_metrics = calculate_regression_metrics(y_test, test_frame["lag_1"].fillna(0))
    feature_importance = extract_feature_importance(pipeline)

    holdout_predictions = test_frame[
        [
            "timestamp",
            "zone",
            "vehicle_type",
            "latitude",
            "longitude",
            "available_vehicles",
            "trip_count",
        ]
    ].copy()
    holdout_predictions["predicted_demand"] = test_predictions
    holdout_predictions = holdout_predictions.rename(columns={"trip_count": "actual_demand"})

    artifact = {
        "model_name": model_name,
        "model_label": model_label(model_name),
        "sklearn_version": sklearn.__version__,
        "trained_at": pd.Timestamp.now().isoformat(),
        "pipeline": pipeline,
        "metrics": metrics,
        "train_metrics": train_metrics,
        "benchmark_metrics": benchmark_metrics,
        "train_size": int(len(train_frame)),
        "test_size": int(len(test_frame)),
        "train_start": train_frame["timestamp"].min(),
        "train_end": train_frame["timestamp"].max(),
        "test_start": test_frame["timestamp"].min(),
        "test_end": test_frame["timestamp"].max(),
        "feature_columns": MODEL_FEATURE_COLUMNS,
        "numeric_features": MODEL_NUMERIC_FEATURES,
        "categorical_features": MODEL_CATEGORICAL_FEATURES,
        "feature_importance": feature_importance,
        "test_predictions": holdout_predictions,
    }

    artifact_path = _save_artifact(artifact)
    return TrainingResult(artifact=artifact, artifact_path=artifact_path, engineered_rows=int(len(engineered)))
