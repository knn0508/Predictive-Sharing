from __future__ import annotations

from typing import Iterable

import numpy as np
import pandas as pd

from src.data.schema import MODEL_FEATURE_COLUMNS
from src.utils.time_utils import future_hour_range, holiday_flag_series


def _build_weather_lookup(dataframe: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    weather_frame = dataframe.copy()
    weather_frame["month"] = weather_frame["timestamp"].dt.month
    weather_frame["hour"] = weather_frame["timestamp"].dt.hour
    grouped = weather_frame.groupby(["month", "hour"])[["temperature", "precipitation", "wind_speed"]].median()
    fallback = weather_frame[["temperature", "precipitation", "wind_speed"]].median()
    return grouped, fallback


def _build_availability_lookup(dataframe: pd.DataFrame) -> pd.Series:
    availability_frame = dataframe.copy()
    availability_frame["hour"] = availability_frame["timestamp"].dt.hour
    return availability_frame.groupby(["zone", "vehicle_type", "hour"])["available_vehicles"].median()


def forecast_future_demand(
    artifact: dict,
    historical_data: pd.DataFrame,
    horizon_hours: int,
    zones: Iterable[str] | None = None,
    vehicle_types: Iterable[str] | None = None,
    start_timestamp: pd.Timestamp | None = None,
) -> pd.DataFrame:
    if historical_data.empty:
        return pd.DataFrame()

    pipeline = artifact["pipeline"]
    history = historical_data.sort_values(["zone", "vehicle_type", "timestamp"]).reset_index(drop=True).copy()

    selected_zones = list(zones) if zones else sorted(history["zone"].unique().tolist())
    selected_vehicle_types = list(vehicle_types) if vehicle_types else sorted(history["vehicle_type"].unique().tolist())
    weather_lookup, weather_fallback = _build_weather_lookup(history)
    availability_lookup = _build_availability_lookup(history)

    latest_rows = (
        history.sort_values("timestamp")
        .groupby(["zone", "vehicle_type"], as_index=False)
        .tail(1)
        .set_index(["zone", "vehicle_type"])
    )

    demand_history = {
        key: values["trip_count"].tolist()
        for key, values in history.groupby(["zone", "vehicle_type"], sort=False)
    }

    forecast_rows: list[dict[str, float | int | str | pd.Timestamp]] = []
    last_timestamp = start_timestamp or history["timestamp"].max()

    for timestamp in future_hour_range(last_timestamp, horizon_hours):
        holiday_flag = int(holiday_flag_series(pd.Series([timestamp])).iloc[0])
        weather_key = (timestamp.month, timestamp.hour)
        weather_row = weather_lookup.loc[weather_key] if weather_key in weather_lookup.index else weather_fallback

        for zone in selected_zones:
            for vehicle_type in selected_vehicle_types:
                entity_key = (zone, vehicle_type)
                if entity_key not in latest_rows.index or entity_key not in demand_history:
                    continue

                entity_history = demand_history[entity_key]
                latest_row = latest_rows.loc[entity_key]
                rolling_window_3 = entity_history[-3:] if len(entity_history) >= 3 else entity_history
                rolling_window_24 = entity_history[-24:] if len(entity_history) >= 24 else entity_history
                assumed_availability = availability_lookup.get((zone, vehicle_type, timestamp.hour), latest_row["available_vehicles"])

                feature_row = {
                    "timestamp": timestamp,
                    "zone": zone,
                    "vehicle_type": vehicle_type,
                    "latitude": latest_row["latitude"],
                    "longitude": latest_row["longitude"],
                    "hour": timestamp.hour,
                    "day_of_week": timestamp.dayofweek,
                    "is_weekend": int(timestamp.dayofweek >= 5),
                    "day": timestamp.day,
                    "month": timestamp.month,
                    "holiday_flag": holiday_flag,
                    "lag_1": float(entity_history[-1]),
                    "lag_24": float(entity_history[-24] if len(entity_history) >= 24 else entity_history[-1]),
                    "rolling_mean_3": float(np.mean(rolling_window_3)),
                    "rolling_mean_24": float(np.mean(rolling_window_24)),
                    "available_vehicles": float(assumed_availability),
                    "temperature": float(weather_row["temperature"]),
                    "precipitation": float(weather_row["precipitation"]),
                    "wind_speed": float(weather_row["wind_speed"]),
                    "transit_score": float(latest_row["transit_score"]),
                    "business_score": float(latest_row["business_score"]),
                    "leisure_score": float(latest_row["leisure_score"]),
                    "university_score": float(latest_row["university_score"]),
                }
                feature_row["demand_trend_24"] = feature_row["rolling_mean_3"] - feature_row["rolling_mean_24"]

                feature_frame = pd.DataFrame([feature_row])[MODEL_FEATURE_COLUMNS]
                predicted_demand = float(np.clip(pipeline.predict(feature_frame)[0], a_min=0, a_max=None))
                entity_history.append(predicted_demand)

                forecast_rows.append(
                    {
                        "timestamp": timestamp,
                        "zone": zone,
                        "vehicle_type": vehicle_type,
                        "latitude": latest_row["latitude"],
                        "longitude": latest_row["longitude"],
                        "available_vehicles": float(assumed_availability),
                        "predicted_demand": predicted_demand,
                        "temperature": float(weather_row["temperature"]),
                        "precipitation": float(weather_row["precipitation"]),
                        "wind_speed": float(weather_row["wind_speed"]),
                        "holiday_flag": holiday_flag,
                    }
                )

    return pd.DataFrame(forecast_rows)


def aggregate_daily_forecast(forecast_frame: pd.DataFrame) -> pd.DataFrame:
    if forecast_frame.empty:
        return pd.DataFrame()

    daily_forecast = forecast_frame.copy()
    daily_forecast["date"] = pd.to_datetime(daily_forecast["timestamp"]).dt.floor("d")
    aggregated = (
        daily_forecast.groupby(["date", "zone", "vehicle_type"], as_index=False)[["predicted_demand", "available_vehicles"]]
        .sum()
        .rename(columns={"date": "timestamp"})
    )
    return aggregated
