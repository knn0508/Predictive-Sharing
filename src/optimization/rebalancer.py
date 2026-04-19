from __future__ import annotations

from dataclasses import dataclass
from math import asin, cos, radians, sin, sqrt

import numpy as np
import pandas as pd


@dataclass
class RebalancingPlan:
    merged_snapshot: pd.DataFrame
    shortages: pd.DataFrame
    surpluses: pd.DataFrame
    transfers: pd.DataFrame


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    earth_radius_km = 6371.0
    delta_lat = radians(lat2 - lat1)
    delta_lon = radians(lon2 - lon1)
    a = (
        sin(delta_lat / 2) ** 2
        + cos(radians(lat1)) * cos(radians(lat2)) * sin(delta_lon / 2) ** 2
    )
    c = 2 * asin(sqrt(a))
    return earth_radius_km * c


def latest_availability_snapshot(dataframe: pd.DataFrame) -> pd.DataFrame:
    if dataframe.empty:
        return pd.DataFrame()
    return (
        dataframe.sort_values("timestamp")
        .groupby(["zone", "vehicle_type"], as_index=False)
        .tail(1)
        .reset_index(drop=True)
    )


def _priority_label(shortage_units: int, predicted_demand: float) -> str:
    severity_ratio = shortage_units / max(predicted_demand, 1)
    if shortage_units >= 10 or severity_ratio >= 0.35:
        return "High"
    if shortage_units >= 5 or severity_ratio >= 0.18:
        return "Medium"
    return "Low"


def build_rebalancing_plan(
    forecast_snapshot: pd.DataFrame,
    latest_availability: pd.DataFrame,
    shortage_buffer: float = 1.05,
    reserve_ratio: float = 0.85,
    max_distance_km: float = 22.0,
) -> RebalancingPlan:
    if forecast_snapshot.empty or latest_availability.empty:
        empty = pd.DataFrame()
        return RebalancingPlan(empty, empty, empty, empty)

    availability_frame = latest_availability[
        ["zone", "vehicle_type", "available_vehicles", "latitude", "longitude"]
    ].rename(columns={"available_vehicles": "current_available"})

    merged = forecast_snapshot.merge(
        availability_frame,
        on=["zone", "vehicle_type"],
        how="left",
        suffixes=("", "_current"),
    )
    merged["current_available"] = merged["current_available"].fillna(merged["available_vehicles"]).fillna(0)
    merged["required_units"] = np.ceil(merged["predicted_demand"] * shortage_buffer).astype(int)
    merged["shortage_units"] = (merged["required_units"] - merged["current_available"]).clip(lower=0).astype(int)
    merged["surplus_units"] = (
        merged["current_available"] - np.ceil(merged["predicted_demand"] * reserve_ratio)
    ).clip(lower=0).astype(int)
    merged["priority"] = merged.apply(
        lambda row: _priority_label(int(row["shortage_units"]), float(row["predicted_demand"])),
        axis=1,
    )

    shortages = merged[merged["shortage_units"] > 0].sort_values(
        ["shortage_units", "predicted_demand"],
        ascending=[False, False],
    ).reset_index(drop=True)
    surpluses = merged[merged["surplus_units"] > 0].sort_values(
        ["surplus_units", "current_available"],
        ascending=[False, False],
    ).reset_index(drop=True)

    surplus_pool = surpluses.copy()
    transfer_rows: list[dict[str, float | int | str]] = []

    for shortage in shortages.itertuples(index=False):
        remaining_need = int(shortage.shortage_units)
        candidate_pool = surplus_pool[
            (surplus_pool["vehicle_type"] == shortage.vehicle_type)
            & (surplus_pool["surplus_units"] > 0)
            & (surplus_pool["zone"] != shortage.zone)
        ].copy()

        if candidate_pool.empty:
            continue

        candidate_pool["distance_km"] = candidate_pool.apply(
            lambda row: _haversine_km(
                float(row["latitude"]),
                float(row["longitude"]),
                float(shortage.latitude),
                float(shortage.longitude),
            ),
            axis=1,
        )
        candidate_pool = candidate_pool[candidate_pool["distance_km"] <= max_distance_km].sort_values(
            ["distance_km", "surplus_units"],
            ascending=[True, False],
        )

        for candidate in candidate_pool.itertuples():
            if remaining_need <= 0:
                break

            transfer_units = int(min(remaining_need, candidate.surplus_units))
            if transfer_units <= 0:
                continue

            transfer_rows.append(
                {
                    "from_zone": candidate.zone,
                    "to_zone": shortage.zone,
                    "vehicle_type": shortage.vehicle_type,
                    "suggested_units": transfer_units,
                    "priority": shortage.priority,
                    "distance_km": round(float(candidate.distance_km), 2),
                    "predicted_demand": round(float(shortage.predicted_demand), 2),
                    "current_available": int(shortage.current_available),
                }
            )

            remaining_need -= transfer_units
            candidate_index = surplus_pool.index[surplus_pool["zone"].eq(candidate.zone) & surplus_pool["vehicle_type"].eq(candidate.vehicle_type)]
            if len(candidate_index):
                surplus_pool.loc[candidate_index, "surplus_units"] = surplus_pool.loc[candidate_index, "surplus_units"] - transfer_units

    transfers = pd.DataFrame(transfer_rows).sort_values(
        ["priority", "suggested_units", "distance_km"],
        ascending=[True, False, True],
    ) if transfer_rows else pd.DataFrame(columns=["from_zone", "to_zone", "vehicle_type", "suggested_units", "priority", "distance_km"])

    return RebalancingPlan(
        merged_snapshot=merged.sort_values(["vehicle_type", "zone"]).reset_index(drop=True),
        shortages=shortages,
        surpluses=surpluses,
        transfers=transfers.reset_index(drop=True),
    )
