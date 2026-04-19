"""Runtime helpers for resolving backend model and dataset context."""

from __future__ import annotations

from math import ceil
from pathlib import Path

import pandas as pd
from fastapi import HTTPException, status
from sqlmodel import Session, select

from ..db.models import Dataset, Experiment, ModelMeta
from .data_loader import load_dataset_from_path
from .trainer import get_latest_model, load_model_artifact_from_path


def get_model_record(session: Session, model_id: int | None = None) -> ModelMeta:
    """Return the requested model metadata record, or the latest one."""
    if model_id is not None:
        model = session.get(ModelMeta, model_id)
        if model is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Model {model_id} not found.",
            )
        return model

    statement = select(ModelMeta).order_by(ModelMeta.trained_at.desc())
    model = session.exec(statement).first()
    if model is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No trained model metadata is available yet. Train a model first.",
        )
    return model


def get_model_artifact(model: ModelMeta, allow_latest_fallback: bool = True) -> dict:
    """Load the persisted artifact for a model metadata record."""
    if model.version:
        candidate = Path(model.version)
        if not candidate.is_absolute():
            candidate = Path("models") / model.version
        artifact = load_model_artifact_from_path(candidate)
        if artifact is not None:
            return artifact

    if allow_latest_fallback:
        latest_artifact = get_latest_model()
        if latest_artifact is not None:
            return latest_artifact

    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="The persisted model artifact for this model could not be loaded. Retrain the model in the current environment.",
    )


def get_dataset_record_for_model(session: Session, model: ModelMeta) -> Dataset:
    """Resolve the dataset that most recently produced the given model."""
    statement = (
        select(Experiment)
        .where(Experiment.model_id == model.id)
        .order_by(Experiment.run_at.desc())
    )
    experiment = session.exec(statement).first()

    dataset = session.get(Dataset, experiment.dataset_id) if experiment and experiment.dataset_id else None
    if dataset is not None:
        return dataset

    fallback_statement = select(Dataset).order_by(Dataset.uploaded_at.desc())
    dataset = session.exec(fallback_statement).first()
    if dataset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No dataset metadata is available yet. Upload a dataset first.",
        )
    return dataset


def load_dataset_frame(dataset: Dataset) -> pd.DataFrame:
    """Load and validate the dataframe behind a dataset record."""
    validation = load_dataset_from_path(dataset.source_path, dataset.filename)
    if validation.errors:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=" ".join(validation.errors),
        )
    return validation.data


def load_model_context(
    session: Session,
    model_id: int | None = None,
) -> tuple[ModelMeta, dict, Dataset, pd.DataFrame]:
    """Resolve model metadata, artifact, dataset record, and dataframe together."""
    model = get_model_record(session, model_id=model_id)
    artifact = get_model_artifact(model, allow_latest_fallback=model_id is None)
    dataset = get_dataset_record_for_model(session, model)
    dataframe = load_dataset_frame(dataset)
    return model, artifact, dataset, dataframe


def compute_horizon_hours(history_end: pd.Timestamp, target_timestamp: pd.Timestamp) -> int:
    """Convert a target timestamp into a recursive forecast horizon."""
    history_edge = pd.Timestamp(history_end).floor("h")
    target = pd.Timestamp(target_timestamp).floor("h")
    if target <= history_edge:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Target timestamp must be after the latest history point ({history_edge.isoformat()}).",
        )
    return max(1, int(ceil((target - history_edge) / pd.Timedelta(hours=1))))
