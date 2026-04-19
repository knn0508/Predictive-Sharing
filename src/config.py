from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import tempfile
from typing import Iterable
from zoneinfo import ZoneInfo


ROOT_DIR = Path(__file__).resolve().parents[1]
IS_VERCEL = bool(os.environ.get("VERCEL"))


def _runtime_root_dir() -> Path:
    configured_root = os.environ.get("PROJECT_ALPHA_RUNTIME_DIR")
    if configured_root:
        return Path(configured_root).expanduser().resolve()
    if IS_VERCEL:
        return Path(tempfile.gettempdir()) / "project-alpha"
    return ROOT_DIR


RUNTIME_ROOT_DIR = _runtime_root_dir()
BUNDLED_DATA_DIR = ROOT_DIR / "data"
BUNDLED_RAW_DATA_DIR = BUNDLED_DATA_DIR / "raw"
BUNDLED_PROCESSED_DATA_DIR = BUNDLED_DATA_DIR / "processed"
BUNDLED_SYNTHETIC_DATA_DIR = BUNDLED_DATA_DIR / "synthetic"
BUNDLED_MODELS_DIR = ROOT_DIR / "models"

DATA_DIR = RUNTIME_ROOT_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
SYNTHETIC_DATA_DIR = DATA_DIR / "synthetic"
MODELS_DIR = RUNTIME_ROOT_DIR / "models"

BAKU_TIMEZONE = ZoneInfo("Asia/Baku")
APP_TITLE = "Baku Predictive Sharing Platform"
APP_SUBTITLE = "Demand Prediction and Resource Rebalancing for Scooters and Bikes"
MAP_CENTER = {"lat": 40.3777, "lon": 49.8920, "zoom": 10.5}
DEFAULT_HISTORY_DAYS = 120
DEFAULT_FORECAST_HOURS = 72
DEFAULT_MODEL_NAME = "random_forest"
DEFAULT_RANDOM_SEED = 42
MODEL_LATEST_PATH = MODELS_DIR / "latest_model.joblib"
BUNDLED_MODEL_LATEST_PATH = BUNDLED_MODELS_DIR / "latest_model.joblib"


@dataclass(frozen=True)
class ZoneProfile:
    zone: str
    latitude: float
    longitude: float
    transit_score: float
    business_score: float
    leisure_score: float
    university_score: float
    base_capacity_scooter: int
    base_capacity_bike: int


BAKU_ZONES: tuple[ZoneProfile, ...] = (
    ZoneProfile("28 May", 40.3791, 49.8468, 0.98, 0.88, 0.56, 0.40, 62, 34),
    ZoneProfile("Sahil", 40.3718, 49.8421, 0.92, 0.84, 0.72, 0.20, 58, 30),
    ZoneProfile("Icherisheher", 40.3662, 49.8332, 0.70, 0.54, 0.98, 0.12, 46, 24),
    ZoneProfile("Nizami", 40.4093, 49.8671, 0.80, 0.77, 0.55, 0.28, 44, 24),
    ZoneProfile("Ganjlik", 40.4002, 49.8519, 0.88, 0.70, 0.68, 0.44, 50, 28),
    ZoneProfile("Elmler Akademiyasi", 40.3752, 49.8117, 0.76, 0.48, 0.42, 0.95, 42, 36),
    ZoneProfile("Port Baku", 40.3737, 49.8530, 0.90, 0.96, 0.62, 0.22, 55, 28),
    ZoneProfile("White City", 40.3907, 49.8728, 0.82, 0.78, 0.52, 0.18, 48, 26),
    ZoneProfile("Baku Boulevard", 40.3653, 49.8505, 0.68, 0.46, 0.99, 0.10, 60, 38),
    ZoneProfile("Deniz Mall", 40.3508, 49.8528, 0.60, 0.72, 0.94, 0.08, 44, 24),
    ZoneProfile("ADA University", 40.4475, 49.8172, 0.42, 0.30, 0.24, 1.00, 30, 34),
    ZoneProfile("Koroglu Transit Hub", 40.4204, 50.0510, 1.00, 0.35, 0.16, 0.18, 54, 18),
)

ZONE_LOOKUP = {zone.zone: zone for zone in BAKU_ZONES}
ZONE_ALIAS_MAP = {
    "28 may metro": "28 May",
    "28may": "28 May",
    "icheri sheher": "Icherisheher",
    "icerisheher": "Icherisheher",
    "elmler": "Elmler Akademiyasi",
    "elmler akademiyasi": "Elmler Akademiyasi",
    "port baku mall": "Port Baku",
    "denizmall": "Deniz Mall",
    "koroglu": "Koroglu Transit Hub",
    "ada": "ADA University",
}

EXPECTED_COLUMNS = [
    "timestamp",
    "zone",
    "latitude",
    "longitude",
    "vehicle_type",
    "trip_count",
    "available_vehicles",
    "temperature",
    "precipitation",
    "wind_speed",
    "holiday_flag",
    "transit_score",
    "business_score",
    "leisure_score",
    "university_score",
    "served_demand",
    "unmet_demand_proxy",
]

NUMERIC_DEFAULTS = {
    "temperature": 17.0,
    "precipitation": 0.0,
    "wind_speed": 9.0,
    "transit_score": 0.55,
    "business_score": 0.50,
    "leisure_score": 0.45,
    "university_score": 0.30,
}


def ensure_project_dirs() -> None:
    for directory in (RAW_DATA_DIR, PROCESSED_DATA_DIR, SYNTHETIC_DATA_DIR, MODELS_DIR):
        directory.mkdir(parents=True, exist_ok=True)


def zone_attribute_map(attribute: str) -> dict[str, float | int]:
    return {zone.zone: getattr(zone, attribute) for zone in BAKU_ZONES}


def canonicalize_zone_name(zone_name: str | None) -> str | None:
    if zone_name is None:
        return None

    clean_name = str(zone_name).strip()
    if not clean_name:
        return None

    direct_match = next((zone.zone for zone in BAKU_ZONES if zone.zone.lower() == clean_name.lower()), None)
    if direct_match:
        return direct_match

    alias_match = ZONE_ALIAS_MAP.get(clean_name.lower())
    if alias_match:
        return alias_match

    return clean_name


def available_vehicle_types() -> tuple[str, str]:
    return ("scooter", "bike")


def iter_zone_names() -> Iterable[str]:
    return ZONE_LOOKUP.keys()
