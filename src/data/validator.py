from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from src.config import BAKU_ZONES, NUMERIC_DEFAULTS, available_vehicle_types, canonicalize_zone_name, zone_attribute_map
from src.data.schema import DEFAULT_SCHEMA
from src.utils.time_utils import holiday_flag_series, prepare_timestamp_series


@dataclass
class ValidationResult:
    data: pd.DataFrame
    warnings: list[str]
    errors: list[str]


def _normalize_column_name(column_name: str) -> str:
    normalized = str(column_name).strip().lower().replace(" ", "_").replace("-", "_")
    normalized = normalized.replace("__", "_")
    return DEFAULT_SCHEMA.accepted_aliases.get(normalized, normalized)


def normalize_columns(dataframe: pd.DataFrame) -> pd.DataFrame:
    renamed = dataframe.copy()
    renamed.columns = [_normalize_column_name(column) for column in renamed.columns]
    renamed = renamed.loc[:, ~renamed.columns.duplicated()]
    return renamed


def _nearest_baku_zone(latitude: float, longitude: float) -> str:
    def squared_distance(zone_lat: float, zone_lon: float) -> float:
        return (latitude - zone_lat) ** 2 + (longitude - zone_lon) ** 2

    nearest = min(BAKU_ZONES, key=lambda zone: squared_distance(zone.latitude, zone.longitude))
    return nearest.zone


def _standardize_vehicle_type(value: Any) -> str:
    clean_value = str(value).strip().lower()
    if "bike" in clean_value or clean_value == "bicycle":
        return "bike"
    return "scooter"


def _capacity_series(dataframe: pd.DataFrame) -> pd.Series:
    scooter_capacity = dataframe["zone"].map(zone_attribute_map("base_capacity_scooter")).fillna(36)
    bike_capacity = dataframe["zone"].map(zone_attribute_map("base_capacity_bike")).fillna(22)
    return np.where(dataframe["vehicle_type"].eq("scooter"), scooter_capacity, bike_capacity)


def _aggregate_duplicates(dataframe: pd.DataFrame) -> pd.DataFrame:
    if not dataframe.duplicated(subset=["timestamp", "zone", "vehicle_type"]).any():
        return dataframe

    aggregations = {
        "trip_count": "sum",
        "served_demand": "sum",
        "unmet_demand_proxy": "sum",
        "available_vehicles": "max",
        "latitude": "mean",
        "longitude": "mean",
        "temperature": "mean",
        "precipitation": "mean",
        "wind_speed": "mean",
        "holiday_flag": "max",
        "transit_score": "mean",
        "business_score": "mean",
        "leisure_score": "mean",
        "university_score": "mean",
    }
    columns_to_keep = [column for column in aggregations if column in dataframe.columns]
    grouped = (
        dataframe.groupby(["timestamp", "zone", "vehicle_type"], as_index=False)[columns_to_keep]
        .agg({column: aggregations[column] for column in columns_to_keep})
        .reset_index(drop=True)
    )
    return grouped


