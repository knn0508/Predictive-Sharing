"""Shared analytics builders for the full-stack operator frontend."""

from __future__ import annotations

from dataclasses import asdict
from typing import Iterable

import numpy as np
import pandas as pd

from src.config import MAP_CENTER, available_vehicle_types, iter_zone_names
from src.data.loader import (
    load_latest_dataset_snapshot,
    load_latest_synthetic_dataset_snapshot,
    load_latest_uploaded_dataset_snapshot,
)
from src.models.predictor import aggregate_daily_forecast, forecast_future_demand
from src.models.trainer import load_latest_model_artifact
from src.optimization.rebalancer import build_rebalancing_plan, latest_availability_snapshot
from src.utils.time_utils import format_timestamp
from src.visualization.dashboard import compute_dashboard_kpis
from src.visualization.insights import (
    build_allocation_insight_card,
    build_dashboard_insight_card,
    build_forecast_insight_card,
)
from src.visualization.maps import build_zone_status, format_zone_insight


FORECAST_COLUMNS = [
    "timestamp",
    "zone",
    "vehicle_type",
    "latitude",
    "longitude",
    "available_vehicles",
    "predicted_demand",
    "temperature",
    "precipitation",
    "wind_speed",
    "holiday_flag",
]


def empty_frame(columns: list[str] | None = None) -> pd.DataFrame:
    return pd.DataFrame(columns=columns or [])


def _split_csv_values(raw_value: str | None) -> list[str]:
    if not raw_value:
        return []
    return [value.strip() for value in raw_value.split(",") if value.strip()]


def _json_scalar(value: object) -> object:
    if value is None:
        return None
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    if isinstance(value, np.generic):
        return value.item()
    return value


def _serialize_frame(dataframe: pd.DataFrame) -> list[dict[str, object]]:
    if dataframe is None or dataframe.empty:
        return []

    serializable = dataframe.copy()
    for column in serializable.columns:
        if pd.api.types.is_datetime64_any_dtype(serializable[column]):
            serializable[column] = pd.to_datetime(serializable[column]).dt.strftime("%Y-%m-%dT%H:%M:%S")
        else:
            serializable[column] = serializable[column].map(_json_scalar)

    return serializable.to_dict(orient="records")


def filtered_frame(dataframe: pd.DataFrame | None, zones: list[str], vehicle_types: list[str]) -> pd.DataFrame:
    if dataframe is None:
        return empty_frame()
    if dataframe.empty:
        return dataframe.copy()
    return dataframe[dataframe["zone"].isin(zones) & dataframe["vehicle_type"].isin(vehicle_types)].copy()


def entity_frame(dataframe: pd.DataFrame | None, zone: str | None, vehicle_type: str | None) -> pd.DataFrame:
    if dataframe is None:
        return empty_frame()
    if dataframe.empty or not zone or not vehicle_type:
        return dataframe.copy()
    return dataframe[dataframe["zone"].eq(zone) & dataframe["vehicle_type"].eq(vehicle_type)].copy()


def build_holdout_daily_frame(artifact: dict | None, zone: str | None, vehicle_type: str | None) -> pd.DataFrame:
    if artifact is None:
        return empty_frame(["timestamp", "value", "series"])

    holdout = entity_frame(artifact.get("test_predictions"), zone, vehicle_type)
    if holdout.empty:
        return empty_frame(["timestamp", "value", "series"])

    holdout = holdout.copy()
    holdout["timestamp"] = pd.to_datetime(holdout["timestamp"]).dt.floor("D")
    actual_daily = holdout.groupby("timestamp", as_index=False)["actual_demand"].sum().rename(columns={"actual_demand": "value"})
    actual_daily["series"] = "Actual holdout"
    predicted_daily = holdout.groupby("timestamp", as_index=False)["predicted_demand"].sum().rename(columns={"predicted_demand": "value"})
    predicted_daily["series"] = "Predicted holdout"
    return pd.concat([actual_daily, predicted_daily], ignore_index=True).sort_values(["series", "timestamp"]).reset_index(drop=True)


def build_future_daily_frame(future_forecast: pd.DataFrame, zone: str | None, vehicle_type: str | None) -> pd.DataFrame:
    future_filtered = entity_frame(future_forecast, zone, vehicle_type)
    if future_filtered.empty:
        return empty_frame(["timestamp", "value", "series"])

    future_filtered = future_filtered.copy()
    future_filtered["timestamp"] = pd.to_datetime(future_filtered["timestamp"]).dt.floor("D")
    daily_future = future_filtered.groupby("timestamp", as_index=False)["predicted_demand"].sum().rename(columns={"predicted_demand": "value"})
    daily_future["series"] = "Daily future forecast"
    return daily_future.sort_values("timestamp").reset_index(drop=True)


