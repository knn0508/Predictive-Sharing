from __future__ import annotations

import pandas as pd


def compute_dashboard_kpis(
    forecast_frame: pd.DataFrame,
    latest_actuals: pd.DataFrame,
    shortages: pd.DataFrame,
    surpluses: pd.DataFrame,
) -> dict[str, float | int | str]:
    if forecast_frame.empty:
        return {
            "total_predicted_demand": 0.0,
            "top_zone": "N/A",
            "average_hourly_demand": 0.0,
            "utilization_proxy": 0.0,
            "shortage_zone_count": 0,
            "surplus_zone_count": 0,
        }

    total_predicted_demand = float(forecast_frame["predicted_demand"].sum())
    average_hourly_demand = float(forecast_frame.groupby("timestamp")["predicted_demand"].sum().mean())
    top_zone_series = forecast_frame.groupby("zone")["predicted_demand"].sum().sort_values(ascending=False)
    top_zone = str(top_zone_series.index[0]) if not top_zone_series.empty else "N/A"

    latest_total_demand = float(latest_actuals["trip_count"].sum()) if not latest_actuals.empty else 0.0
    latest_total_supply = float(latest_actuals["available_vehicles"].sum()) if not latest_actuals.empty else 0.0
    utilization_proxy = (latest_total_demand / latest_total_supply) if latest_total_supply else 0.0

    return {
        "total_predicted_demand": round(total_predicted_demand, 1),
        "top_zone": top_zone,
        "average_hourly_demand": round(average_hourly_demand, 2),
        "utilization_proxy": round(utilization_proxy, 2),
        "shortage_zone_count": int(len(shortages)),
        "surplus_zone_count": int(len(surpluses)),
    }
