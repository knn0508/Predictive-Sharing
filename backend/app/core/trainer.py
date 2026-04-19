"""Trainer adapter.

Wraps src/models/trainer.py for use in the FastAPI backend.
"""

from pathlib import Path
from typing import Any, Optional

import joblib
import pandas as pd
import sklearn
import warnings

from src.models.trainer import (
    train_demand_model,
    load_latest_model_artifact,
    TrainingResult,
)


class TrainingResponse:
    """Response from training operation."""

    def __init__(self, result: TrainingResult):
        self.artifact_path: Path = result.artifact_path
        self.engineered_rows: int = result.engineered_rows
        self.metrics: dict = result.artifact.get("metrics", {})
        self.train_metrics: dict = result.artifact.get("train_metrics", {})
        self.benchmark_metrics: dict = result.artifact.get("benchmark_metrics", {})
        self.model_name: str = result.artifact.get("model_name", "unknown")
        self.model_label: str = result.artifact.get("model_label", "unknown")
        self.trained_at: str = result.artifact.get("trained_at", "")
        self.train_size: int = result.artifact.get("train_size", 0)
        self.test_size: int = result.artifact.get("test_size", 0)
        self.feature_importance: dict = result.artifact.get("feature_importance", {})

    def to_dict(self) -> dict:
        """Convert to dictionary for API response."""
        return {
            "artifact_path": str(self.artifact_path),
            "engineered_rows": self.engineered_rows,
            "metrics": self.metrics,
            "train_metrics": self.train_metrics,
            "benchmark_metrics": self.benchmark_metrics,
            "model_name": self.model_name,
            "model_label": self.model_label,
            "trained_at": self.trained_at,
            "train_size": self.train_size,
            "test_size": self.test_size,
            "feature_importance": self.feature_importance,
        }


def train_model(
    dataframe: pd.DataFrame,
    model_name: str = "gradient_boosting",
    test_fraction: float = 0.2,
) -> TrainingResponse:
    """Train a demand forecasting model.

    Args:
        dataframe: Input data with features and target
        model_name: Name of the model type to train
        test_fraction: Fraction of data to use for testing

    Returns:
        TrainingResponse with metrics and metadata
    """
    result = train_demand_model(
        dataframe=dataframe,
        model_name=model_name,
        test_fraction=test_fraction,
    )
    return TrainingResponse(result)


def get_latest_model() -> Optional[dict]:
    """Get the latest trained model artifact.

    Returns:
        Model artifact dict if available, None otherwise
    """
    result = load_latest_model_artifact()
    if result.artifact:
        return result.artifact
    return None


def load_model_artifact_from_path(path: str | Path) -> Optional[dict]:
    """Load a specific persisted model artifact if it is version-compatible."""
    artifact_path = Path(path)
    if not artifact_path.exists():
        return None

    try:
        with warnings.catch_warnings(record=True) as caught_warnings:
            warnings.simplefilter("always")
            artifact = joblib.load(artifact_path)
    except Exception:
        return None

    if any(warning.category.__name__ == "InconsistentVersionWarning" for warning in caught_warnings):
        return None

    trained_version = artifact.get("sklearn_version")
    if trained_version and trained_version != sklearn.__version__:
        return None

    return artifact


def get_model_info() -> dict:
    """Get information about the current model state.

    Returns:
        Dictionary with model info or error message
    """
    result = load_latest_model_artifact()
    if result.artifact:
        return {
            "available": True,
            "model_name": result.artifact.get("model_name"),
            "model_label": result.artifact.get("model_label"),
            "trained_at": result.artifact.get("trained_at"),
            "metrics": result.artifact.get("metrics", {}),
            "message": result.message,
        }
    return {
        "available": False,
        "message": result.message or "No model available. Train a model first.",
    }
