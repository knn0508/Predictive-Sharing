from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class HoldoutQualitySummary:
    label: str
    message: str
    average_error_pct: float | None = None


@dataclass(frozen=True)
class FutureTrendSummary:
    label: str
    message: str
    direction: str = "stable"
    change_pct: float | None = None


@dataclass(frozen=True)
class NearTermForecastSummary:
    label: str
    message: str
    pattern: str = "stable plateau"
    highest_hour: str = "N/A"
    lowest_hour: str = "N/A"


@dataclass(frozen=True)
class HourlyPatternSummary:
    peak_hours: str
    low_hours: str
    overnight_demand: str
    message: str


@dataclass(frozen=True)
class ForecastInsightCard:
    executive_summary: str
    model_reliability: str
    future_trend: str
    near_term_forecast: str
    peak_hours: str
    overnight_demand: str
    recommended_action: str


@dataclass(frozen=True)
class AllocationInsightCard:
    executive_summary: str
    system_status: str
    shortage_pressure: str
    donor_supply: str
    transfer_plan: str
    recommended_action: str


@dataclass(frozen=True)
class DashboardInsightCard:
    executive_summary: str
    network_outlook: str
    hotspot_summary: str
    supply_posture: str
    vehicle_mix: str
    recommended_action: str


def _series_values(dataframe: pd.DataFrame, series_name: str, index_column: str) -> pd.DataFrame:
    if dataframe is None or dataframe.empty:
        return pd.DataFrame(columns=[index_column, "value"])

    subset = dataframe[dataframe["series"].eq(series_name)].copy()
    if subset.empty:
        return pd.DataFrame(columns=[index_column, "value"])

    return subset[[index_column, "value"]].sort_values(index_column).reset_index(drop=True)


def _format_hour(hour_value: int | float | pd.Timestamp | str) -> str:
    if isinstance(hour_value, pd.Timestamp):
        return hour_value.strftime("%H:%M")
    if isinstance(hour_value, str) and ":" in hour_value:
        return hour_value
    return f"{int(hour_value):02d}:00"


def _format_hour_ranges(hours: list[int]) -> str:
    if not hours:
        return "No clear peak window"

    sorted_hours = sorted(set(int(hour) for hour in hours))
    ranges: list[tuple[int, int]] = []
    start_hour = sorted_hours[0]
    previous_hour = sorted_hours[0]

    for hour in sorted_hours[1:]:
        if hour == previous_hour + 1:
            previous_hour = hour
            continue
        ranges.append((start_hour, previous_hour))
        start_hour = hour
        previous_hour = hour

    ranges.append((start_hour, previous_hour))

    parts = []
    for start, end in ranges:
        if start == end:
            parts.append(_format_hour(start))
        else:
            parts.append(f"{_format_hour(start)}-{_format_hour(end)}")
    return " and ".join(parts)


def summarize_holdout_quality(daily_holdout_series: pd.DataFrame) -> HoldoutQualitySummary:
    actual = _series_values(daily_holdout_series, "Actual holdout", "timestamp")
    predicted = _series_values(daily_holdout_series, "Predicted holdout", "timestamp")

    if actual.empty or predicted.empty:
        return HoldoutQualitySummary(
            label="Unavailable",
            message="Holdout comparison is not available for the current selection.",
            average_error_pct=None,
        )

    merged = actual.merge(predicted, on="timestamp", suffixes=("_actual", "_predicted"))
    if merged.empty:
        return HoldoutQualitySummary(
            label="Unavailable",
            message="Holdout comparison is not available for the current selection.",
            average_error_pct=None,
        )

    absolute_pct_error = np.abs(merged["value_actual"] - merged["value_predicted"]) / np.clip(
        np.abs(merged["value_actual"]),
        a_min=1.0,
        a_max=None,
    )
    daily_mape = float(absolute_pct_error.mean() * 100)

    if daily_mape <= 10:
        return HoldoutQualitySummary(
            label="Strong",
            message="the model tracks daily demand closely enough to support routine operational decisions",
            average_error_pct=daily_mape,
        )
    if daily_mape <= 20:
        return HoldoutQualitySummary(
            label="Acceptable",
            message="the model captures the daily direction well, but operators should keep a small supply buffer",
            average_error_pct=daily_mape,
        )
    return HoldoutQualitySummary(
        label="Weak",
        message="the model is better used as directional guidance than as a precise planning signal",
        average_error_pct=daily_mape,
    )


