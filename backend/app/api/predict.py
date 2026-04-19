"""Prediction router.

Provides endpoint for demand forecasting predictions.
"""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from ..core.predictor import predict_single as predict_single_demand
from ..core.runtime import load_model_context
from ..db.init_db import get_session
from ..db.models import PredictRequest, PredictResponse

router = APIRouter()


@router.post("/", response_model=PredictResponse)
async def predict_demand(
    request: PredictRequest,
    model_id: Optional[int] = None,
    session: Session = Depends(get_session)
) -> PredictResponse:
    """Predict demand for a specific zone and time.

    Args:
        request: Prediction parameters (zone, timestamp, vehicle_type)
        model_id: Optional specific model to use (defaults to latest)

    Returns:
        Prediction with confidence interval
    """
    _, artifact, _, historical_data = load_model_context(session, model_id=model_id)

    try:
        ts = datetime.fromisoformat(request.timestamp.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid timestamp format: {request.timestamp}"
        ) from exc

    prediction = predict_single_demand(
        artifact=artifact,
        historical_data=historical_data,
        zone=request.zone,
        timestamp=ts,
        vehicle_type=request.vehicle_type,
    )
    if prediction.get("predicted_demand") is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(prediction.get("error", "Prediction could not be generated.")),
        )

    return PredictResponse(
        zone=prediction["zone"],
        timestamp=prediction["timestamp"],
        vehicle_type=prediction["vehicle_type"],
        predicted_demand=float(prediction["predicted_demand"]),
        confidence_interval=None,
    )


@router.post("/batch", response_model=list[PredictResponse])
async def predict_batch(
    requests: list[PredictRequest],
    model_id: Optional[int] = None,
    session: Session = Depends(get_session)
) -> list[PredictResponse]:
    """Predict demand for multiple zone/time combinations.

    Args:
        requests: List of prediction requests
        model_id: Optional specific model to use

    Returns:
        List of predictions
    """
    predictions = []
    for req in requests:
        pred = await predict_demand(req, model_id, session)
        predictions.append(pred)
    return predictions
