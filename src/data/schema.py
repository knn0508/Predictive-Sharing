from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class DatasetSchema:
    required_minimal: tuple[str, ...] = ("timestamp", "trip_count")
    required_entity_keys: tuple[str, ...] = ("zone", "vehicle_type")
    optional: tuple[str, ...] = (
        "latitude",
        "longitude",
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
    )
    accepted_aliases: dict[str, str] = field(
        default_factory=lambda: {
            "datetime": "timestamp",
            "date_time": "timestamp",
            "time": "timestamp",
            "zone_id": "zone",
            "location": "zone",
            "lat": "latitude",
            "lng": "longitude",
            "lon": "longitude",
            "vehicle": "vehicle_type",
            "vehicle_category": "vehicle_type",
            "demand": "trip_count",
            "trips": "trip_count",
            "ride_count": "trip_count",
            "count": "trip_count",
            "availability": "available_vehicles",
            "inventory": "available_vehicles",
            "temp": "temperature",
            "rainfall": "precipitation",
            "precip": "precipitation",
            "wind": "wind_speed",
            "is_holiday": "holiday_flag",
            "served_trips": "served_demand",
            "served_count": "served_demand",
            "hidden_demand": "unmet_demand_proxy",
            "unmet_demand": "unmet_demand_proxy",
        }
    )


DEFAULT_SCHEMA = DatasetSchema()

TARGET_COLUMN = "trip_count"
GROUP_COLUMNS = ["zone", "vehicle_type"]
TIMESTAMP_COLUMN = "timestamp"

MODEL_CATEGORICAL_FEATURES = ["zone", "vehicle_type"]
MODEL_NUMERIC_FEATURES = [
    "hour",
    "day_of_week",
    "is_weekend",
    "day",
    "month",
    "holiday_flag",
    "lag_1",
    "lag_24",
    "rolling_mean_3",
    "rolling_mean_24",
    "demand_trend_24",
    "available_vehicles",
    "temperature",
    "precipitation",
    "wind_speed",
    "transit_score",
    "business_score",
    "leisure_score",
    "university_score",
]

MODEL_FEATURE_COLUMNS = MODEL_CATEGORICAL_FEATURES + MODEL_NUMERIC_FEATURES
