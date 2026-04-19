from __future__ import annotations

import pandas as pd
import streamlit as st

from src.config import (
    APP_SUBTITLE,
    APP_TITLE,
    DEFAULT_FORECAST_HOURS,
    DEFAULT_HISTORY_DAYS,
    DEFAULT_RANDOM_SEED,
    ensure_project_dirs,
    iter_zone_names,
)
from src.data.loader import (
    load_csv_dataset,
    load_latest_dataset_snapshot,
    load_latest_synthetic_dataset_snapshot,
    load_latest_uploaded_dataset_snapshot,
    persist_dataset_snapshot,
)
from src.data.synthetic_generator import SyntheticGenerationConfig, generate_synthetic_baku_data
from src.models.predictor import aggregate_daily_forecast, forecast_future_demand
from src.models.registry import default_model_key, list_available_models
from src.models.trainer import load_latest_model_artifact, train_demand_model
from src.optimization.rebalancer import build_rebalancing_plan, latest_availability_snapshot
from src.utils.time_utils import format_timestamp
from src.visualization.charts import (
    build_allocation_balance_chart,
    build_daily_forecast_chart,
    build_feature_importance_chart,
    build_hour_profile_chart,
    build_hourly_forecast_chart,
    build_vehicle_mix_chart,
    build_zone_demand_chart,
)
from src.visualization.dashboard import compute_dashboard_kpis
from src.visualization.insights import (
    build_allocation_insight_card,
    build_dashboard_insight_card,
    build_forecast_insight_card,
)
from src.visualization.maps import build_demand_heatmap


st.set_page_config(page_title=APP_TITLE, layout="wide")
ensure_project_dirs()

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

DAILY_FORECAST_COLUMNS = [
    "timestamp",
    "zone",
    "vehicle_type",
    "predicted_demand",
    "available_vehicles",
]

HEATMAP_COLUMNS = [
    "timestamp",
    "zone",
    "vehicle_type",
    "latitude",
    "longitude",
    "available_vehicles",
    "map_value",
]


def empty_frame(columns: list[str] | None = None) -> pd.DataFrame:
    return pd.DataFrame(columns=columns or [])


def ensure_bootstrap_dataset() -> None:
    if st.session_state.dataset is not None:
        return

    with st.spinner("No saved dataset was found, so the app is generating the initial synthetic Baku dataset once..."):
        st.session_state.dataset = generate_synthetic_baku_data(
            SyntheticGenerationConfig(history_days=DEFAULT_HISTORY_DAYS, seed=DEFAULT_RANDOM_SEED)
        )
    st.session_state.data_source = "Saved synthetic dataset"
    st.session_state.warnings.append(
        "No saved dataset was found, so the app generated the synthetic Baku seed once and saved it for future runs."
    )


def initialize_state() -> None:
    if "warnings" not in st.session_state:
        st.session_state.warnings = []
    if "dataset" not in st.session_state:
        st.session_state.dataset = load_latest_dataset_snapshot()
    if "data_source" not in st.session_state:
        if load_latest_uploaded_dataset_snapshot() is not None:
            st.session_state.data_source = "Saved uploaded dataset"
        elif load_latest_synthetic_dataset_snapshot() is not None:
            st.session_state.data_source = "Saved synthetic dataset"
        else:
            st.session_state.data_source = "No dataset loaded"
    if "model_artifact" not in st.session_state:
        model_load_result = load_latest_model_artifact()
        st.session_state.model_artifact = model_load_result.artifact
        if model_load_result.message:
            st.session_state.warnings.append(model_load_result.message)
    if "future_forecast" not in st.session_state:
        st.session_state.future_forecast = empty_frame(FORECAST_COLUMNS)
    if "daily_forecast" not in st.session_state:
        st.session_state.daily_forecast = empty_frame(DAILY_FORECAST_COLUMNS)
    if "forecast_horizon" not in st.session_state:
        st.session_state.forecast_horizon = DEFAULT_FORECAST_HOURS
    if "selected_heatmap_timestamp" not in st.session_state:
        st.session_state.selected_heatmap_timestamp = None


