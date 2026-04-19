"""Predictor adapter.

Wraps src/models/predictor.py for use in the FastAPI backend.
"""

from datetime import datetime
from math import ceil
from typing import Optional

import pandas as pd

from src.models.predictor import forecast_future_demand, aggregate_daily_forecast


def predict_demand(
    artifact: dict,
    historical_data: pd.DataFrame,
    horizon_hours: int = 24,
    zones: Optional[list[str]] = None,
    vehicle_types: Optional[list[str]] = None,
    start_timestamp: Optional[datetime] = None,
) -> pd.DataFrame:
    """Generate demand forecasts for the specified horizon.

    Args:
        artifact: Trained model artifact
        historical_data: Historical trip data
        horizon_hours: Number of hours to forecast
        zones: Optional list of zones to forecast
        vehicle_types: Optional list of vehicle types
        start_timestamp: Optional start time for forecast

    Returns:
        DataFrame with predictions
    """
    ts = None
    if start_timestamp:
        ts = pd.Timestamp(start_timestamp)

    return forecast_future_demand(
        artifact=artifact,
        historical_data=historical_data,
        horizon_hours=horizon_hours,
        zones=zones,
        vehicle_types=vehicle_types,
        start_timestamp=ts,
    )


def predict_single(
    artifact: dict,
    historical_data: pd.DataFrame,
    zone: str,
    timestamp: datetime,
    vehicle_type: str = "scooter",
) -> dict:
    """Predict demand for a single zone and time.

    Args:
        artifact: Trained model artifact
        historical_data: Historical trip data
        zone: Zone to predict for
        timestamp: Time to predict for
        vehicle_type: Type of vehicle (scooter or bike)

    Returns:
        Dictionary with prediction details
    """
    if historical_data.empty:
        return {
            "zone": zone,
            "timestamp": timestamp.isoformat(),
            "vehicle_type": vehicle_type,
            "predicted_demand": None,
            "error": "Historical data is not available for prediction.",
        }

    history_end = pd.Timestamp(historical_data["timestamp"].max()).floor("h")
    target_timestamp = pd.Timestamp(timestamp).floor("h")
    if target_timestamp <= history_end:
        return {
            "zone": zone,
            "timestamp": target_timestamp.isoformat(),
            "vehicle_type": vehicle_type,
            "predicted_demand": None,
            "error": f"Prediction timestamp must be after the latest history point ({history_end.isoformat()}).",
        }

    horizon_hours = max(1, int(ceil((target_timestamp - history_end) / pd.Timedelta(hours=1))))
    forecast = forecast_future_demand(
        artifact=artifact,
        historical_data=historical_data,
        horizon_hours=horizon_hours,
        zones=[zone],
        vehicle_types=[vehicle_type],
    )
    forecast = forecast[forecast["timestamp"].eq(target_timestamp)].reset_index(drop=True)

    if forecast.empty:
        return {
            "zone": zone,
            "timestamp": target_timestamp.isoformat(),
            "vehicle_type": vehicle_type,
            "predicted_demand": None,
            "error": "No prediction available for this zone/vehicle combination",
        }

    row = forecast.iloc[0]
    return {
        "zone": zone,
        "timestamp": target_timestamp.isoformat(),
        "vehicle_type": vehicle_type,
        "predicted_demand": float(row["predicted_demand"]),
        "available_vehicles": float(row.get("available_vehicles", 0)),
        "temperature": float(row.get("temperature", 0)),
        "precipitation": float(row.get("precipitation", 0)),
    }


def predict_aggregated(
    artifact: dict,
    historical_data: pd.DataFrame,
    horizon_hours: int = 24,
    zones: Optional[list[str]] = None,
    vehicle_types: Optional[list[str]] = None,
    aggregate: str = "hourly",
) -> pd.DataFrame:
    """Generate aggregated demand forecasts.

    Args:
        artifact: Trained model artifact
        historical_data: Historical trip data
        horizon_hours: Number of hours to forecast
        zones: Optional list of zones
        vehicle_types: Optional list of vehicle types
        aggregate: Aggregation level ('hourly' or 'daily')

    Returns:
        DataFrame with aggregated predictions
    """
    forecast = predict_demand(
        artifact=artifact,
        historical_data=historical_data,
        horizon_hours=horizon_hours,
        zones=zones,
        vehicle_types=vehicle_types,
    )

    if aggregate == "daily":
        return aggregate_daily_forecast(forecast)

    return forecast
