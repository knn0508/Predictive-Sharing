from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import BinaryIO

import pandas as pd

from src.config import (
    BUNDLED_RAW_DATA_DIR,
    BUNDLED_SYNTHETIC_DATA_DIR,
    RAW_DATA_DIR,
    SYNTHETIC_DATA_DIR,
    ensure_project_dirs,
)
from src.data.validator import ValidationResult, validate_and_prepare_dataset


def load_csv_dataset(source: str | Path | BytesIO | BinaryIO, dataset_name: str = "uploaded_csv") -> ValidationResult:
    dataframe = pd.read_csv(source)
    return validate_and_prepare_dataset(dataframe, dataset_name=dataset_name)


def persist_dataset_snapshot(dataframe: pd.DataFrame, source_name: str, synthetic: bool = False) -> Path:
    ensure_project_dirs()
    target_directory = SYNTHETIC_DATA_DIR if synthetic else RAW_DATA_DIR
    timestamp = pd.Timestamp.utcnow().strftime("%Y%m%d_%H%M%S")
    safe_name = source_name.lower().replace(" ", "_")
    snapshot_path = target_directory / f"{safe_name}_{timestamp}.csv"
    latest_path = target_directory / f"{safe_name}_latest.csv"
    dataframe.to_csv(snapshot_path, index=False)
    dataframe.to_csv(latest_path, index=False)
    return snapshot_path


def _load_validated_snapshot(path: Path) -> pd.DataFrame | None:
    dataframe = pd.read_csv(path)
    result = validate_and_prepare_dataset(dataframe, dataset_name=path.name)
    return result.data if not result.errors else None


def _latest_snapshot_path(directory: Path) -> Path | None:
    candidates = sorted(directory.glob("*_latest.csv"), key=lambda path: path.stat().st_mtime, reverse=True)
    return candidates[0] if candidates else None


def _candidate_latest_paths(primary_directory: Path, bundled_directory: Path) -> list[Path]:
    candidates: list[Path] = []
    for directory in (primary_directory, bundled_directory):
        try:
            latest_path = _latest_snapshot_path(directory)
        except FileNotFoundError:
            latest_path = None
        if latest_path is None:
            continue
        if latest_path not in candidates:
            candidates.append(latest_path)
    return candidates


def load_latest_uploaded_dataset_snapshot() -> pd.DataFrame | None:
    ensure_project_dirs()
    for latest_path in _candidate_latest_paths(RAW_DATA_DIR, BUNDLED_RAW_DATA_DIR):
        loaded = _load_validated_snapshot(latest_path)
        if loaded is not None:
            return loaded
    return None


def load_latest_synthetic_dataset_snapshot() -> pd.DataFrame | None:
    ensure_project_dirs()
    for latest_path in _candidate_latest_paths(SYNTHETIC_DATA_DIR, BUNDLED_SYNTHETIC_DATA_DIR):
        loaded = _load_validated_snapshot(latest_path)
        if loaded is not None:
            return loaded
    return None


def load_latest_dataset_snapshot() -> pd.DataFrame | None:
    ensure_project_dirs()

    # Uploaded user data should always win over synthetic seed data when both exist.
    latest_uploaded = load_latest_uploaded_dataset_snapshot()
    if latest_uploaded is not None:
        return latest_uploaded

    return load_latest_synthetic_dataset_snapshot()