def reset_model_state() -> None:
    st.session_state.model_artifact = None
    st.session_state.future_forecast = empty_frame(FORECAST_COLUMNS)
    st.session_state.daily_forecast = empty_frame(DAILY_FORECAST_COLUMNS)


def refresh_forecasts(horizon_hours: int) -> None:
    if st.session_state.model_artifact is None or st.session_state.dataset is None:
        st.session_state.future_forecast = empty_frame(FORECAST_COLUMNS)
        st.session_state.daily_forecast = empty_frame(DAILY_FORECAST_COLUMNS)
        st.session_state.forecast_horizon = horizon_hours
        return

    st.session_state.future_forecast = forecast_future_demand(
        st.session_state.model_artifact,
        st.session_state.dataset,
        horizon_hours=horizon_hours,
    )
    st.session_state.daily_forecast = aggregate_daily_forecast(st.session_state.future_forecast)
    st.session_state.forecast_horizon = horizon_hours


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
    frames = []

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

    return pd.concat(frames, ignore_index=True).sort_values(["series", "timestamp"]).reset_index(drop=True) if frames else empty_frame(["timestamp", "value", "series"])


def build_hourly_profile_frame(artifact: dict | None, zone: str | None, vehicle_type: str | None) -> pd.DataFrame:
    if artifact is None:
        return empty_frame(["hour", "value", "series"])

    holdout = entity_frame(artifact.get("test_predictions"), zone, vehicle_type)
    if holdout.empty:
        return empty_frame(["hour", "value", "series"])

    holdout["hour"] = pd.to_datetime(holdout["timestamp"]).dt.hour
    actual_profile = holdout.groupby("hour", as_index=False)["actual_demand"].mean().rename(columns={"actual_demand": "value"})
    actual_profile["series"] = "Average actual"
    predicted_profile = holdout.groupby("hour", as_index=False)["predicted_demand"].mean().rename(columns={"predicted_demand": "value"})
    predicted_profile["series"] = "Average predicted"

    return pd.concat([actual_profile, predicted_profile], ignore_index=True).sort_values(["series", "hour"]).reset_index(drop=True)


initialize_state()
ensure_bootstrap_dataset()

if (
    st.session_state.dataset is not None
    and st.session_state.model_artifact is not None
    and st.session_state.future_forecast.empty
):
    try:
        refresh_forecasts(st.session_state.forecast_horizon)
    except Exception as exc:
        st.session_state.model_artifact = None
        st.session_state.future_forecast = empty_frame(FORECAST_COLUMNS)
        st.session_state.daily_forecast = empty_frame(DAILY_FORECAST_COLUMNS)
        st.session_state.warnings.append(
            f"Saved model artifact could not be used for forecasting in the current environment ({exc}). Please retrain the model."
        )

