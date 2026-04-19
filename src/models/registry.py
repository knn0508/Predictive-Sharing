from __future__ import annotations

from dataclasses import dataclass

from sklearn.ensemble import RandomForestRegressor


@dataclass(frozen=True)
class ModelSpec:
    key: str
    label: str
    description: str


def list_available_models() -> list[ModelSpec]:
    models = [
        ModelSpec("random_forest", "Random Forest", "Fast and reliable tree ensemble baseline."),
    ]

    try:
        import xgboost  # noqa: F401

        models.insert(
            0,
            ModelSpec("xgboost", "XGBoost", "Preferred gradient boosting model when the optional dependency is installed."),
        )
    except ImportError:
        pass

    try:
        import lightgbm  # noqa: F401

        if not any(spec.key == "lightgbm" for spec in models):
            models.append(
                ModelSpec("lightgbm", "LightGBM", "Alternative boosting model when LightGBM is installed locally."),
            )
    except ImportError:
        pass

    return models


def default_model_key() -> str:
    return list_available_models()[0].key


def model_label(model_key: str) -> str:
    return next((spec.label for spec in list_available_models() if spec.key == model_key), model_key)


def create_estimator(model_key: str, random_state: int = 42):
    if model_key == "random_forest":
        return RandomForestRegressor(
            n_estimators=260,
            max_depth=18,
            min_samples_leaf=2,
            min_samples_split=4,
            n_jobs=1,
            random_state=random_state,
        )

    if model_key == "xgboost":
        from xgboost import XGBRegressor

        return XGBRegressor(
            n_estimators=360,
            learning_rate=0.06,
            max_depth=8,
            subsample=0.85,
            colsample_bytree=0.85,
            objective="reg:squarederror",
            reg_lambda=1.0,
            n_jobs=1,
            random_state=random_state,
        )

    if model_key == "lightgbm":
        from lightgbm import LGBMRegressor

        return LGBMRegressor(
            n_estimators=360,
            learning_rate=0.06,
            max_depth=10,
            subsample=0.9,
            colsample_bytree=0.85,
            n_jobs=1,
            random_state=random_state,
        )

    raise ValueError(f"Unsupported model key: {model_key}")