def validate_and_prepare_dataset(raw_dataframe: pd.DataFrame, dataset_name: str = "dataset") -> ValidationResult:
    warnings: list[str] = []
    errors: list[str] = []

    if raw_dataframe is None or raw_dataframe.empty:
        return ValidationResult(pd.DataFrame(), warnings, [f"{dataset_name} is empty."])

    dataframe = normalize_columns(raw_dataframe)

    if "trip_count" not in dataframe.columns and "served_demand" in dataframe.columns:
        dataframe["trip_count"] = dataframe["served_demand"]
        warnings.append("`trip_count` was missing, so `served_demand` was used as the demand target.")

    minimal_missing = [column for column in DEFAULT_SCHEMA.required_minimal if column not in dataframe.columns]
    if minimal_missing:
        errors.append(f"Missing required columns: {', '.join(minimal_missing)}.")
        return ValidationResult(pd.DataFrame(), warnings, errors)

    if "zone" not in dataframe.columns:
        if {"latitude", "longitude"}.issubset(dataframe.columns):
            dataframe["zone"] = dataframe.apply(
                lambda row: _nearest_baku_zone(float(row["latitude"]), float(row["longitude"])),
                axis=1,
            )
            warnings.append("`zone` was missing, so zones were inferred from the nearest Baku hotspot coordinates.")
        else:
            errors.append("Missing `zone` and no coordinates were provided to infer zones.")
            return ValidationResult(pd.DataFrame(), warnings, errors)

    if "vehicle_type" not in dataframe.columns:
        dataframe["vehicle_type"] = "scooter"
        warnings.append("`vehicle_type` was missing, so all rows were assumed to be scooter demand.")

    dataframe["timestamp"] = prepare_timestamp_series(dataframe["timestamp"])
    invalid_timestamp_count = int(dataframe["timestamp"].isna().sum())
    if invalid_timestamp_count:
        warnings.append(f"Dropped {invalid_timestamp_count} rows with invalid timestamps.")
        dataframe = dataframe.dropna(subset=["timestamp"])

    dataframe["zone"] = dataframe["zone"].map(canonicalize_zone_name)
    dataframe["vehicle_type"] = dataframe["vehicle_type"].map(_standardize_vehicle_type)

    dataframe["trip_count"] = pd.to_numeric(dataframe["trip_count"], errors="coerce")
    invalid_demand_count = int(dataframe["trip_count"].isna().sum())
    if invalid_demand_count:
        warnings.append(f"Dropped {invalid_demand_count} rows with invalid demand values.")
        dataframe = dataframe.dropna(subset=["trip_count"])

    valid_vehicle_types = set(available_vehicle_types())
    dataframe = dataframe[dataframe["vehicle_type"].isin(valid_vehicle_types)].copy()

    if dataframe.empty:
        errors.append("No valid rows remained after timestamp and demand cleaning.")
        return ValidationResult(pd.DataFrame(), warnings, errors)

    dataframe["trip_count"] = dataframe["trip_count"].clip(lower=0).round().astype(int)

    if "latitude" not in dataframe.columns:
        dataframe["latitude"] = np.nan
        warnings.append("`latitude` was missing, so default zone coordinates were filled from the Baku zone catalog.")

    if "longitude" not in dataframe.columns:
        dataframe["longitude"] = np.nan
        warnings.append("`longitude` was missing, so default zone coordinates were filled from the Baku zone catalog.")

    dataframe["latitude"] = pd.to_numeric(dataframe["latitude"], errors="coerce")
    dataframe["longitude"] = pd.to_numeric(dataframe["longitude"], errors="coerce")
    dataframe["latitude"] = dataframe["latitude"].fillna(dataframe["zone"].map(zone_attribute_map("latitude")))
    dataframe["longitude"] = dataframe["longitude"].fillna(dataframe["zone"].map(zone_attribute_map("longitude")))

    for score_column in ("transit_score", "business_score", "leisure_score", "university_score"):
        if score_column not in dataframe.columns:
            dataframe[score_column] = np.nan
            warnings.append(f"`{score_column}` was missing, so zone-level defaults were injected.")
        dataframe[score_column] = pd.to_numeric(dataframe[score_column], errors="coerce")
        dataframe[score_column] = dataframe[score_column].fillna(dataframe["zone"].map(zone_attribute_map(score_column)))
        dataframe[score_column] = dataframe[score_column].fillna(NUMERIC_DEFAULTS[score_column]).clip(0, 1)

    for weather_column in ("temperature", "precipitation", "wind_speed"):
        if weather_column not in dataframe.columns:
            dataframe[weather_column] = NUMERIC_DEFAULTS[weather_column]
            warnings.append(f"`{weather_column}` was missing, so a Baku default profile was applied.")
        dataframe[weather_column] = pd.to_numeric(dataframe[weather_column], errors="coerce")
        dataframe[weather_column] = dataframe[weather_column].fillna(dataframe[weather_column].median())
        dataframe[weather_column] = dataframe[weather_column].fillna(NUMERIC_DEFAULTS[weather_column])

    if "holiday_flag" not in dataframe.columns:
        dataframe["holiday_flag"] = holiday_flag_series(dataframe["timestamp"])
        warnings.append("`holiday_flag` was missing, so Azerbaijan public-holiday flags were derived automatically.")
    else:
        dataframe["holiday_flag"] = pd.to_numeric(dataframe["holiday_flag"], errors="coerce").fillna(0).astype(int).clip(0, 1)

    capacity_series = pd.Series(_capacity_series(dataframe), index=dataframe.index)

    if "available_vehicles" not in dataframe.columns:
        dataframe["available_vehicles"] = np.nan
        warnings.append("`available_vehicles` was missing, so it was estimated from demand and zone capacity.")

    dataframe["available_vehicles"] = pd.to_numeric(dataframe["available_vehicles"], errors="coerce")
    inferred_availability = np.ceil(dataframe["trip_count"] * 1.25 + capacity_series * 0.28)
    dataframe["available_vehicles"] = dataframe["available_vehicles"].fillna(inferred_availability)
    dataframe["available_vehicles"] = dataframe["available_vehicles"].clip(lower=2, upper=capacity_series).round().astype(int)

    if "served_demand" not in dataframe.columns:
        dataframe["served_demand"] = dataframe["trip_count"]
    dataframe["served_demand"] = pd.to_numeric(dataframe["served_demand"], errors="coerce").fillna(dataframe["trip_count"])
    dataframe["served_demand"] = dataframe["served_demand"].clip(lower=0).round().astype(int)

    if "unmet_demand_proxy" not in dataframe.columns:
        dataframe["unmet_demand_proxy"] = np.maximum(dataframe["trip_count"] - dataframe["available_vehicles"], 0)
    dataframe["unmet_demand_proxy"] = pd.to_numeric(dataframe["unmet_demand_proxy"], errors="coerce").fillna(0)
    dataframe["unmet_demand_proxy"] = dataframe["unmet_demand_proxy"].clip(lower=0).round().astype(int)

    dataframe = _aggregate_duplicates(dataframe)
    dataframe = dataframe.sort_values(["timestamp", "zone", "vehicle_type"]).reset_index(drop=True)

    ordered_columns = [
        "timestamp",
        "zone",
        "latitude",
        "longitude",
        "vehicle_type",
        "trip_count",
        "available_vehicles",
        "temperature",
        "precipitation",
        "wind_speed",
        "holiday_flag",
        "transit_score",
        "business_score",
        "leisure_score",
        "university_score",
        "served_demand",
        "unmet_demand_proxy",
    ]

    return ValidationResult(dataframe[ordered_columns], warnings, errors)
