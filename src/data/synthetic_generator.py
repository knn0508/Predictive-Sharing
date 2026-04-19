from __future__ import annotations

from dataclasses import dataclass
from math import exp, pi

import numpy as np
import pandas as pd

from src.config import DEFAULT_HISTORY_DAYS, DEFAULT_RANDOM_SEED, SYNTHETIC_DATA_DIR, ZoneProfile, ensure_project_dirs, iter_zone_names
from src.data.loader import persist_dataset_snapshot
from src.utils.time_utils import holiday_flag_series, local_now_floor_hour


@dataclass(frozen=True)
class SyntheticGenerationConfig:
    history_days: int = DEFAULT_HISTORY_DAYS
    seed: int = DEFAULT_RANDOM_SEED
    end_timestamp: pd.Timestamp | None = None


MONTHLY_TEMPERATURE_BASELINE = {
    1: 4.5,
    2: 5.5,
    3: 8.5,
    4: 14.0,
    5: 19.0,
    6: 24.0,
    7: 27.5,
    8: 27.5,
    9: 23.0,
    10: 17.0,
    11: 11.0,
    12: 7.0,
}


def _gaussian_peak(hour: int, center: float, width: float) -> float:
    return exp(-(((hour - center) ** 2) / (2 * (width**2))))


def _weather_profile(timestamp: pd.Timestamp, rng: np.random.Generator) -> tuple[float, float, float]:
    base_temp = MONTHLY_TEMPERATURE_BASELINE[timestamp.month]
    diurnal_wave = 4.5 * np.sin((timestamp.hour - 8) * (2 * pi / 24))
    temperature = base_temp + diurnal_wave + rng.normal(0, 1.2)

    wet_month = timestamp.month in {2, 3, 4, 10, 11, 12}
    precipitation_probability = 0.18 if wet_month else 0.08
    precipitation = float(rng.gamma(shape=1.6, scale=1.5) if rng.random() < precipitation_probability else 0.0)

    coastal_wind = 8.5 + 2.5 * np.sin((timestamp.hour + 3) * (2 * pi / 24))
    wind_speed = max(1.0, coastal_wind + rng.normal(0, 1.5))
    return round(temperature, 2), round(precipitation, 2), round(wind_speed, 2)


def _latent_demand(zone: ZoneProfile, vehicle_type: str, timestamp: pd.Timestamp, weather: tuple[float, float, float]) -> float:
    hour = timestamp.hour
    day_of_week = timestamp.dayofweek
    is_weekend = int(day_of_week >= 5)
    holiday_flag = int(holiday_flag_series(pd.Series([timestamp])).iloc[0])
    temperature, precipitation, wind_speed = weather

    commute_peak = (
        zone.transit_score * _gaussian_peak(hour, 8.2, 1.4)
        + zone.business_score * _gaussian_peak(hour, 18.1, 1.8)
        + zone.transit_score * 0.75 * _gaussian_peak(hour, 17.0, 2.4)
    )
    leisure_peak = zone.leisure_score * (
        0.65 * _gaussian_peak(hour, 13.5, 2.6)
        + (1.15 if is_weekend or holiday_flag else 0.78) * _gaussian_peak(hour, 20.0, 2.2)
    )
    academic_peak = zone.university_score * (1 - is_weekend) * (
        0.85 * _gaussian_peak(hour, 10.5, 2.2) + 0.65 * _gaussian_peak(hour, 15.0, 2.0)
    )

    vehicle_multiplier = 1.14 if vehicle_type == "scooter" else 0.93
    weekend_multiplier = 1.0 + 0.14 * is_weekend + 0.08 * holiday_flag
    business_weekend_drag = 1 - 0.18 * is_weekend * zone.business_score
    leisure_weekend_lift = 1 + 0.24 * is_weekend * zone.leisure_score

    cold_penalty = max(0.0, (8 - temperature) * 0.03)
    heat_penalty = max(0.0, (temperature - 32) * 0.015)
    rain_penalty = precipitation * (0.065 if vehicle_type == "scooter" else 0.085)
    wind_penalty = wind_speed * 0.014
    weather_multiplier = max(0.35, 1 - cold_penalty - heat_penalty - rain_penalty - wind_penalty)

    overnight_penalty = 0.28 if hour in {0, 1, 2, 3, 4, 5} else 1.0
    base_zone_intensity = (
        4.5
        + zone.transit_score * 9.0
        + zone.business_score * 7.5
        + zone.leisure_score * 6.5
        + zone.university_score * 5.5
    )

    mean_demand = (
        (base_zone_intensity + 12.5 * commute_peak + 10.0 * leisure_peak + 7.5 * academic_peak)
        * vehicle_multiplier
        * weekend_multiplier
        * business_weekend_drag
        * leisure_weekend_lift
        * weather_multiplier
        * overnight_penalty
    )
    return max(mean_demand, 0.3)


