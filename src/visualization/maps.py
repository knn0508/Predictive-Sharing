from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

from src.config import MAP_CENTER

if TYPE_CHECKING:
    import plotly.graph_objects as go


def _vehicle_label(vehicle_type: str) -> str:
    normalized = str(vehicle_type).strip().lower()
    if normalized == "bike":
        return "Bikes"
    if normalized == "scooter":
        return "Scooters"
    return normalized.title()


def _vehicle_units(units: int, vehicle_type: str) -> str:
    normalized = str(vehicle_type).strip().lower()
    singular = "bike" if normalized == "bike" else "scooter"
    plural = "bikes" if normalized == "bike" else "scooters"
    return singular if units == 1 else plural


def build_zone_status(predicted_demand: float, available_vehicles: float) -> dict[str, int | str]:
    rounded_demand = max(int(round(float(predicted_demand))), 0)
    rounded_available = max(int(round(float(available_vehicles))), 0)
    delta = rounded_demand - rounded_available

    if delta > 0:
        if delta <= 2:
            priority = "low"
        elif delta <= 5:
            priority = "medium"
        else:
            priority = "high"
        return {
            "predicted_demand": rounded_demand,
            "available_vehicles": rounded_available,
            "status": "Under-supplied",
            "delta_units": delta,
            "delta_label": "Deficit",
            "priority": priority,
        }

    if delta < 0:
        return {
            "predicted_demand": rounded_demand,
            "available_vehicles": rounded_available,
            "status": "Over-supplied",
            "delta_units": abs(delta),
            "delta_label": "Surplus",
            "priority": "monitor",
        }

    return {
        "predicted_demand": rounded_demand,
        "available_vehicles": rounded_available,
        "status": "Balanced",
        "delta_units": 0,
        "delta_label": "",
        "priority": "none",
    }


def format_zone_insight(
    zone: str,
    vehicle_type: str,
    predicted_demand: float,
    available_vehicles: float,
    demand_label: str = "Predicted Demand",
) -> str:
    vehicle_display = _vehicle_label(vehicle_type)
    status = build_zone_status(predicted_demand, available_vehicles)
    units = int(status["delta_units"])
    unit_label = _vehicle_units(units, vehicle_type)

    if status["status"] == "Under-supplied":
        balance_line = f"{status['delta_label']}: {units} {unit_label}"
        recommendation = f"Move {units} {unit_label} to this zone ({status['priority']} priority)"
    elif status["status"] == "Over-supplied":
        balance_line = f"{status['delta_label']}: {units} {unit_label}"
        recommendation = f"Consider moving {units} {unit_label} from this zone"
    else:
        balance_line = "Supply matches demand"
        recommendation = "No action needed"

    return (
        f"<b>{zone} - {vehicle_display}</b><br><br>"
        f"{demand_label}: {status['predicted_demand']}<br>"
        f"Available Vehicles: {status['available_vehicles']}<br><br>"
        f"Status: {status['status']}<br>"
        f"{balance_line}<br><br>"
        f"Recommendation: {recommendation}"
    )


def build_demand_heatmap(
    dataframe: pd.DataFrame,
    demand_column: str,
    title: str,
    demand_label: str = "Predicted Demand",
) -> "go.Figure":
    import plotly.express as px
    import plotly.graph_objects as go

    if dataframe.empty:
        empty_figure = go.Figure()
        empty_figure.update_layout(
            title=title,
            height=620,
            xaxis={"visible": False},
            yaxis={"visible": False},
            annotations=[{"text": "No data available for the current filters.", "showarrow": False}],
        )
        return empty_figure

    plot_frame = dataframe.copy()
    plot_frame["marker_size"] = np.clip(plot_frame[demand_column].astype(float), 6, 45)
    plot_frame["zone_insight"] = plot_frame.apply(
        lambda row: format_zone_insight(
            zone=str(row["zone"]),
            vehicle_type=str(row["vehicle_type"]),
            predicted_demand=float(row[demand_column]),
            available_vehicles=float(row["available_vehicles"]),
            demand_label=demand_label,
        ),
        axis=1,
    )

    figure = px.scatter_mapbox(
        plot_frame,
        lat="latitude",
        lon="longitude",
        size="marker_size",
        color=demand_column,
        custom_data=["zone_insight"],
        color_continuous_scale="Turbo",
        size_max=26,
        zoom=MAP_CENTER["zoom"],
        center={"lat": MAP_CENTER["lat"], "lon": MAP_CENTER["lon"]},
        mapbox_style="carto-positron",
        title=title,
    )
    figure.update_traces(
        marker={"opacity": 0.88},
        hovertemplate="%{customdata[0]}<extra></extra>",
    )
    figure.update_layout(height=620, margin={"l": 0, "r": 0, "t": 46, "b": 0})
    return figure
