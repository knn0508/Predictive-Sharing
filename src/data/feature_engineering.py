from __future__ import annotations

import pandas as pd

from src.data.schema import GROUP_COLUMNS, MODEL_FEATURE_COLUMNS, MODEL_NUMERIC_FEATURES, TARGET_COLUMN


def add_time_features(dataframe: pd.DataFrame) -> pd.DataFrame:
    feature_frame = dataframe.copy()
    feature_frame["hour"] = feature_frame["timestamp"].dt.hour
    feature_frame["day_of_week"] = feature_frame["timestamp"].dt.dayofweek
    feature_frame["is_weekend"] = (feature_frame["day_of_week"] >= 5).astype(int)
    feature_frame["day"] = feature_frame["timestamp"].dt.day
    feature_frame["month"] = feature_frame["timestamp"].dt.month
    return feature_frame


def create_modeling_dataset(dataframe: pd.DataFrame) -> pd.DataFrame:
    feature_frame = add_time_features(dataframe).sort_values(["zone", "vehicle_type", "timestamp"]).reset_index(drop=True)
    group_series = feature_frame.groupby(GROUP_COLUMNS, sort=False)[TARGET_COLUMN]

    feature_frame["lag_1"] = group_series.shift(1)
    feature_frame["lag_24"] = group_series.shift(24)
    feature_frame["rolling_mean_3"] = group_series.transform(lambda values: values.shift(1).rolling(window=3, min_periods=1).mean())
    feature_frame["rolling_mean_24"] = group_series.transform(lambda values: values.shift(1).rolling(window=24, min_periods=1).mean())

    feature_frame["lag_24"] = feature_frame["lag_24"].fillna(feature_frame["lag_1"])
    feature_frame["rolling_mean_24"] = feature_frame["rolling_mean_24"].fillna(feature_frame["rolling_mean_3"])
    feature_frame["demand_trend_24"] = feature_frame["rolling_mean_3"] - feature_frame["rolling_mean_24"]

    feature_frame = feature_frame.dropna(subset=["lag_1"]).reset_index(drop=True)
    feature_frame[MODEL_NUMERIC_FEATURES] = feature_frame[MODEL_NUMERIC_FEATURES].fillna(0)
    return feature_frame


def modeling_frame(dataframe: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    engineered = create_modeling_dataset(dataframe)
    return engineered[MODEL_FEATURE_COLUMNS], engineered[TARGET_COLUMN]