def summarize_future_trend(daily_future_series: pd.DataFrame) -> FutureTrendSummary:
    future = _series_values(daily_future_series, "Daily future forecast", "timestamp")
    if future.empty:
        return FutureTrendSummary(label="Unavailable", message="future trend is not available yet", direction="stable")

    first_value = float(future["value"].iloc[0])
    last_value = float(future["value"].iloc[-1])
    change_pct = ((last_value - first_value) / max(first_value, 1.0)) * 100

    if change_pct >= 8:
        return FutureTrendSummary(
            label="Rising",
            message=f"demand is expected to rise by about {change_pct:.0f}% across the forecast horizon",
            direction="rising",
            change_pct=change_pct,
        )
    if change_pct <= -8:
        return FutureTrendSummary(
            label="Falling",
            message=f"demand is expected to ease by about {abs(change_pct):.0f}% across the forecast horizon",
            direction="falling",
            change_pct=change_pct,
        )
    return FutureTrendSummary(
        label="Stable",
        message="daily demand is broadly steady with no major shift across the forecast horizon",
        direction="stable",
        change_pct=change_pct,
    )


def summarize_near_term_forecast(near_term_hourly_series: pd.DataFrame) -> NearTermForecastSummary:
    future = _series_values(near_term_hourly_series, "Future forecast", "timestamp")
    if future.empty:
        return NearTermForecastSummary(
            label="Unavailable",
            message="near-term forecast is not available yet",
            pattern="stable plateau",
        )

    highest_row = future.loc[future["value"].idxmax()]
    lowest_row = future.loc[future["value"].idxmin()]
    highest_hour = _format_hour(pd.Timestamp(highest_row["timestamp"]))
    lowest_hour = _format_hour(pd.Timestamp(lowest_row["timestamp"]))

    window_size = min(6, max(3, len(future) // 4))
    first_window_mean = float(future["value"].head(window_size).mean())
    last_window_mean = float(future["value"].tail(window_size).mean())
    overall_mean = float(future["value"].mean())
    range_ratio = (float(future["value"].max()) - float(future["value"].min())) / max(overall_mean, 1.0)
    end_change_pct = ((last_window_mean - first_window_mean) / max(first_window_mean, 1.0)) * 100

    if end_change_pct <= -12 and last_window_mean < overall_mean * 0.9:
        return NearTermForecastSummary(
            label="Drop",
            message=f"demand should ease through the next window; the busiest hour is {highest_hour} and the quietest hour is {lowest_hour}",
            pattern="drop",
            highest_hour=highest_hour,
            lowest_hour=lowest_hour,
        )
    if end_change_pct >= 12 or range_ratio >= 0.8:
        return NearTermForecastSummary(
            label="Surge",
            message=f"a clear demand push is expected; the busiest hour is {highest_hour} and the quietest hour is {lowest_hour}",
            pattern="surge",
            highest_hour=highest_hour,
            lowest_hour=lowest_hour,
        )
    return NearTermForecastSummary(
        label="Stable plateau",
        message=f"the next window looks manageable overall; the busiest hour is {highest_hour} and the quietest hour is {lowest_hour}",
        pattern="stable plateau",
        highest_hour=highest_hour,
        lowest_hour=lowest_hour,
    )


def summarize_hourly_pattern(hourly_profile_series: pd.DataFrame) -> HourlyPatternSummary:
    predicted = _series_values(hourly_profile_series, "Average predicted", "hour")
    actual = _series_values(hourly_profile_series, "Average actual", "hour")
    profile = predicted if not predicted.empty else actual

    if profile.empty:
        return HourlyPatternSummary(
            peak_hours="No clear peak window",
            low_hours="No clear low-demand window",
            overnight_demand="Unknown",
            message="hourly demand pattern is not available for the current selection",
        )

    overall_mean = float(profile["value"].mean())
    peak_threshold = max(float(profile["value"].quantile(0.75)), overall_mean * 1.1)
    low_threshold = min(float(profile["value"].quantile(0.25)), overall_mean * 0.75)

    peak_hours = profile.loc[profile["value"] >= peak_threshold, "hour"].astype(int).tolist()
    low_hours = profile.loc[profile["value"] <= low_threshold, "hour"].astype(int).tolist()

    peak_hours_text = _format_hour_ranges(peak_hours)
    low_hours_text = _format_hour_ranges(low_hours)

    overnight = profile[profile["hour"].isin([0, 1, 2, 3, 4, 5])]
    overnight_mean = float(overnight["value"].mean()) if not overnight.empty else overall_mean

    if overnight_mean <= overall_mean * 0.65:
        overnight_label = "Low"
    elif overnight_mean >= overall_mean * 0.95:
        overnight_label = "Busy"
    else:
        overnight_label = "Moderate"

    return HourlyPatternSummary(
        peak_hours=peak_hours_text,
        low_hours=low_hours_text,
        overnight_demand=overnight_label,
        message=f"peak demand concentrates around {peak_hours_text}, while quieter hours cluster around {low_hours_text}",
    )


def build_operational_recommendation(
    holdout_quality: HoldoutQualitySummary,
    future_trend: FutureTrendSummary,
    near_term_forecast: NearTermForecastSummary,
    hourly_pattern: HourlyPatternSummary,
    vehicle_type: str,
) -> str:
    vehicle_label = "bikes" if str(vehicle_type).strip().lower() == "bike" else "scooters"

    if holdout_quality.label == "Weak":
        return f"Use the forecast as directional guidance only and confirm live demand before moving {vehicle_label}."

    if near_term_forecast.pattern == "surge":
        return (
            f"Pre-position {vehicle_label} before {hourly_pattern.peak_hours} and monitor shortage risk around "
            f"{near_term_forecast.highest_hour}."
        )

    if future_trend.direction == "rising":
        return f"Stage extra {vehicle_label} ahead of {hourly_pattern.peak_hours} and review supply through the next day."

    if future_trend.direction == "falling":
        return f"No urgent rebalancing is needed; keep a leaner overnight supply and top up {vehicle_label} before {hourly_pattern.peak_hours}."

    if hourly_pattern.overnight_demand == "Low":
        return f"Maintain normal overnight supply and pre-position {vehicle_label} before {hourly_pattern.peak_hours}."

    return f"No urgent rebalancing is needed; maintain normal supply and watch the next peak window around {hourly_pattern.peak_hours}."


def build_forecast_insight_card(
    zone: str,
    vehicle_type: str,
    daily_holdout_series: pd.DataFrame,
    daily_future_series: pd.DataFrame,
    near_term_hourly_series: pd.DataFrame,
    hourly_profile_series: pd.DataFrame,
) -> ForecastInsightCard:
    holdout_quality = summarize_holdout_quality(daily_holdout_series)
    future_trend = summarize_future_trend(daily_future_series)
    near_term_forecast = summarize_near_term_forecast(near_term_hourly_series)
    hourly_pattern = summarize_hourly_pattern(hourly_profile_series)
    recommendation = build_operational_recommendation(
        holdout_quality,
        future_trend,
        near_term_forecast,
        hourly_pattern,
        vehicle_type,
    )

    vehicle_label = "bikes" if str(vehicle_type).strip().lower() == "bike" else "scooters"
    executive_summary = (
        f"Demand is {future_trend.direction} in {zone} for {vehicle_label}, with peak activity around "
        f"{hourly_pattern.peak_hours}. {near_term_forecast.message.capitalize()}."
    )

    reliability_text = (
        f"{holdout_quality.label} - {holdout_quality.message}"
        + (
            f" (average daily error about {holdout_quality.average_error_pct:.0f}%)."
            if holdout_quality.average_error_pct is not None
            else "."
        )
    )
    future_trend_text = f"{future_trend.label} - {future_trend.message}."
    near_term_text = f"{near_term_forecast.label} - {near_term_forecast.message}."
    peak_hours_text = f"{hourly_pattern.peak_hours}; quieter hours: {hourly_pattern.low_hours}."
    overnight_text = f"{hourly_pattern.overnight_demand} - overnight demand remains {hourly_pattern.overnight_demand.lower()}."

    return ForecastInsightCard(
        executive_summary=executive_summary,
        model_reliability=reliability_text,
        future_trend=future_trend_text,
        near_term_forecast=near_term_text,
        peak_hours=peak_hours_text,
        overnight_demand=overnight_text,
        recommended_action=recommendation,
    )


def _format_top_zone_units(dataframe: pd.DataFrame, units_column: str, top_n: int = 2) -> str:
    if dataframe is None or dataframe.empty or units_column not in dataframe.columns:
        return "None"

    parts = []
    for row in dataframe.head(top_n).itertuples(index=False):
        zone = getattr(row, "zone", "Unknown zone")
        units = int(getattr(row, units_column, 0))
        vehicle_type = getattr(row, "vehicle_type", "vehicle")
        vehicle_label = "bikes" if str(vehicle_type).strip().lower() == "bike" else "scooters"
        parts.append(f"{zone} ({units} {vehicle_label})")
    return " and ".join(parts)


def _format_top_move(transfers: pd.DataFrame) -> str:
    if transfers is None or transfers.empty:
        return "No feasible transfer was identified."

    top_move = transfers.iloc[0]
    vehicle_label = "bikes" if str(top_move["vehicle_type"]).strip().lower() == "bike" else "scooters"
    return (
        f"{int(top_move['suggested_units'])} {vehicle_label} from {top_move['from_zone']} to "
        f"{top_move['to_zone']} ({float(top_move['distance_km']):.1f} km, {str(top_move['priority']).lower()} priority)"
    )


def build_allocation_recommendation(
    shortages: pd.DataFrame,
    transfers: pd.DataFrame,
    top_shortage_text: str,
) -> str:
    shortage_zone_count = 0 if shortages is None or shortages.empty else len(shortages)

    if shortage_zone_count == 0:
        return "No urgent rebalancing is needed. Maintain normal coverage and review the next demand peak."

    if transfers is None or transfers.empty:
        return (
            "Shortages are expected, but no feasible donor transfer was found within the current matching rules. "
            "Consider staging reserve vehicles or relaxing transfer constraints."
        )

    high_priority_moves = int(transfers["priority"].eq("High").sum()) if "priority" in transfers.columns else 0
    top_move_text = _format_top_move(transfers)

    if high_priority_moves > 0:
        return f"Dispatch rebalancing immediately to the highest-risk shortage zones, starting with {top_move_text}."

    if top_shortage_text != "None":
        return f"Pre-position supply toward {top_shortage_text}. Start with {top_move_text}."

    return f"Follow the recommended transfer list, starting with {top_move_text}."


def build_allocation_insight_card(
    merged_snapshot: pd.DataFrame,
    shortages: pd.DataFrame,
    surpluses: pd.DataFrame,
    transfers: pd.DataFrame,
    snapshot_timestamp: pd.Timestamp | None,
) -> AllocationInsightCard:
    if merged_snapshot is None or merged_snapshot.empty:
        return AllocationInsightCard(
            executive_summary="No allocation snapshot is available for the current filters.",
            system_status="Unavailable - run a forecast snapshot to evaluate shortage and surplus pressure.",
            shortage_pressure="No shortage summary is available.",
            donor_supply="No donor supply summary is available.",
            transfer_plan="No transfer plan is available.",
            recommended_action="Generate or select a forecast snapshot before reviewing allocation actions.",
        )

    shortage_zone_count = 0 if shortages is None or shortages.empty else len(shortages)
    surplus_zone_count = 0 if surpluses is None or surpluses.empty else len(surpluses)
    transfer_count = 0 if transfers is None or transfers.empty else len(transfers)
    total_shortage_units = int(shortages["shortage_units"].sum()) if shortages is not None and not shortages.empty else 0
    total_surplus_units = int(surpluses["surplus_units"].sum()) if surpluses is not None and not surpluses.empty else 0
    snapshot_text = _format_hour(snapshot_timestamp) if snapshot_timestamp is not None else "this snapshot"

    top_shortage_text = _format_top_zone_units(shortages, "shortage_units")
    top_surplus_text = _format_top_zone_units(surpluses, "surplus_units")
    top_move_text = _format_top_move(transfers)

    if shortage_zone_count == 0:
        executive_summary = (
            f"At {snapshot_text}, the selected footprint is balanced to over-supplied. "
            f"No shortage-driven transfer is needed right now."
        )
        system_status = (
            f"Balanced - 0 shortage zones are flagged, while {surplus_zone_count} zones hold about "
            f"{total_surplus_units} surplus vehicles."
        )
        shortage_pressure = "No immediate shortage pressure is visible in the current forecast snapshot."
        donor_supply = f"Available spare supply is concentrated in {top_surplus_text}."
        transfer_plan = "No transfers are recommended because predicted demand stays below current available supply."
    else:
        high_priority_count = int(shortages["priority"].eq("High").sum()) if "priority" in shortages.columns else 0
        status_label = "High pressure" if high_priority_count > 0 or total_shortage_units >= 40 else "Manageable pressure"
        executive_summary = (
            f"At {snapshot_text}, shortage pressure is building across {shortage_zone_count} zones. "
            f"The system needs about {total_shortage_units} additional vehicles."
        )
        system_status = (
            f"{status_label} - {shortage_zone_count} shortage zones are flagged, with {surplus_zone_count} donor zones "
            f"holding about {total_surplus_units} surplus vehicles."
        )
        shortage_pressure = f"Top shortage pressure is concentrated in {top_shortage_text}."
        donor_supply = f"Best donor supply currently sits in {top_surplus_text}."
        if transfer_count > 0:
            transfer_plan = f"{transfer_count} transfer moves are recommended. Highest-priority move: {top_move_text}."
        else:
            transfer_plan = "Shortages are visible, but the current matching rules did not find a feasible donor transfer."

    recommendation = build_allocation_recommendation(shortages, transfers, top_shortage_text)

    return AllocationInsightCard(
        executive_summary=executive_summary,
        system_status=system_status,
        shortage_pressure=shortage_pressure,
        donor_supply=donor_supply,
        transfer_plan=transfer_plan,
        recommended_action=recommendation,
    )


def summarize_dashboard_network_outlook(forecast_frame: pd.DataFrame) -> str:
    if forecast_frame is None or forecast_frame.empty:
        return "Unavailable - dashboard forecast data is not available yet."

    daily_totals = (
        forecast_frame.assign(day=pd.to_datetime(forecast_frame["timestamp"]).dt.floor("D"))
        .groupby("day", as_index=False)["predicted_demand"]
        .sum()
        .sort_values("day")
    )

    if daily_totals.empty:
        return "Unavailable - dashboard forecast data is not available yet."

    first_value = float(daily_totals["predicted_demand"].iloc[0])
    last_value = float(daily_totals["predicted_demand"].iloc[-1])
    change_pct = ((last_value - first_value) / max(first_value, 1.0)) * 100
    avg_daily_demand = float(daily_totals["predicted_demand"].mean())

    if change_pct >= 8:
        direction = "rising"
        direction_text = f"network demand is rising by about {change_pct:.0f}% across the forecast horizon"
    elif change_pct <= -8:
        direction = "falling"
        direction_text = f"network demand is easing by about {abs(change_pct):.0f}% across the forecast horizon"
    else:
        direction = "stable"
        direction_text = "network demand is broadly stable across the forecast horizon"

    return f"{direction.title()} - {direction_text}, with average daily demand around {avg_daily_demand:.0f} trips."


def summarize_dashboard_hotspot(zone_demand_frame: pd.DataFrame) -> str:
    if zone_demand_frame is None or zone_demand_frame.empty:
        return "No hotspot summary is available."

    zone_totals = (
        zone_demand_frame.groupby("zone", as_index=False)["predicted_demand"]
        .sum()
        .sort_values("predicted_demand", ascending=False)
        .reset_index(drop=True)
    )
    total_demand = float(zone_totals["predicted_demand"].sum())
    top_row = zone_totals.iloc[0]
    top_share = (float(top_row["predicted_demand"]) / max(total_demand, 1.0)) * 100

    if len(zone_totals) > 1:
        second_row = zone_totals.iloc[1]
        return (
            f"Top hotspot - {top_row['zone']} leads the network with about {top_share:.0f}% of predicted demand, "
            f"followed by {second_row['zone']}."
        )

    return f"Top hotspot - {top_row['zone']} is the main demand center in the current dashboard scope."


def summarize_dashboard_supply_posture(
    kpis: dict[str, float | int | str],
    shortages: pd.DataFrame,
    surpluses: pd.DataFrame,
) -> str:
    shortage_count = int(kpis.get("shortage_zone_count", 0))
    surplus_count = int(kpis.get("surplus_zone_count", 0))
    utilization = float(kpis.get("utilization_proxy", 0.0))

    if shortage_count == 0:
        return (
            f"Comfortable - no shortage zones are flagged in the current dashboard snapshot, while {surplus_count} "
            f"zones still show spare supply. Utilization proxy is {utilization:.2f}."
        )

    total_shortage_units = int(shortages["shortage_units"].sum()) if shortages is not None and not shortages.empty else 0
    total_surplus_units = int(surpluses["surplus_units"].sum()) if surpluses is not None and not surpluses.empty else 0
    return (
        f"Watchlist - {shortage_count} zones are under pressure, with about {total_shortage_units} shortage units versus "
        f"{total_surplus_units} surplus units available elsewhere. Utilization proxy is {utilization:.2f}."
    )


def summarize_dashboard_vehicle_mix(vehicle_mix_frame: pd.DataFrame) -> str:
    if vehicle_mix_frame is None or vehicle_mix_frame.empty:
        return "Vehicle mix is not available."

    vehicle_mix = vehicle_mix_frame.sort_values("predicted_demand", ascending=False).reset_index(drop=True)
    total = float(vehicle_mix["predicted_demand"].sum())
    top_row = vehicle_mix.iloc[0]
    share = (float(top_row["predicted_demand"]) / max(total, 1.0)) * 100
    top_vehicle = "bikes" if str(top_row["vehicle_type"]).strip().lower() == "bike" else "scooters"

    if len(vehicle_mix) > 1:
        second_row = vehicle_mix.iloc[1]
        second_vehicle = "bikes" if str(second_row["vehicle_type"]).strip().lower() == "bike" else "scooters"
        return f"Demand mix - {top_vehicle.title()} lead with about {share:.0f}% of forecast demand, ahead of {second_vehicle}."

    return f"Demand mix - {top_vehicle.title()} carry the full dashboard forecast in the current filter scope."


def build_dashboard_recommendation(
    kpis: dict[str, float | int | str],
    zone_demand_frame: pd.DataFrame,
    vehicle_mix_frame: pd.DataFrame,
    transfers: pd.DataFrame,
) -> str:
    shortage_count = int(kpis.get("shortage_zone_count", 0))

    if shortage_count > 0 and transfers is not None and not transfers.empty:
        return f"Prioritize the busiest hotspot and execute the top transfer move first: {_format_top_move(transfers)}."

    if shortage_count > 0:
        return "Monitor the highest-demand zones closely and prepare reserve vehicles because the current dashboard snapshot shows shortage pressure."

    if zone_demand_frame is None or zone_demand_frame.empty:
        return "Maintain normal operations until more forecast data is available."

    top_zone = (
        zone_demand_frame.groupby("zone")["predicted_demand"].sum().sort_values(ascending=False).index[0]
        if not zone_demand_frame.empty
        else "the top hotspot"
    )
    top_vehicle = (
        vehicle_mix_frame.sort_values("predicted_demand", ascending=False).iloc[0]["vehicle_type"]
        if vehicle_mix_frame is not None and not vehicle_mix_frame.empty
        else "scooter"
    )
    vehicle_label = "bikes" if str(top_vehicle).strip().lower() == "bike" else "scooters"
    return f"Keep normal citywide coverage and pre-position extra {vehicle_label} around {top_zone} ahead of the next peak window."


def build_dashboard_insight_card(
    forecast_frame: pd.DataFrame,
    zone_demand_frame: pd.DataFrame,
    vehicle_mix_frame: pd.DataFrame,
    kpis: dict[str, float | int | str],
    shortages: pd.DataFrame,
    surpluses: pd.DataFrame,
    transfers: pd.DataFrame,
) -> DashboardInsightCard:
    if forecast_frame is None or forecast_frame.empty:
        return DashboardInsightCard(
            executive_summary="Dashboard insight is unavailable because no forecast data is loaded for the current filters.",
            network_outlook="Unavailable - generate or load forecast data first.",
            hotspot_summary="No hotspot summary is available.",
            supply_posture="No supply posture summary is available.",
            vehicle_mix="Vehicle mix is not available.",
            recommended_action="Load forecast data before reviewing network-level actions.",
        )

    top_zone = str(kpis.get("top_zone", "N/A"))
    average_hourly_demand = float(kpis.get("average_hourly_demand", 0.0))
    total_predicted_demand = float(kpis.get("total_predicted_demand", 0.0))
    executive_summary = (
        f"The dashboard points to {top_zone} as the main hotspot, with average hourly demand around "
        f"{average_hourly_demand:.0f} and roughly {total_predicted_demand:.0f} predicted trips in the selected horizon."
    )

    network_outlook = summarize_dashboard_network_outlook(forecast_frame)
    hotspot_summary = summarize_dashboard_hotspot(zone_demand_frame)
    supply_posture = summarize_dashboard_supply_posture(kpis, shortages, surpluses)
    vehicle_mix = summarize_dashboard_vehicle_mix(vehicle_mix_frame)
    recommendation = build_dashboard_recommendation(kpis, zone_demand_frame, vehicle_mix_frame, transfers)

    return DashboardInsightCard(
        executive_summary=executive_summary,
        network_outlook=network_outlook,
        hotspot_summary=hotspot_summary,
        supply_posture=supply_posture,
        vehicle_mix=vehicle_mix,
        recommended_action=recommendation,
    )
