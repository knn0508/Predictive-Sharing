from __future__ import annotations

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder


def build_preprocessor(numeric_features: list[str], categorical_features: list[str]) -> ColumnTransformer:
    numeric_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
        ]
    )
    categorical_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("encoder", OneHotEncoder(handle_unknown="ignore")),
        ]
    )
    return ColumnTransformer(
        transformers=[
            ("numeric", numeric_pipeline, numeric_features),
            ("categorical", categorical_pipeline, categorical_features),
        ]
    )


def time_based_train_test_split(dataframe: pd.DataFrame, test_fraction: float = 0.2) -> tuple[pd.DataFrame, pd.DataFrame]:
    ordered = dataframe.sort_values("timestamp").reset_index(drop=True)
    if len(ordered) < 50:
        raise ValueError("At least 50 engineered rows are required to train a stable forecasting model.")

    split_index = int(len(ordered) * (1 - test_fraction))
    split_index = min(max(split_index, 1), len(ordered) - 1)
    train_frame = ordered.iloc[:split_index].copy()
    test_frame = ordered.iloc[split_index:].copy()
    return train_frame, test_frame

