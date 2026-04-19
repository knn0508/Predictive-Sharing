from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


CHART_COLORS = ["#0f766e", "#dc2626", "#2563eb", "#ea580c", "#7c3aed"]
SERIES_STYLE_MAP = {
    "Actual holdout": {"color": "#0f766e", "dash": "solid"},
    "Predicted holdout": {"color": "#dc2626", "dash": "dash"},
    "Future forecast": {"color": "#2563eb", "dash": "solid"},
    "Recent actual": {"color": "#0f766e", "dash": "solid"},
    "Daily future forecast": {"color": "#2563eb", "dash": "solid"},
    "Average actual": {"color": "#0f766e", "dash": "solid"},
    "Average predicted": {"color": "#dc2626", "dash": "dash"},
}


def build_timeseries_chart(
    dataframe: pd.DataFrame,
    title: str,
    x_column: str = "timestamp",
    y_column: str = "value",
    series_column: str = "series",
) -> go.Figure:
    if dataframe.empty:
        return go.Figure()

    plot_frame = dataframe.sort_values([series_column, x_column]).reset_index(drop=True)
    figure = go.Figure()

    for series_name in plot_frame[series_column].dropna().unique().tolist():
        series_frame = plot_frame[plot_frame[series_column].eq(series_name)]
        style = SERIES_STYLE_MAP.get(series_name, {"color": CHART_COLORS[0], "dash": "solid"})
        figure.add_trace(
            go.Scatter(
                x=series_frame[x_column],
                y=series_frame[y_column],
                mode="lines",
                name=series_name,
                line={"color": style["color"], "dash": style["dash"], "width": 3},
                hovertemplate="%{x}<br>Demand: %{y:.1f}<extra>" + str(series_name) + "</extra>",
            )
        )

    figure.update_layout(
        title=title,
        height=360,
        margin={"l": 0, "r": 0, "t": 42, "b": 0},
        legend_title_text="",
        hovermode="x unified",
    )
    figure.update_yaxes(title_text="Demand")
    return figure


def build_hourly_forecast_chart(dataframe: pd.DataFrame, title: str) -> go.Figure:
    return build_timeseries_chart(dataframe, title)


def build_daily_forecast_chart(dataframe: pd.DataFrame, title: str) -> go.Figure:
    return build_timeseries_chart(dataframe, title)


def build_zone_demand_chart(dataframe: pd.DataFrame, value_column: str, title: str) -> go.Figure:
    if dataframe.empty:
        return go.Figure()
    figure = px.bar(
        dataframe.sort_values(value_column, ascending=False),
        x="zone",
        y=value_column,
        color="vehicle_type" if "vehicle_type" in dataframe.columns else None,
        barmode="group",
        color_discrete_sequence=CHART_COLORS,
        title=title,
    )
    figure.update_layout(height=360, margin={"l": 0, "r": 0, "t": 42, "b": 0}, xaxis_title="", legend_title_text="")
    return figure


def build_hour_profile_chart(dataframe: pd.DataFrame, value_column: str, title: str) -> go.Figure:
    if dataframe.empty:
        return go.Figure()
    plot_frame = dataframe.sort_values(["series", "hour"]).reset_index(drop=True)
    figure = go.Figure()

    for series_name in plot_frame["series"].dropna().unique().tolist():
        series_frame = plot_frame[plot_frame["series"].eq(series_name)]
        style = SERIES_STYLE_MAP.get(series_name, {"color": CHART_COLORS[0], "dash": "solid"})
        figure.add_trace(
            go.Scatter(
                x=series_frame["hour"],
                y=series_frame[value_column],
                mode="lines",
                name=series_name,
                line={"color": style["color"], "dash": style["dash"], "width": 3},
                hovertemplate="Hour %{x}<br>Average demand: %{y:.1f}<extra>" + str(series_name) + "</extra>",
            )
        )

    figure.update_layout(
        title=title,
        height=320,
        margin={"l": 0, "r": 0, "t": 42, "b": 0},
        xaxis_title="Hour of day",
        yaxis_title="Average demand",
        legend_title_text="",
        hovermode="x unified",
    )
    return figure


def build_vehicle_mix_chart(dataframe: pd.DataFrame, value_column: str, title: str) -> go.Figure:
    if dataframe.empty:
        return go.Figure()
    figure = px.pie(
        dataframe,
        values=value_column,
        names="vehicle_type",
        hole=0.45,
        color_discrete_sequence=CHART_COLORS,
        title=title,
    )
    figure.update_layout(height=320, margin={"l": 0, "r": 0, "t": 42, "b": 0}, legend_title_text="")
    return figure


def build_feature_importance_chart(dataframe: pd.DataFrame, title: str) -> go.Figure:
    if dataframe.empty:
        return go.Figure()
    figure = px.bar(
        dataframe.sort_values("importance", ascending=True),
        x="importance",
        y="feature",
        orientation="h",
        color="importance",
        color_continuous_scale="Tealgrn",
        title=title,
    )
    figure.update_layout(height=420, margin={"l": 0, "r": 0, "t": 42, "b": 0}, coloraxis_showscale=False)
    return figure


def build_allocation_balance_chart(dataframe: pd.DataFrame, title: str) -> go.Figure:
    if dataframe.empty:
        return go.Figure()
    chart_frame = dataframe.melt(
        id_vars=["zone", "vehicle_type"],
        value_vars=["shortage_units", "surplus_units"],
        var_name="balance_type",
        value_name="units",
    )
    figure = px.bar(
        chart_frame,
        x="zone",
        y="units",
        color="balance_type",
        facet_row="vehicle_type",
        barmode="group",
        color_discrete_sequence=["#dc2626", "#16a34a"],
        title=title,
    )
    figure.update_layout(height=460, margin={"l": 0, "r": 0, "t": 42, "b": 0}, legend_title_text="")
    return figure