def build_near_term_hourly_frame(
    dataset: pd.DataFrame | None,
    future_forecast: pd.DataFrame,
    zone: str | None,
    vehicle_type: str | None,
    near_term_hours: int,
) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []

    actual_history = entity_frame(dataset, zone, vehicle_type)
    if actual_history is not None and not actual_history.empty:
        recent_actual = actual_history.sort_values("timestamp").tail(24)[["timestamp", "trip_count"]].rename(columns={"trip_count": "value"})
        recent_actual["series"] = "Recent actual"
        frames.append(recent_actual)

    future_filtered = entity_frame(future_forecast, zone, vehicle_type)
    if future_filtered is not None and not future_filtered.empty:
        near_term_future = future_filtered.sort_values("timestamp").head(near_term_hours)[["timestamp", "predicted_demand"]].rename(columns={"predicted_demand": "value"})
        near_term_future["series"] = "Future forecast"
        frames.append(near_term_future)

    if not frames:
        return empty_frame(["timestamp", "value", "series"])

    return pd.concat(frames, ignore_index=True).sort_values(["series", "timestamp"]).reset_index(drop=True)


def build_hourly_profile_frame(artifact: dict | None, zone: str | None, vehicle_type: str | None) -> pd.DataFrame:
    if artifact is None:
        return empty_frame(["hour", "value", "series"])

    holdout = entity_frame(artifact.get("test_predictions"), zone, vehicle_type)
    if holdout.empty:
        return empty_frame(["hour", "value", "series"])

    holdout = holdout.copy()
    holdout["hour"] = pd.to_datetime(holdout["timestamp"]).dt.hour
    actual_profile = holdout.groupby("hour", as_index=False)["actual_demand"].mean().rename(columns={"actual_demand": "value"})
    actual_profile["series"] = "Average actual"
    predicted_profile = holdout.groupby("hour", as_index=False)["predicted_demand"].mean().rename(columns={"predicted_demand": "value"})
    predicted_profile["series"] = "Average predicted"
    return pd.concat([actual_profile, predicted_profile], ignore_index=True).sort_values(["series", "hour"]).reset_index(drop=True)


def _load_dataset_and_source() -> tuple[pd.DataFrame | None, str]:
    dataset = load_latest_dataset_snapshot()
    if dataset is None or dataset.empty:
        return None, "none"
    if load_latest_uploaded_dataset_snapshot() is not None:
        return dataset, "uploaded"
    if load_latest_synthetic_dataset_snapshot() is not None:
        return dataset, "synthetic"
    return dataset, "unknown"