st.markdown(
    """
    <style>
    div[data-testid="stMetric"] { background: black; border: 1px solid #e2e8f0; padding: 0.8rem; border-radius: 0.9rem; }
    .block-container { padding-top: 1.3rem; padding-bottom: 2rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

dataset = st.session_state.dataset
zone_options = sorted(dataset["zone"].unique().tolist()) if dataset is not None else list(iter_zone_names())
vehicle_options = sorted(dataset["vehicle_type"].unique().tolist()) if dataset is not None else ["scooter", "bike"]
available_models = list_available_models()
model_options = {spec.label: spec.key for spec in available_models}

with st.sidebar:
    st.header("Controls")
    if "sidebar_data_source" not in st.session_state:
        st.session_state.sidebar_data_source = "Load saved latest dataset" if st.session_state.dataset is not None else "Synthetic Baku seed"
    data_source = st.radio(
        "Data source",
        ["Synthetic Baku seed", "Upload CSV", "Load saved latest dataset"],
        key="sidebar_data_source",
    )

    if data_source == "Synthetic Baku seed":
        history_days = st.slider("History days", min_value=30, max_value=180, value=DEFAULT_HISTORY_DAYS, step=15)
        seed = st.number_input("Random seed", min_value=1, max_value=9999, value=DEFAULT_RANDOM_SEED)
        synthetic_dataset = load_latest_synthetic_dataset_snapshot()
        if synthetic_dataset is not None:
            st.caption("Saved synthetic seed data already exists and will be reused instead of regenerated.")
        if st.button("Use synthetic data", use_container_width=True):
            if synthetic_dataset is None:
                st.session_state.dataset = generate_synthetic_baku_data(
                    SyntheticGenerationConfig(history_days=history_days, seed=int(seed))
                )
                st.session_state.warnings = ["Generated the synthetic Baku seed data and saved it for future runs."]
            else:
                st.session_state.dataset = synthetic_dataset
                st.session_state.warnings = ["Loaded the saved synthetic Baku seed data."]
            st.session_state.data_source = "Saved synthetic dataset"
            reset_model_state()
            st.rerun()

    if data_source == "Upload CSV":
        uploaded_file = st.file_uploader("Upload micromobility CSV", type=["csv"])
        if st.button("Load uploaded CSV", use_container_width=True):
            if uploaded_file is None:
                st.warning("Upload a CSV file first.")
            else:
                result = load_csv_dataset(uploaded_file, dataset_name=uploaded_file.name)
                if result.errors:
                    st.error(" ".join(result.errors))
                else:
                    st.session_state.dataset = result.data
                    st.session_state.data_source = "Uploaded dataset"
                    st.session_state.warnings = result.warnings
                    persist_dataset_snapshot(result.data, source_name="uploaded_baku", synthetic=False)
                    reset_model_state()
                    st.rerun()

    if data_source == "Load saved latest dataset" and st.button("Load latest saved dataset", use_container_width=True):
        latest_dataset = load_latest_dataset_snapshot()
        if latest_dataset is None or latest_dataset.empty:
            st.warning("No saved dataset was found yet.")
        else:
            st.session_state.dataset = latest_dataset
            st.session_state.data_source = "Saved latest dataset"
            st.session_state.warnings = ["Loaded the latest saved dataset snapshot."]
            reset_model_state()
            st.rerun()

    dataset = st.session_state.dataset
    zone_options = sorted(dataset["zone"].unique().tolist()) if dataset is not None else zone_options
    vehicle_options = sorted(dataset["vehicle_type"].unique().tolist()) if dataset is not None else vehicle_options

    selected_vehicle_types = st.multiselect("Vehicle types", options=vehicle_options, default=vehicle_options)
    selected_zones = st.multiselect("Zones", options=zone_options, default=zone_options)
    forecast_horizon = st.slider("Forecast horizon (hours)", min_value=24, max_value=168, step=12, value=st.session_state.forecast_horizon)
    selected_model_label = st.selectbox("Model", options=list(model_options.keys()), index=list(model_options.values()).index(default_model_key()) if default_model_key() in model_options.values() else 0)
    demand_view = st.radio("Heatmap view", ["Observed demand", "Predicted demand"], horizontal=False)
    heatmap_candidate_frame = filtered_frame(dataset, selected_zones, selected_vehicle_types)
    if demand_view == "Predicted demand" and st.session_state.model_artifact is not None:
        predicted_candidates = pd.concat(
            [
                filtered_frame(st.session_state.model_artifact.get("test_predictions"), selected_zones, selected_vehicle_types),
                filtered_frame(st.session_state.future_forecast, selected_zones, selected_vehicle_types),
            ],
            ignore_index=True,
        )
        if not predicted_candidates.empty:
            heatmap_candidate_frame = predicted_candidates
    heatmap_options = sorted(pd.to_datetime(heatmap_candidate_frame["timestamp"]).unique().tolist()) if not heatmap_candidate_frame.empty else []
    if heatmap_options:
        default_heatmap = heatmap_options[-1]
        if st.session_state.selected_heatmap_timestamp not in heatmap_options:
            st.session_state.selected_heatmap_timestamp = default_heatmap
        st.session_state.selected_heatmap_timestamp = st.selectbox(
            "Date / time slice",
            options=heatmap_options,
            index=heatmap_options.index(st.session_state.selected_heatmap_timestamp),
            format_func=format_timestamp,
        )

    if st.button("Train / Retrain model", use_container_width=True, disabled=dataset is None or dataset.empty):
        try:
            with st.spinner("Training the demand model and generating forecasts..."):
                training_result = train_demand_model(dataset, model_options[selected_model_label])
                st.session_state.model_artifact = training_result.artifact
                refresh_forecasts(forecast_horizon)
            st.success("Model training completed.")
        except Exception as exc:  # pragma: no cover - Streamlit UX safeguard
            st.error(f"Training failed: {exc}")

if forecast_horizon != st.session_state.forecast_horizon:
    refresh_forecasts(forecast_horizon)

dataset = st.session_state.dataset
model_artifact = st.session_state.model_artifact
future_forecast = st.session_state.future_forecast
daily_forecast = st.session_state.daily_forecast

st.title(APP_TITLE)
st.caption(APP_SUBTITLE)

if dataset is None or dataset.empty:
    st.info("No dataset is loaded yet. Use the sidebar to generate synthetic Baku data or upload a CSV to start the MVP workflow.")
    st.stop()

filtered_dataset_view = filtered_frame(dataset, selected_zones, selected_vehicle_types)
latest_actuals = latest_availability_snapshot(filtered_dataset_view)

forecast_zone_options = selected_zones if selected_zones else zone_options
forecast_vehicle_options = selected_vehicle_types if selected_vehicle_types else vehicle_options

if "forecast_focus_zone" not in st.session_state or st.session_state.forecast_focus_zone not in forecast_zone_options:
    st.session_state.forecast_focus_zone = forecast_zone_options[0] if forecast_zone_options else None
if "forecast_focus_vehicle_type" not in st.session_state or st.session_state.forecast_focus_vehicle_type not in forecast_vehicle_options:
    st.session_state.forecast_focus_vehicle_type = forecast_vehicle_options[0] if forecast_vehicle_options else None

selected_forecast_zone = st.session_state.forecast_focus_zone
selected_forecast_vehicle_type = st.session_state.forecast_focus_vehicle_type

near_term_window_options = [hours for hours in (24, 48) if hours <= forecast_horizon]
if not near_term_window_options:
    near_term_window_options = [forecast_horizon]

if "forecast_near_term_hours" not in st.session_state or st.session_state.forecast_near_term_hours not in near_term_window_options:
    st.session_state.forecast_near_term_hours = near_term_window_options[0]

status_cols = st.columns(4)
status_cols[0].metric("Rows", f"{len(dataset):,}")
status_cols[1].metric("Zones", dataset['zone'].nunique())
status_cols[2].metric("Date range", f"{dataset['timestamp'].min():%Y-%m-%d} to {dataset['timestamp'].max():%Y-%m-%d}")
status_cols[3].metric("Model status", model_artifact["model_label"] if model_artifact else "Not trained")

if st.session_state.warnings:
    with st.expander("Validation notes and assumptions"):
        for warning in st.session_state.warnings:
            st.write(f"- {warning}")

if demand_view == "Observed demand":
    heatmap_source = filtered_dataset_view.copy()
    heatmap_source["map_value"] = heatmap_source["trip_count"]
else:
    holdout_source = model_artifact.get("test_predictions") if model_artifact else empty_frame(FORECAST_COLUMNS)
    if holdout_source is None:
        holdout_source = empty_frame(FORECAST_COLUMNS)
    predicted_source = pd.concat(
        [
            filtered_frame(holdout_source, selected_zones, selected_vehicle_types),
            filtered_frame(future_forecast, selected_zones, selected_vehicle_types),
        ],
        ignore_index=True,
    )
    heatmap_source = predicted_source.copy()
    heatmap_source["map_value"] = heatmap_source.get("predicted_demand", 0)

heatmap_timestamps = sorted(pd.to_datetime(heatmap_source["timestamp"]).unique().tolist()) if not heatmap_source.empty else []
selected_heatmap_timestamp = st.session_state.selected_heatmap_timestamp if st.session_state.selected_heatmap_timestamp in heatmap_timestamps else (heatmap_timestamps[-1] if heatmap_timestamps else None)
heatmap_slice = heatmap_source[heatmap_source["timestamp"].eq(selected_heatmap_timestamp)].copy() if selected_heatmap_timestamp is not None else empty_frame(HEATMAP_COLUMNS)

st.plotly_chart(
    build_demand_heatmap(
        heatmap_slice,
        demand_column="map_value",
        title=f"Baku demand heatmap | {demand_view} | {format_timestamp(selected_heatmap_timestamp)}",
        demand_label="Predicted Demand" if demand_view == "Predicted demand" else "Observed Demand",
    ),
    use_container_width=True,
    key="heatmap_main",
)

heatmap_tab, forecast_tab, allocation_tab, metrics_tab, dashboard_tab = st.tabs(["Heatmap", "Forecast", "Allocation", "Metrics", "Dashboard"])

with heatmap_tab:
    if heatmap_slice.empty:
        st.info("No heatmap rows are available for the current filters and time slice.")
    else:
        st.dataframe(
            heatmap_slice[["zone", "vehicle_type", "map_value", "available_vehicles"]].rename(columns={"map_value": "demand_value"}),
            use_container_width=True,
            hide_index=True,
        )

with forecast_tab:
    scope_col_1, scope_col_2, scope_col_3 = st.columns(3)
    scope_col_1.selectbox(
        "Forecast zone",
        options=forecast_zone_options,
        key="forecast_focus_zone",
    )
    scope_col_2.selectbox(
        "Forecast vehicle type",
        options=forecast_vehicle_options,
        key="forecast_focus_vehicle_type",
    )
    scope_col_3.selectbox(
        "Near-term hourly window",
        options=near_term_window_options,
        key="forecast_near_term_hours",
    )

    selected_forecast_zone = st.session_state.forecast_focus_zone
    selected_forecast_vehicle_type = st.session_state.forecast_focus_vehicle_type
    selected_near_term_hours = st.session_state.forecast_near_term_hours

    daily_holdout_series = build_holdout_daily_frame(model_artifact, selected_forecast_zone, selected_forecast_vehicle_type)
    daily_future_series = build_future_daily_frame(future_forecast, selected_forecast_zone, selected_forecast_vehicle_type)
    near_term_hourly_series = build_near_term_hourly_frame(
        dataset,
        future_forecast,
        selected_forecast_zone,
        selected_forecast_vehicle_type,
        selected_near_term_hours,
    )
    hourly_profile_series = build_hourly_profile_frame(model_artifact, selected_forecast_zone, selected_forecast_vehicle_type)
    forecast_insight_card = build_forecast_insight_card(
        zone=selected_forecast_zone,
        vehicle_type=selected_forecast_vehicle_type,
        daily_holdout_series=daily_holdout_series,
        daily_future_series=daily_future_series,
        near_term_hourly_series=near_term_hourly_series,
        hourly_profile_series=hourly_profile_series,
    )

    st.caption(
        "Daily views are used for evaluation and trend reading. The detailed hourly chart is limited to the near-term window so operators can read the forecast without multi-week clutter."
    )

    with st.container(border=True):
        st.subheader("Key Insights")
        st.caption(forecast_insight_card.executive_summary)
        st.markdown(f"- **Model reliability:** {forecast_insight_card.model_reliability}")
        st.markdown(f"- **Future trend:** {forecast_insight_card.future_trend}")
        st.markdown(f"- **Near-term forecast:** {forecast_insight_card.near_term_forecast}")
        st.markdown(f"- **Peak hours:** {forecast_insight_card.peak_hours}")
        st.markdown(f"- **Overnight demand:** {forecast_insight_card.overnight_demand}")
        st.markdown(f"- **Recommended action:** {forecast_insight_card.recommended_action}")

    forecast_col_1, forecast_col_2 = st.columns(2)
    forecast_col_1.plotly_chart(
        build_daily_forecast_chart(
            daily_holdout_series,
            f"Daily holdout evaluation | {selected_forecast_zone} | {selected_forecast_vehicle_type.title()}",
        ),
        use_container_width=True,
        key="forecast_daily_holdout",
    )
    forecast_col_2.plotly_chart(
        build_daily_forecast_chart(
            daily_future_series,
            f"Daily future trend | {selected_forecast_zone} | {selected_forecast_vehicle_type.title()}",
        ),
        use_container_width=True,
        key="forecast_daily_future",
    )

    forecast_col_3, forecast_col_4 = st.columns(2)
    forecast_col_3.plotly_chart(
        build_hourly_forecast_chart(
            near_term_hourly_series,
            f"Near-term hourly view ({selected_near_term_hours}h) | {selected_forecast_zone} | {selected_forecast_vehicle_type.title()}",
        ),
        use_container_width=True,
        key="forecast_hourly_near_term",
    )
    forecast_col_4.plotly_chart(
        build_hour_profile_chart(
            hourly_profile_series,
            "value",
            f"Average demand by hour of day | {selected_forecast_zone} | {selected_forecast_vehicle_type.title()}",
        ),
        use_container_width=True,
        key="forecast_hourly_profile",
    )

with allocation_tab:
    allocation_timestamps = sorted(pd.to_datetime(future_forecast["timestamp"]).unique().tolist()) if not future_forecast.empty else []
    selected_allocation_timestamp = st.selectbox("Forecast snapshot for rebalancing", options=allocation_timestamps, format_func=format_timestamp) if allocation_timestamps else None
    allocation_snapshot = future_forecast[future_forecast["timestamp"].eq(selected_allocation_timestamp)] if selected_allocation_timestamp is not None else empty_frame()
    allocation_snapshot = filtered_frame(allocation_snapshot, selected_zones, selected_vehicle_types)
    plan = build_rebalancing_plan(allocation_snapshot, latest_actuals)
    allocation_insight_card = build_allocation_insight_card(
        merged_snapshot=plan.merged_snapshot,
        shortages=plan.shortages,
        surpluses=plan.surpluses,
        transfers=plan.transfers,
        snapshot_timestamp=selected_allocation_timestamp,
    )

    alloc_cols = st.columns(3)
    alloc_cols[0].metric("Shortage zones", len(plan.shortages))
    alloc_cols[1].metric("Surplus zones", len(plan.surpluses))
    alloc_cols[2].metric("Recommended transfers", len(plan.transfers))
    with st.container(border=True):
        st.subheader("Operational Summary")
        st.caption(allocation_insight_card.executive_summary)
        st.markdown(f"- **System status:** {allocation_insight_card.system_status}")
        st.markdown(f"- **Shortage pressure:** {allocation_insight_card.shortage_pressure}")
        st.markdown(f"- **Donor supply:** {allocation_insight_card.donor_supply}")
        st.markdown(f"- **Transfer plan:** {allocation_insight_card.transfer_plan}")
        st.markdown(f"- **Recommended action:** {allocation_insight_card.recommended_action}")
    st.plotly_chart(
        build_allocation_balance_chart(plan.merged_snapshot, "Predicted shortage vs surplus by zone"),
        use_container_width=True,
        key="allocation_balance",
    )
    if plan.transfers.empty:
        st.info("No transfer moves are recommended for this snapshot because the selected zones are balanced or already over-supplied.")
    else:
        st.dataframe(plan.transfers, use_container_width=True, hide_index=True)

with metrics_tab:
    if model_artifact is None:
        st.info("Train a model to see holdout metrics, benchmark comparison, and feature importance.")
    else:
        metric_cols = st.columns(4)
        metric_cols[0].metric("MAE", f"{model_artifact['metrics']['mae']:.2f}")
        metric_cols[1].metric("RMSE", f"{model_artifact['metrics']['rmse']:.2f}")
        metric_cols[2].metric("MAPE", f"{model_artifact['metrics']['mape']:.2f}%")
        metric_cols[3].metric("R2", f"{model_artifact['metrics']['r2']:.3f}")
        st.caption(
            f"Model: {model_artifact['model_label']} | Train/Test rows: {model_artifact['train_size']:,}/{model_artifact['test_size']:,} | Latest run: {format_timestamp(model_artifact['trained_at'])}"
        )
        comparison_frame = pd.DataFrame(
            [
                {"model": "Selected model", **model_artifact["metrics"]},
                {"model": "Naive lag-1 baseline", **model_artifact["benchmark_metrics"]},
            ]
        )
        st.dataframe(comparison_frame, use_container_width=True, hide_index=True)
        st.plotly_chart(
            build_feature_importance_chart(model_artifact["feature_importance"], "Top feature importance"),
            use_container_width=True,
            key="metrics_feature_importance",
        )

with dashboard_tab:
    dashboard_forecast = filtered_frame(future_forecast, selected_zones, selected_vehicle_types)
    dashboard_plan = build_rebalancing_plan(
        dashboard_forecast[dashboard_forecast["timestamp"].eq(dashboard_forecast["timestamp"].min())] if not dashboard_forecast.empty else empty_frame(),
        latest_actuals,
    )
    kpis = compute_dashboard_kpis(dashboard_forecast, latest_actuals, dashboard_plan.shortages, dashboard_plan.surpluses)
    kpi_cols = st.columns(6)
    kpi_cols[0].metric("Total predicted demand", kpis["total_predicted_demand"])
    kpi_cols[1].metric("Top demand zone", kpis["top_zone"])
    kpi_cols[2].metric("Average hourly demand", kpis["average_hourly_demand"])
    kpi_cols[3].metric("Utilization proxy", kpis["utilization_proxy"])
    kpi_cols[4].metric("Shortage zones", kpis["shortage_zone_count"])
    kpi_cols[5].metric("Surplus zones", kpis["surplus_zone_count"])

    zone_demand_frame = dashboard_forecast.groupby(["zone", "vehicle_type"], as_index=False)["predicted_demand"].sum()
    vehicle_mix_frame = dashboard_forecast.groupby("vehicle_type", as_index=False)["predicted_demand"].sum()
    dashboard_insight_card = build_dashboard_insight_card(
        forecast_frame=dashboard_forecast,
        zone_demand_frame=zone_demand_frame,
        vehicle_mix_frame=vehicle_mix_frame,
        kpis=kpis,
        shortages=dashboard_plan.shortages,
        surpluses=dashboard_plan.surpluses,
        transfers=dashboard_plan.transfers,
    )
    with st.container(border=True):
        st.subheader("Dashboard Summary")
        st.caption(dashboard_insight_card.executive_summary)
        st.markdown(f"- **Network outlook:** {dashboard_insight_card.network_outlook}")
        st.markdown(f"- **Top hotspot:** {dashboard_insight_card.hotspot_summary}")
        st.markdown(f"- **Supply posture:** {dashboard_insight_card.supply_posture}")
        st.markdown(f"- **Vehicle mix:** {dashboard_insight_card.vehicle_mix}")
        st.markdown(f"- **Recommended action:** {dashboard_insight_card.recommended_action}")

    dashboard_col_1, dashboard_col_2 = st.columns(2)
    dashboard_col_1.plotly_chart(
        build_zone_demand_chart(zone_demand_frame, "predicted_demand", "Predicted demand by zone"),
        use_container_width=True,
        key="dashboard_zone_demand",
    )
    dashboard_col_2.plotly_chart(
        build_vehicle_mix_chart(vehicle_mix_frame, "predicted_demand", "Demand by vehicle type"),
        use_container_width=True,
        key="dashboard_vehicle_mix",
    )

    dashboard_col_3, dashboard_col_4 = st.columns(2)
    hourly_profile = (
        dashboard_forecast.assign(
            hour=pd.to_datetime(dashboard_forecast["timestamp"]).dt.hour,
            series=dashboard_forecast["vehicle_type"].str.title(),
            value=dashboard_forecast["predicted_demand"],
        )
        .groupby(["hour", "series"], as_index=False)["value"]
        .mean()
    )
    dashboard_col_3.plotly_chart(
        build_hour_profile_chart(hourly_profile, "value", "Average demand by hour"),
        use_container_width=True,
        key="dashboard_hour_profile",
    )
    dashboard_col_4.plotly_chart(
        build_hourly_forecast_chart(
            near_term_hourly_series,
            f"Near-term trend overview | {selected_forecast_zone} | {selected_forecast_vehicle_type.title()}",
        ),
        use_container_width=True,
        key="dashboard_trend_overview",
    )

with st.expander("Dataset preview"):
    st.dataframe(filtered_dataset_view.tail(200), use_container_width=True, hide_index=True)
