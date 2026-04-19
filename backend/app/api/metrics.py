"""Metrics router.

Provides endpoints for retrieving model performance metrics.
"""

import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from ..db.init_db import get_session
from ..db.models import ModelMeta, Experiment

router = APIRouter()


@router.get("/")
async def get_metrics(
    model_id: Optional[int] = None,
    session: Session = Depends(get_session)
) -> dict:
    """Get model performance metrics.

    Args:
        model_id: Optional specific model ID. Defaults to latest.

    Returns:
        Dictionary with metrics (MAE, RMSE, MAPE, R2, etc.)
    """
    # Get the model
    if model_id:
        model = session.get(ModelMeta, model_id)
        if not model:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Model {model_id} not found"
            )
    else:
        # Get latest model
        statement = select(ModelMeta).order_by(ModelMeta.trained_at.desc())
        model = session.exec(statement).first()
        if not model:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No models found. Train a model first."
            )

    # Parse metrics JSON
    try:
        metrics = json.loads(model.metrics_json)
    except json.JSONDecodeError:
        metrics = {"raw": model.metrics_json}

    return {
        "model_id": model.id,
        "model_name": model.name,
        "version": model.version,
        "trained_at": model.trained_at.isoformat(),
        "metrics": metrics
    }


@router.get("/history")
async def get_metrics_history(
    limit: int = 10,
    session: Session = Depends(get_session)
) -> list[dict]:
    """Get historical metrics across all models.

    Args:
        limit: Maximum number of records to return

    Returns:
        List of metrics records ordered by training date
    """
    statement = select(ModelMeta).order_by(ModelMeta.trained_at.desc()).limit(limit)
    models = session.exec(statement).all()

    history = []
    for model in models:
        try:
            metrics = json.loads(model.metrics_json)
        except json.JSONDecodeError:
            metrics = {"raw": model.metrics_json}

        history.append({
            "model_id": model.id,
            "model_name": model.name,
            "version": model.version,
            "trained_at": model.trained_at.isoformat(),
            "metrics": metrics
        })

    return history


@router.get("/compare")
async def compare_models(
    model_ids: str,  # Comma-separated list of model IDs
    session: Session = Depends(get_session)
) -> dict:
    """Compare metrics across multiple models.

    Args:
        model_ids: Comma-separated list of model IDs to compare

    Returns:
        Side-by-side comparison of model metrics
    """
    ids = [int(id.strip()) for id in model_ids.split(",")]
    models = []

    for mid in ids:
        model = session.get(ModelMeta, mid)
        if not model:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Model {mid} not found"
            )
        try:
            metrics = json.loads(model.metrics_json)
        except json.JSONDecodeError:
            metrics = {"raw": model.metrics_json}
        models.append({
            "model_id": model.id,
            "model_name": model.name,
            "version": model.version,
            "trained_at": model.trained_at.isoformat(),
            "metrics": metrics
        })

    return {
        "models": models,
        "comparison": "side_by_side"
    }