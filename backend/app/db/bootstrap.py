"""Bootstrap persisted Streamlit assets into backend metadata tables."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from sqlmodel import Session, select

from src.config import (
    BUNDLED_MODEL_LATEST_PATH,
    BUNDLED_MODELS_DIR,
    BUNDLED_RAW_DATA_DIR,
    BUNDLED_SYNTHETIC_DATA_DIR,
    MODEL_LATEST_PATH,
    MODELS_DIR,
    RAW_DATA_DIR,
    SYNTHETIC_DATA_DIR,
)

from ..core.trainer import load_model_artifact_from_path
from .models import Dataset, Experiment, ModelMeta


def _timestamp_from_path(path: Path) -> datetime:
    return datetime.fromtimestamp(path.stat().st_mtime)


def _dataset_display_name(path: Path) -> str:
    stem = path.stem
    if stem.endswith("_latest"):
        stem = stem[:-7]
    return stem.replace("_", " ")


def _candidate_dataset_paths() -> list[Path]:
    latest_candidates = (
        list(RAW_DATA_DIR.glob("*_latest.csv"))
        + list(SYNTHETIC_DATA_DIR.glob("*_latest.csv"))
        + list(BUNDLED_RAW_DATA_DIR.glob("*_latest.csv"))
        + list(BUNDLED_SYNTHETIC_DATA_DIR.glob("*_latest.csv"))
    )
    if latest_candidates:
        ordered = sorted(latest_candidates, key=lambda path: path.stat().st_mtime, reverse=True)
        unique: list[Path] = []
        seen: set[Path] = set()
        for path in ordered:
            resolved = path.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            unique.append(path)
        return unique

    fallback_candidates = (
        list(RAW_DATA_DIR.glob("*.csv"))
        + list(SYNTHETIC_DATA_DIR.glob("*.csv"))
        + list(BUNDLED_RAW_DATA_DIR.glob("*.csv"))
        + list(BUNDLED_SYNTHETIC_DATA_DIR.glob("*.csv"))
    )
    ordered = sorted(
        [path for path in fallback_candidates if path.name != ".gitkeep"],
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    unique: list[Path] = []
    seen: set[Path] = set()
    for path in ordered:
        resolved = path.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        unique.append(path)
    return unique


def _candidate_model_paths() -> list[Path]:
    candidates = [
        candidate
        for candidate in (MODEL_LATEST_PATH, BUNDLED_MODEL_LATEST_PATH)
        if candidate.exists()
    ]
    candidates.extend(MODELS_DIR.glob("demand_model_*.joblib"))
    candidates.extend(BUNDLED_MODELS_DIR.glob("demand_model_*.joblib"))
    ordered = sorted(candidates, key=lambda path: path.stat().st_mtime, reverse=True)
    unique: list[Path] = []
    seen: set[Path] = set()
    for path in ordered:
        resolved = path.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        unique.append(path)
    return unique


def _metrics_payload(artifact: dict) -> dict[str, object]:
    feature_importance = artifact.get("feature_importance", {})
    if isinstance(feature_importance, pd.DataFrame):
        feature_importance = feature_importance.to_dict(orient="records")
    elif isinstance(feature_importance, pd.Series):
        feature_importance = feature_importance.to_dict()

    return {
        "metrics": _json_safe(artifact.get("metrics", {})),
        "train_metrics": _json_safe(artifact.get("train_metrics", {})),
        "benchmark_metrics": _json_safe(artifact.get("benchmark_metrics", {})),
        "train_size": int(artifact.get("train_size", 0)),
        "test_size": int(artifact.get("test_size", 0)),
        "trained_at": artifact.get("trained_at"),
        "model_label": artifact.get("model_label"),
        "feature_importance": _json_safe(feature_importance),
    }


def _json_safe(value: object) -> object:
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    if isinstance(value, tuple):
        return [_json_safe(item) for item in value]
    if isinstance(value, pd.DataFrame):
        return value.to_dict(orient="records")
    if isinstance(value, pd.Series):
        return value.to_dict()
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    if isinstance(value, np.generic):
        return value.item()
    return value


def _nearest_dataset_for_time(session: Session, trained_at: datetime) -> Dataset | None:
    datasets = session.exec(select(Dataset).order_by(Dataset.uploaded_at.desc())).all()
    if not datasets:
        return None

    eligible = [dataset for dataset in datasets if dataset.uploaded_at <= trained_at]
    if eligible:
        return sorted(eligible, key=lambda dataset: dataset.uploaded_at, reverse=True)[0]

    return datasets[0]


def sync_workspace_assets(session: Session) -> dict[str, int]:
    """Register existing saved datasets and model artifacts with the backend catalog."""
    dataset_count = 0
    model_count = 0
    experiment_count = 0

    existing_dataset_paths = {
        Path(dataset.source_path).resolve()
        for dataset in session.exec(select(Dataset)).all()
        if dataset.source_path
    }

    for path in _candidate_dataset_paths():
        resolved_path = path.resolve()
        if resolved_path in existing_dataset_paths:
            continue

        dataset = Dataset(
            name=_dataset_display_name(path),
            filename=path.name,
            source_path=str(resolved_path),
            uploaded_at=_timestamp_from_path(path),
        )
        session.add(dataset)
        session.commit()
        session.refresh(dataset)
        existing_dataset_paths.add(resolved_path)
        dataset_count += 1

    existing_versions = {model.version for model in session.exec(select(ModelMeta)).all()}

    for path in _candidate_model_paths():
        if path.name in existing_versions:
            continue

        artifact = load_model_artifact_from_path(path)
        if artifact is None:
            continue

        trained_at_value = artifact.get("trained_at")
        trained_at = pd.Timestamp(trained_at_value).to_pydatetime() if trained_at_value else _timestamp_from_path(path)
        metrics_payload = _metrics_payload(artifact)

        model_meta = ModelMeta(
            name=str(artifact.get("model_name", path.stem)),
            version=path.name,
            trained_at=trained_at,
            metrics_json=json.dumps(metrics_payload),
        )
        session.add(model_meta)
        session.commit()
        session.refresh(model_meta)
        existing_versions.add(path.name)
        model_count += 1

        dataset = _nearest_dataset_for_time(session, trained_at)
        experiment = Experiment(
            model_id=model_meta.id,
            dataset_id=dataset.id if dataset else None,
            params_json=json.dumps(
                {
                    "artifact_path": str(path.resolve()),
                    "bootstrapped_from_streamlit": True,
                }
            ),
            metrics_json=json.dumps(metrics_payload),
            run_at=trained_at,
        )
        session.add(experiment)
        session.commit()
        experiment_count += 1

    return {
        "datasets_added": dataset_count,
        "models_added": model_count,
        "experiments_added": experiment_count,
    }