def build_overview_payload(
    *,
    horizon_hours: int,
    zones: list[str] | None = None,
    vehicle_types: list[str] | None = None,
    forecast_zone: str | None = None,
    forecast_vehicle_type: str | None = None,
    near_term_hours: int = 24,
    heatmap_view: str = "predicted",
    heatmap_timestamp: str | None = None,
    allocation_timestamp: str | None = None,
) -> dict[str, object]:
    dataset, data_source = _load_dataset_and_source()
    model_load_result = load_latest_model_artifact()
    artifact = model_load_result.artifact
    status_messages = [model_load_result.message] if model_load_result.message else []

    if dataset is None or dataset.empty:
        return {
            "status": {
                "dataset_loaded": False,
                "model_loaded": artifact is not None,
                "data_source": data_source,
                "messages": status_messages,
            },
            "map_center": MAP_CENTER,
            "controls": {
                "zone_options": list(iter_zone_names()),
                "vehicle_options": list(available_vehicle_types()),
                "selected_zones": [],
                "selected_vehicle_types": [],
                "forecast_zone": None,
                "forecast_vehicle_type": None,
                "near_term_hours": near_term_hours,
                "heatmap_view": heatmap_view,
                "heatmap_timestamp": None,
                "heatmap_timestamp_options": [],
                "allocation_timestamp": None,
                "allocation_timestamp_options": [],
            },
            "heatmap": {"title": "Baku demand heatmap", "points": [], "table": [], "view": heatmap_view},
            "forecast": {"available": False, "insight": None, "daily_holdout_series": [], "daily_future_series": [], "near_term_hourly_series": [], "hourly_profile_series": []},
            "allocation": {"available": False, "summary": {"shortage_zones": 0, "surplus_zones": 0, "recommended_transfers": 0, "timestamp": None}, "insight": None, "balance_snapshot": [], "transfers": []},
            "metrics": {"available": artifact is not None, "message": "No dataset is available yet.", "summary": None, "benchmark_table": [], "feature_importance": []},
            "dashboard": {"available": False, "kpis": {}, "insight": None, "zone_demand": [], "vehicle_mix": [], "hourly_profile": [], "trend_overview": []},
        }

    zone_options = sorted(dataset["zone"].unique().tolist())
    vehicle_options = sorted(dataset["vehicle_type"].unique().tolist())
    selected_zones = [zone for zone in (zones or zone_options) if zone in zone_options] or zone_options
    selected_vehicle_types = [vehicle for vehicle in (vehicle_types or vehicle_options) if vehicle in vehicle_options] or vehicle_options

    forecast_focus_zone = forecast_zone if forecast_zone in selected_zones else selected_zones[0]
    forecast_focus_vehicle_type = forecast_vehicle_type if forecast_vehicle_type in selected_vehicle_types else selected_vehicle_types[0]
    selected_near_term_hours = max(1, min(int(near_term_hours), int(horizon_hours)))

    filtered_dataset_view = filtered_frame(dataset, selected_zones, selected_vehicle_types)
    latest_actuals = latest_availability_snapshot(filtered_dataset_view)

    future_forecast = (
        forecast_future_demand(artifact, dataset, horizon_hours=horizon_hours)
        if artifact is not None
        else empty_frame(FORECAST_COLUMNS)
    )

    if heatmap_view not in {"observed", "predicted"}:
        heatmap_view = "predicted"

    if heatmap_view == "observed" or artifact is None:
        heatmap_source = filtered_dataset_view.copy()
        if not heatmap_source.empty:
            heatmap_source["map_value"] = heatmap_source["trip_count"]
        effective_heatmap_view = "observed"
    else:
        holdout_source = artifact.get("test_predictions") if artifact else empty_frame(FORECAST_COLUMNS)
        predicted_source = pd.concat(
            [
                filtered_frame(holdout_source, selected_zones, selected_vehicle_types),
                filtered_frame(future_forecast, selected_zones, selected_vehicle_types),
            ],
            ignore_index=True,
        )
        heatmap_source = predicted_source.copy()
        if not heatmap_source.empty:
            heatmap_source["map_value"] = heatmap_source.get("predicted_demand", 0)
        effective_heatmap_view = "predicted"

    heatmap_timestamp_options = sorted(pd.to_datetime(heatmap_source["timestamp"]).unique().tolist()) if not heatmap_source.empty else []
    requested_heatmap_timestamp = pd.Timestamp(heatmap_timestamp) if heatmap_timestamp else None
    selected_heatmap_timestamp = (
        requested_heatmap_timestamp
        if requested_heatmap_timestamp in heatmap_timestamp_options
        else (heatmap_timestamp_options[-1] if heatmap_timestamp_options else None)
    )
    heatmap_slice = (
        heatmap_source[heatmap_source["timestamp"].eq(selected_heatmap_timestamp)].copy()
        if selected_heatmap_timestamp is not None
        else empty_frame(["zone", "vehicle_type", "latitude", "longitude", "map_value", "available_vehicles"])
    )

    heatmap_points: list[dict[str, object]] = []
    if not heatmap_slice.empty:
        for row in heatmap_slice.itertuples(index=False):
            status = build_zone_status(float(row.map_value), float(row.available_vehicles))
            units = int(status["delta_units"])
            if status["status"] == "Under-supplied":
                recommendation = f"Move {units} {str(row.vehicle_type)}{'s' if units != 1 else ''} to this zone"
            elif status["status"] == "Over-supplied":
                recommendation = f"Consider moving {units} vehicles from this zone"
            else:
                recommendation = "No action needed"

            heatmap_points.append(
                {
                    "zone": row.zone,
                    "vehicle_type": row.vehicle_type,
                    "latitude": float(row.latitude),
                    "longitude": float(row.longitude),
                    "demand_value": round(float(row.map_value), 2),
                    "available_vehicles": int(round(float(row.available_vehicles))),
                    "status": status["status"],
                    "delta_units": units,
                    "priority": status["priority"],
                    "recommendation": recommendation,
                    "insight": format_zone_insight(
                        zone=str(row.zone),
                        vehicle_type=str(row.vehicle_type),
                        predicted_demand=float(row.map_value),
                        available_vehicles=float(row.available_vehicles),
                        demand_label="Predicted Demand" if effective_heatmap_view == "predicted" else "Observed Demand",
                    ),
                }
            )

    daily_holdout_series = build_holdout_daily_frame(artifact, forecast_focus_zone, forecast_focus_vehicle_type)
    daily_future_series = build_future_daily_frame(future_forecast, forecast_focus_zone, forecast_focus_vehicle_type)
    near_term_hourly_series = build_near_term_hourly_frame(
        dataset,
        future_forecast,
        forecast_focus_zone,
        forecast_focus_vehicle_type,
        selected_near_term_hours,
    )
    hourly_profile_series = build_hourly_profile_frame(artifact, forecast_focus_zone, forecast_focus_vehicle_type)
    forecast_insight = (
        asdict(
            build_forecast_insight_card(
                zone=forecast_focus_zone,
                vehicle_type=forecast_focus_vehicle_type,
                daily_holdout_series=daily_holdout_series,
                daily_future_series=daily_future_series,
                near_term_hourly_series=near_term_hourly_series,
                hourly_profile_series=hourly_profile_series,
            )
        )
        if artifact is not None and forecast_focus_zone and forecast_focus_vehicle_type
        else None
    )

    allocation_timestamp_options = sorted(pd.to_datetime(future_forecast["timestamp"]).unique().tolist()) if not future_forecast.empty else []
    requested_allocation_timestamp = pd.Timestamp(allocation_timestamp) if allocation_timestamp else None
    selected_allocation_timestamp = (
        requested_allocation_timestamp
        if requested_allocation_timestamp in allocation_timestamp_options
        else (allocation_timestamp_options[0] if allocation_timestamp_options else None)
    )
    allocation_snapshot = (
        filtered_frame(future_forecast[future_forecast["timestamp"].eq(selected_allocation_timestamp)], selected_zones, selected_vehicle_types)
        if selected_allocation_timestamp is not None
        else empty_frame()
    )
    allocation_plan = build_rebalancing_plan(allocation_snapshot, latest_actuals)
    allocation_insight = (
        asdict(
            build_allocation_insight_card(
                merged_snapshot=allocation_plan.merged_snapshot,
                shortages=allocation_plan.shortages,
                surpluses=allocation_plan.surpluses,
                transfers=allocation_plan.transfers,
                snapshot_timestamp=selected_allocation_timestamp,
            )
        )
        if selected_allocation_timestamp is not None
        else None
    )

    dashboard_forecast = filtered_frame(future_forecast, selected_zones, selected_vehicle_types)
    dashboard_snapshot = (
        dashboard_forecast[dashboard_forecast["timestamp"].eq(dashboard_forecast["timestamp"].min())]
        if not dashboard_forecast.empty
        else empty_frame()
    )
    dashboard_plan = build_rebalancing_plan(dashboard_snapshot, latest_actuals)
    dashboard_kpis = compute_dashboard_kpis(dashboard_forecast, latest_actuals, dashboard_plan.shortages, dashboard_plan.surpluses)
    zone_demand_frame = dashboard_forecast.groupby(["zone", "vehicle_type"], as_index=False)["predicted_demand"].sum() if not dashboard_forecast.empty else empty_frame(["zone", "vehicle_type", "predicted_demand"])
    vehicle_mix_frame = dashboard_forecast.groupby("vehicle_type", as_index=False)["predicted_demand"].sum() if not dashboard_forecast.empty else empty_frame(["vehicle_type", "predicted_demand"])
    dashboard_hourly_profile = (
        dashboard_forecast.assign(
            hour=pd.to_datetime(dashboard_forecast["timestamp"]).dt.hour,
            series=dashboard_forecast["vehicle_type"].str.title(),
            value=dashboard_forecast["predicted_demand"],
        )
        .groupby(["hour", "series"], as_index=False)["value"]
        .mean()
        if not dashboard_forecast.empty
        else empty_frame(["hour", "series", "value"])
    )
    dashboard_insight = (
        asdict(
            build_dashboard_insight_card(
                forecast_frame=dashboard_forecast,
                zone_demand_frame=zone_demand_frame,
                vehicle_mix_frame=vehicle_mix_frame,
                kpis=dashboard_kpis,
                shortages=dashboard_plan.shortages,
                surpluses=dashboard_plan.surpluses,
                transfers=dashboard_plan.transfers,
            )
        )
        if artifact is not None and not dashboard_forecast.empty
        else None
    )

    metrics_summary = None
    benchmark_table: list[dict[str, object]] = []
    feature_importance = []
    metrics_message = "Train a model to unlock forecast, dashboard, and rebalancing analytics."
    if artifact is not None:
        metrics_summary = {
            "model_label": artifact.get("model_label"),
            "model_name": artifact.get("model_name"),
            "train_size": int(artifact.get("train_size", 0)),
            "test_size": int(artifact.get("test_size", 0)),
            "trained_at": _json_scalar(pd.Timestamp(artifact.get("trained_at"))) if artifact.get("trained_at") else None,
            "metrics": artifact.get("metrics", {}),
            "benchmark_metrics": artifact.get("benchmark_metrics", {}),
        }
        benchmark_table = [
            {"model": "Selected model", **artifact.get("metrics", {})},
            {"model": "Naive lag-1 baseline", **artifact.get("benchmark_metrics", {})},
        ]
        raw_feature_importance = artifact.get("feature_importance")
        if isinstance(raw_feature_importance, pd.DataFrame):
            feature_importance = _serialize_frame(raw_feature_importance)
        elif raw_feature_importance:
            feature_importance = raw_feature_importance
        metrics_message = "Model metrics are available for the latest trained artifact."

    return {
        "status": {
            "dataset_loaded": True,
            "model_loaded": artifact is not None,
            "data_source": data_source,
            "model_label": artifact.get("model_label") if artifact else None,
            "messages": status_messages,
            "forecast_horizon_hours": horizon_hours,
        },
        "map_center": MAP_CENTER,
        "controls": {
            "zone_options": zone_options,
            "vehicle_options": vehicle_options,
            "selected_zones": selected_zones,
            "selected_vehicle_types": selected_vehicle_types,
            "forecast_zone": forecast_focus_zone,
            "forecast_vehicle_type": forecast_focus_vehicle_type,
            "near_term_hours": selected_near_term_hours,
            "heatmap_view": effective_heatmap_view,
            "heatmap_timestamp": _json_scalar(selected_heatmap_timestamp),
            "heatmap_timestamp_options": [_json_scalar(timestamp) for timestamp in heatmap_timestamp_options],
            "allocation_timestamp": _json_scalar(selected_allocation_timestamp),
            "allocation_timestamp_options": [_json_scalar(timestamp) for timestamp in allocation_timestamp_options],
        },
        "heatmap": {
            "title": f"Baku demand heatmap | {'Predicted demand' if effective_heatmap_view == 'predicted' else 'Observed demand'} | {format_timestamp(selected_heatmap_timestamp)}",
            "view": effective_heatmap_view,
            "points": heatmap_points,
            "table": _serialize_frame(
                heatmap_slice[["zone", "vehicle_type", "map_value", "available_vehicles"]].rename(columns={"map_value": "demand_value"})
                if not heatmap_slice.empty
                else empty_frame(["zone", "vehicle_type", "demand_value", "available_vehicles"])
            ),
        },
        "forecast": {
            "available": artifact is not None,
            "insight": forecast_insight,
            "daily_holdout_series": _serialize_frame(daily_holdout_series),
            "daily_future_series": _serialize_frame(daily_future_series),
            "near_term_hourly_series": _serialize_frame(near_term_hourly_series),
            "hourly_profile_series": _serialize_frame(hourly_profile_series),
        },
        "allocation": {
            "available": artifact is not None,
            "summary": {
                "shortage_zones": int(len(allocation_plan.shortages)),
                "surplus_zones": int(len(allocation_plan.surpluses)),
                "recommended_transfers": int(len(allocation_plan.transfers)),
                "timestamp": _json_scalar(selected_allocation_timestamp),
            },
            "insight": allocation_insight,
            "balance_snapshot": _serialize_frame(allocation_plan.merged_snapshot),
            "transfers": _serialize_frame(allocation_plan.transfers),
        },
        "metrics": {
            "available": artifact is not None,
            "message": metrics_message,
            "summary": metrics_summary,
            "benchmark_table": benchmark_table,
            "feature_importance": feature_importance,
        },
        "dashboard": {
            "available": artifact is not None,
            "kpis": dashboard_kpis,
            "insight": dashboard_insight,
            "zone_demand": _serialize_frame(zone_demand_frame),
            "vehicle_mix": _serialize_frame(vehicle_mix_frame),
            "hourly_profile": _serialize_frame(dashboard_hourly_profile),
            "trend_overview": _serialize_frame(near_term_hourly_series),
        },
    }
