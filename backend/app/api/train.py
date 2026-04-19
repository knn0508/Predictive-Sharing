"""Model training router.

Provides endpoint for training forecasting models.
"""

import json
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from ..api.websocket import (
    broadcast_training_complete,
    broadcast_training_error,
    broadcast_training_progress,
    broadcast_training_started,
)
from ..core.data_loader import load_dataset_from_path
from ..core.trainer import train_model as run_training
from ..db.init_db import get_session
from ..db.models import Dataset, Experiment, ModelMeta, ModelMetaRead
from src.models.registry import default_model_key

router = APIRouter()


@router.post("/", response_model=ModelMetaRead, status_code=status.HTTP_201_CREATED)
async def train_model(
    dataset_id: int,
    model_name: str = default_model_key(),
    hyperparams: Optional[str] = None,  # JSON string of hyperparameters
    session: Session = Depends(get_session)
) -> ModelMeta:
    """Train a forecasting model on the specified dataset.

    This is a synchronous endpoint for now. For longer training jobs,
    consider implementing async background tasks with WebSocket updates.

    Args:
        dataset_id: ID of the dataset to train on
        model_name: Name for the model
        hyperparams: Optional JSON string with hyperparameters

    Returns:
        Model metadata with training metrics
    """
    # Verify dataset exists
    dataset = session.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset {dataset_id} not found"
        )

    try:
        params_dict = json.loads(hyperparams) if hyperparams else {}
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid hyperparams JSON: {exc}",
        ) from exc

    test_fraction = float(params_dict.get("test_fraction", 0.2))
    job_id = f"train-{dataset_id}-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
    await broadcast_training_started(job_id, model_name, dataset_id)

    try:
        await broadcast_training_progress(job_id, 15, "Loading and validating dataset")
        validation = load_dataset_from_path(dataset.source_path, dataset.filename)
        if validation.errors:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=" ".join(validation.errors),
            )

        await broadcast_training_progress(job_id, 60, f"Training {model_name} model")
        training_result = run_training(
            dataframe=validation.data,
            model_name=model_name,
            test_fraction=test_fraction,
        )

        metrics_payload = {
            "metrics": training_result.metrics,
            "train_metrics": training_result.train_metrics,
            "benchmark_metrics": training_result.benchmark_metrics,
            "engineered_rows": training_result.engineered_rows,
            "train_size": training_result.train_size,
            "test_size": training_result.test_size,
            "trained_at": training_result.trained_at,
            "model_label": training_result.model_label,
        }

        model_meta = ModelMeta(
            name=training_result.model_name,
            version=training_result.artifact_path.name,
            metrics_json=json.dumps(metrics_payload),
        )
        session.add(model_meta)
        session.commit()
        session.refresh(model_meta)

        experiment = Experiment(
            model_id=model_meta.id,
            dataset_id=dataset_id,
            params_json=json.dumps(
                {
                    **params_dict,
                    "test_fraction": test_fraction,
                    "dataset_name": dataset.name,
                    "artifact_path": str(training_result.artifact_path),
                }
            ),
            metrics_json=json.dumps(metrics_payload),
        )
        session.add(experiment)
        session.commit()

        await broadcast_training_progress(job_id, 95, "Persisting training metadata")
        await broadcast_training_complete(job_id, metrics_payload)
        return model_meta
    except HTTPException as exc:
        await broadcast_training_error(job_id, exc.detail)
        raise
    except ValueError as exc:
        await broadcast_training_error(job_id, str(exc))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        await broadcast_training_error(job_id, str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Training failed: {exc}",
        ) from exc


@router.get("/", response_model=list[ModelMetaRead])
async def list_models(
    session: Session = Depends(get_session)
) -> list[ModelMeta]:
    """List all trained models."""
    statement = select(ModelMeta).order_by(ModelMeta.trained_at.desc())
    models = session.exec(statement).all()
    return list(models)


@router.get("/{model_id}", response_model=ModelMetaRead)
async def get_model(
    model_id: int,
    session: Session = Depends(get_session)
) -> ModelMeta:
    """Get a specific model by ID."""
    model = session.get(ModelMeta, model_id)
    if not model:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Model {model_id} not found"
        )
    return model
