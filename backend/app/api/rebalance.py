"""Rebalancing router.

Provides endpoint for vehicle rebalancing suggestions.
"""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
import pandas as pd
from sqlmodel import Session

from ..core.predictor import predict_demand
from ..core.rebalancer import get_current_availability, get_rebalancing_suggestions
from ..core.runtime import compute_horizon_hours, load_model_context
from ..db.init_db import get_session
from ..db.models import RebalanceRequest, RebalanceResponse, RebalanceSuggestion

router = APIRouter()


@router.post("/", response_model=RebalanceResponse)
async def get_rebalance_suggestions(
    request: RebalanceRequest,
    session: Session = Depends(get_session)
) -> RebalanceResponse:
    """Get rebalancing suggestions based on predicted demand.

    This endpoint analyzes predicted demand across zones and suggests
    vehicle transfers to rebalance the fleet.

    Args:
        request: Rebalancing request parameters

    Returns:
        List of rebalancing suggestions with priorities
    """
    _, artifact, _, historical_data = load_model_context(session)
    history_end = historical_data["timestamp"].max()

    if request.timestamp:
        try:
            target_timestamp = datetime.fromisoformat(request.timestamp.replace("Z", "+00:00"))
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid timestamp format: {request.timestamp}",
            ) from exc
    else:
        target_timestamp = (history_end + pd.Timedelta(hours=1)).to_pydatetime()

    horizon_hours = compute_horizon_hours(history_end, pd.Timestamp(target_timestamp))
    forecast_frame = predict_demand(
        artifact=artifact,
        historical_data=historical_data,
        horizon_hours=horizon_hours,
        vehicle_types=[request.vehicle_type],
    )
    snapshot_timestamp = pd.Timestamp(target_timestamp).floor("h")
    forecast_snapshot = forecast_frame[forecast_frame["timestamp"].eq(snapshot_timestamp)].copy()

    if forecast_snapshot.empty:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No forecast snapshot was available for {snapshot_timestamp.isoformat()}.",
        )

    latest_availability = get_current_availability(historical_data)
    plan = get_rebalancing_suggestions(
        forecast_snapshot=forecast_snapshot,
        latest_availability=latest_availability,
    )
    transfer_rows = plan.get_transfers()

    if request.zone:
        transfer_rows = [
            row for row in transfer_rows
            if row["from_zone"] == request.zone or row["to_zone"] == request.zone
        ]

    suggestions = [
        RebalanceSuggestion(
            from_zone=row["from_zone"],
            to_zone=row["to_zone"],
            vehicle_type=row["vehicle_type"],
            count=int(row["suggested_units"]),
            priority=str(row["priority"]).lower(),
        )
        for row in transfer_rows
    ]

    return RebalanceResponse(
        suggestions=suggestions,
        timestamp=snapshot_timestamp.isoformat(),
    )


@router.post("/export")
async def export_rebalance_plan(
    request: RebalanceRequest,
    format: str = "csv",
    session: Session = Depends(get_session)
) -> dict:
    """Export rebalancing plan as CSV or JSON.

    Args:
        request: Rebalancing request parameters
        format: Export format (csv or json)

    Returns:
        Export data or download link
    """
    # Get suggestions first
    response = await get_rebalance_suggestions(request, session)

    if format == "csv":
        # Generate CSV content
        import csv
        import io

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["from_zone", "to_zone", "vehicle_type", "count", "priority"])
        for s in response.suggestions:
            writer.writerow([s.from_zone, s.to_zone, s.vehicle_type, s.count, s.priority])

        return {
            "format": "csv",
            "content": output.getvalue(),
            "filename": f"rebalance_plan_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv"
        }
    else:
        return {
            "format": "json",
            "content": response.model_dump_json(),
            "filename": f"rebalance_plan_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
        }
