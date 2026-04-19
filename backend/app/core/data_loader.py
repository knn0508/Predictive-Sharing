"""Data loader adapter.

Wraps src/data/loader.py for use in the FastAPI backend.
"""

from io import BytesIO
from pathlib import Path
from typing import BinaryIO, Optional

import pandas as pd

from src.data.loader import (
    load_csv_dataset,
    persist_dataset_snapshot,
    load_latest_dataset_snapshot,
    load_latest_uploaded_dataset_snapshot,
    load_latest_synthetic_dataset_snapshot,
)
from src.data.validator import ValidationResult, validate_and_prepare_dataset


def validate_upload(file_content: bytes, filename: str) -> ValidationResult:
    """Validate an uploaded dataset from raw upload bytes.

    Args:
        file_content: Raw bytes of the uploaded file
        filename: Original filename for naming

    Returns:
        ValidationResult with validated dataframe or errors
    """
    suffix = Path(filename).suffix.lower()
    buffer = BytesIO(file_content)
    if suffix == ".csv":
        return load_csv_dataset(buffer, dataset_name=filename)
    if suffix in {".xlsx", ".xls"}:
        try:
            dataframe = pd.read_excel(buffer)
        except Exception as exc:
            return ValidationResult(
                data=pd.DataFrame(),
                warnings=[],
                errors=[f"Failed to read `{filename}`: {exc}"],
            )
        return validate_and_prepare_dataset(dataframe, dataset_name=filename)
    return ValidationResult(
        data=pd.DataFrame(),
        warnings=[],
        errors=[f"Unsupported dataset format `{suffix}` for `{filename}`."],
    )


def load_dataset_from_path(path: str | Path, dataset_name: str | None = None) -> ValidationResult:
    """Load and validate a dataset from disk.

    Supports CSV and Excel uploads, then normalizes the result into the
    project modeling schema so backend routes can safely reuse the same
    data pipeline as the Streamlit app.
    """
    dataset_path = Path(path)
    suffix = dataset_path.suffix.lower()
    resolved_name = dataset_name or dataset_path.name

    if suffix == ".csv":
        return load_csv_dataset(dataset_path, dataset_name=resolved_name)

    if suffix in {".xlsx", ".xls"}:
        try:
            dataframe = pd.read_excel(dataset_path)
        except Exception as exc:
            return ValidationResult(
                data=pd.DataFrame(),
                warnings=[],
                errors=[f"Failed to read `{resolved_name}`: {exc}"],
            )
        return validate_and_prepare_dataset(dataframe, dataset_name=resolved_name)

    return ValidationResult(
        data=pd.DataFrame(),
        warnings=[],
        errors=[f"Unsupported dataset format `{suffix}` for `{resolved_name}`."],
    )


def save_dataset(dataframe: pd.DataFrame, name: str, synthetic: bool = False) -> Path:
    """Save a validated dataset to disk.

    Args:
        dataframe: The validated DataFrame
        name: Name for the dataset
        synthetic: Whether this is synthetic data

    Returns:
        Path where the dataset was saved
    """
    return persist_dataset_snapshot(dataframe, name, synthetic=synthetic)


def get_latest_dataset() -> Optional[pd.DataFrame]:
    """Get the latest dataset (uploaded or synthetic).

    Returns:
        DataFrame if available, None otherwise
    """
    return load_latest_dataset_snapshot()


def get_latest_uploaded() -> Optional[pd.DataFrame]:
    """Get the latest uploaded dataset.

    Returns:
        DataFrame if available, None otherwise
    """
    return load_latest_uploaded_dataset_snapshot()


def get_latest_synthetic() -> Optional[pd.DataFrame]:
    """Get the latest synthetic dataset.

    Returns:
        DataFrame if available, None otherwise
    """
    return load_latest_synthetic_dataset_snapshot()
