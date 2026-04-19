"""Experiment tracking router.

Provides endpoints for managing and viewing training experiments.
"""

import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from ..db.init_db import get_session
from ..db.models import Experiment, ExperimentCreate, ExperimentRead

router = APIRouter()


@router.post("/", response_model=ExperimentRead, status_code=status.HTTP_201_CREATED)
async def create_experiment(
    experiment: ExperimentCreate,
    session: Session = Depends(get_session)
) -> Experiment:
    """Create a new experiment record.

    This is typically called internally during model training,
    but can also be used to log external experiment results.
    """
    db_experiment = Experiment(
        model_id=experiment.model_id,
        dataset_id=experiment.dataset_id,
        params_json=experiment.params_json,
        metrics_json=experiment.metrics_json
    )
    session.add(db_experiment)
    session.commit()
    session.refresh(db_experiment)
    return db_experiment


@router.get("/", response_model=list[ExperimentRead])
async def list_experiments(
    model_id: Optional[int] = None,
    dataset_id: Optional[int] = None,
    limit: int = 50,
    session: Session = Depends(get_session)
) -> list[Experiment]:
    """List experiments with optional filtering.

    Args:
        model_id: Filter by model ID
        dataset_id: Filter by dataset ID
        limit: Maximum number of experiments to return
    """
    statement = select(Experiment)

    if model_id:
        statement = statement.where(Experiment.model_id == model_id)
    if dataset_id:
        statement = statement.where(Experiment.dataset_id == dataset_id)

    statement = statement.order_by(Experiment.run_at.desc()).limit(limit)
    experiments = session.exec(statement).all()
    return list(experiments)


@router.get("/{experiment_id}", response_model=ExperimentRead)
async def get_experiment(
    experiment_id: int,
    session: Session = Depends(get_session)
) -> Experiment:
    """Get details of a specific experiment."""
    experiment = session.get(Experiment, experiment_id)
    if not experiment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Experiment {experiment_id} not found"
        )
    return experiment


@router.get("/{experiment_id}/details")
async def get_experiment_details(
    experiment_id: int,
    session: Session = Depends(get_session)
) -> dict:
    """Get detailed experiment info including parsed parameters and metrics."""
    experiment = session.get(Experiment, experiment_id)
    if not experiment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Experiment {experiment_id} not found"
        )

    try:
        params = json.loads(experiment.params_json)
    except json.JSONDecodeError:
        params = {"raw": experiment.params_json}

    try:
        metrics = json.loads(experiment.metrics_json)
    except json.JSONDecodeError:
        metrics = {"raw": experiment.metrics_json}

    return {
        "id": experiment.id,
        "model_id": experiment.model_id,
        "dataset_id": experiment.dataset_id,
        "run_at": experiment.run_at.isoformat(),
        "parameters": params,
        "metrics": metrics
    }


@router.delete("/{experiment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_experiment(
    experiment_id: int,
    session: Session = Depends(get_session)
) -> None:
    """Delete an experiment record."""
    experiment = session.get(Experiment, experiment_id)
    if not experiment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Experiment {experiment_id} not found"
        )

    session.delete(experiment)
    session.commit()