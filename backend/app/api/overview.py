"""Overview router exposing Streamlit-equivalent analytics for the React frontend."""

from __future__ import annotations

from fastapi import APIRouter, Query

from ..core.overview import build_overview_payload

router = APIRouter()


@router.get("/")
async def get_overview(
    horizon_hours: int = Query(default=72, ge=24, le=168),
    zones: str | None = None,
    vehicle_types: str | None = None,
    forecast_zone: str | None = None,
    forecast_vehicle_type: str | None = None,
    near_term_hours: int = Query(default=24, ge=12, le=72),
    heatmap_view: str = Query(default="predicted"),
    heatmap_timestamp: str | None = None,
    allocation_timestamp: str | None = None,
) -> dict[str, object]:
    return build_overview_payload(
        horizon_hours=horizon_hours,
        zones=[value.strip() for value in zones.split(",") if value.strip()] if zones else None,
        vehicle_types=[value.strip() for value in vehicle_types.split(",") if value.strip()] if vehicle_types else None,
        forecast_zone=forecast_zone,
        forecast_vehicle_type=forecast_vehicle_type,
        near_term_hours=near_term_hours,
        heatmap_view=heatmap_view,
        heatmap_timestamp=heatmap_timestamp,
        allocation_timestamp=allocation_timestamp,
    )