def generate_synthetic_baku_data(config: SyntheticGenerationConfig = SyntheticGenerationConfig()) -> pd.DataFrame:
    from src.config import ZONE_LOOKUP

    ensure_project_dirs()
    rng = np.random.default_rng(config.seed)
    end_timestamp = config.end_timestamp or local_now_floor_hour()
    start_timestamp = end_timestamp - pd.Timedelta(days=config.history_days)
    timestamps = pd.date_range(start=start_timestamp, end=end_timestamp, freq="h")

    rows: list[dict[str, float | int | str | pd.Timestamp]] = []

    for timestamp in timestamps:
        weather = _weather_profile(timestamp, rng)
        holiday_flag = int(holiday_flag_series(pd.Series([timestamp])).iloc[0])
        for zone_name in iter_zone_names():
            zone = ZONE_LOOKUP[zone_name]
            for vehicle_type in ("scooter", "bike"):
                latent_demand = _latent_demand(zone, vehicle_type, timestamp, weather)
                sampled_demand = rng.poisson(latent_demand)
                capacity = zone.base_capacity_scooter if vehicle_type == "scooter" else zone.base_capacity_bike
                availability_baseline = capacity * (
                    0.76
                    - 0.012 * min(sampled_demand, 20)
                    + 0.07 * np.cos((timestamp.hour - 5) * (2 * pi / 24))
                    + 0.04 * zone.transit_score
                )
                available_vehicles = int(np.clip(rng.normal(availability_baseline, capacity * 0.09), 3, capacity))
                usable_capacity = available_vehicles * (1.28 if vehicle_type == "scooter" else 1.08)
                served_demand = int(min(sampled_demand, round(usable_capacity)))
                unmet_demand_proxy = int(max(sampled_demand - served_demand, 0))

                rows.append(
                    {
                        "timestamp": timestamp,
                        "zone": zone.zone,
                        "latitude": zone.latitude,
                        "longitude": zone.longitude,
                        "vehicle_type": vehicle_type,
                        "trip_count": served_demand,
                        "available_vehicles": available_vehicles,
                        "temperature": weather[0],
                        "precipitation": weather[1],
                        "wind_speed": weather[2],
                        "holiday_flag": holiday_flag,
                        "transit_score": zone.transit_score,
                        "business_score": zone.business_score,
                        "leisure_score": zone.leisure_score,
                        "university_score": zone.university_score,
                        "served_demand": served_demand,
                        "unmet_demand_proxy": unmet_demand_proxy,
                    }
                )

    dataframe = pd.DataFrame(rows).sort_values(["timestamp", "zone", "vehicle_type"]).reset_index(drop=True)
    persist_dataset_snapshot(dataframe, source_name="baku_synthetic", synthetic=True)
    latest_path = SYNTHETIC_DATA_DIR / "baku_seed_latest.csv"
    dataframe.to_csv(latest_path, index=False)
    return dataframe
