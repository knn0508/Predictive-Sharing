from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


def calculate_regression_metrics(y_true: pd.Series | np.ndarray, y_pred: pd.Series | np.ndarray) -> dict[str, float]:
    true_values = np.asarray(y_true, dtype=float)
    predicted_values = np.asarray(y_pred, dtype=float)
    denominator = np.clip(np.abs(true_values), a_min=1.0, a_max=None)

    return {
        "mae": float(mean_absolute_error(true_values, predicted_values)),
        "rmse": float(np.sqrt(mean_squared_error(true_values, predicted_values))),
        "mape": float(np.mean(np.abs((true_values - predicted_values) / denominator)) * 100),
        "r2": float(r2_score(true_values, predicted_values)),
    }


def extract_feature_importance(model_pipeline, top_n: int = 15) -> pd.DataFrame:
    model = model_pipeline.named_steps["model"]
    if not hasattr(model, "feature_importances_"):
        return pd.DataFrame(columns=["feature", "importance"])

    preprocessor = model_pipeline.named_steps["preprocessor"]
    feature_names = preprocessor.get_feature_names_out()
    importances = np.asarray(model.feature_importances_)

    importance_frame = pd.DataFrame(
        {
            "feature": feature_names,
            "importance": importances,
        }
    )
    importance_frame["feature"] = (
        importance_frame["feature"]
        .str.replace("numeric__", "", regex=False)
        .str.replace("categorical__", "", regex=False)
    )
    return importance_frame.sort_values("importance", ascending=False).head(top_n).reset_index(drop=True)
