# Baku Predictive Sharing Platform

Demand Prediction and Resource Rebalancing for Scooters and Bikes in Baku, Azerbaijan.

## Project Overview

This project is a working, model-based Streamlit MVP for micromobility operators. It predicts zone-level scooter and bike demand, renders a spatial demand heatmap, recommends fleet rebalancing actions, and exposes holdout evaluation metrics for technical review, demo, and university presentation use.

The app is designed around a realistic Baku operating context, including central hotspots such as 28 May, Sahil, Icherisheher, Port Baku, White City, Baku Boulevard, universities, malls, and transit hubs.

## Problem

Scooters and bikes are not always positioned where demand will occur next. Operators need a lightweight system that can:

- forecast hourly and daily demand by zone and vehicle type
- detect shortage and surplus zones
- recommend where to move vehicles
- visualize current and predicted hotspots on a map
- measure model accuracy on held-out historical data

## Outputs Covered

The MVP delivers all required outputs:

1. Demand heatmap
2. Time-based demand forecast
3. Resource allocation strategy
4. Prediction accuracy metrics
5. Visualization dashboard

## Tech Stack

- Python 3.11+
- Streamlit
- Pandas and NumPy
- scikit-learn
- Plotly
- Joblib
- FastAPI
- SQLModel + SQLite
- React + Vite + TypeScript

## Current Status

- `app.py` is the main working interface for demos and presentations.
- `backend/` exposes real upload, train, predict, metrics, and rebalance API endpoints using the shared `src/` logic.
- `frontend/` is scaffolded, but it is not yet the primary production UI.

## Repository Structure

```text
project_root/
  app.py
  Plan.md
  requirements.txt
  README.md
  backend/
    requirements.txt
    app/
      main.py
      api/
      core/
      db/
      utils/
  frontend/
    package.json
    vite.config.ts
    src/
  data/
    raw/
    processed/
    synthetic/
  models/
  src/
    config.py
    data/
      schema.py
      loader.py
      validator.py
      synthetic_generator.py
      preprocessing.py
      feature_engineering.py
    models/
      registry.py
      trainer.py
      predictor.py
      evaluator.py
    optimization/
      rebalancer.py
    visualization/
      charts.py
      dashboard.py
      insights.py
      maps.py
    utils/
      logging_utils.py
      time_utils.py
```

## Modeling Approach

- Forecast formulation: supervised tabular learning at `zone + timestamp_hour + vehicle_type`
- Target: hourly `trip_count`
- Features:
  - hour, day of week, weekend flag, day, month
  - holiday flag
  - vehicle type and zone
  - lag 1 and lag 24 demand
  - rolling mean 3 and rolling mean 24
  - demand trend proxy
  - weather variables
  - transit, business, leisure, and university context scores
- Train/test split: chronological only
- Model options:
  - `RandomForestRegressor` baseline
  - `XGBoost` or `LightGBM` when installed locally
- Forecasting: recursive hourly prediction, with daily forecasts aggregated from hourly outputs

## Rebalancing Logic

The allocation engine compares predicted demand against the latest known availability and applies a practical heuristic:

- shortage zone: `required_units - current_available > 0`
- surplus zone: `current_available - reserve_threshold > 0`
- transfer suggestion:
  - match same vehicle type
  - pull from nearest viable surplus zone
  - estimate units to move
  - rank urgency with a priority label

This is intentionally simple and operator-friendly for an MVP while remaining technically defensible.

## Synthetic Seed Data

When no real data is available, the app can generate reproducible synthetic Baku demand history with:

- hourly records across multiple Baku zones
- scooters and bikes
- commuting, leisure, and university peaks
- weekday vs weekend variation
- Azerbaijan holiday flags
- Baku-style weather effects
- current supply, served demand, and unmet demand proxy

## How To Run

### 1. Create and activate the virtual environment

PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. Install dependencies

For the Streamlit app:

```powershell
pip install -r requirements.txt
```

For the FastAPI backend:

```powershell
pip install -r backend\requirements.txt
```

### 3. Run the Streamlit MVP

This is the main interface to use right now.

```powershell
streamlit run app.py
```

Then open the local Streamlit URL shown in the terminal.

### 4. Run the FastAPI backend

The backend uses SQLite. By default it looks for a local database path via `PROJECT_ALPHA_DB_PATH` or falls back to a local app-data path.

Example:

```powershell
$env:PROJECT_ALPHA_DB_PATH="$env:LOCALAPPDATA\ProjectAlpha\project_alpha_api.db"
uvicorn backend.app.main:app --reload
```

Backend docs:

- `http://127.0.0.1:8000/docs`

### 5. Run the React frontend scaffold

The React app is scaffolded for the next phase and is not yet the primary demo UI.

```powershell
cd frontend
npm install
npm run dev
```

### 6. Recommended run modes

- Streamlit only: best for demo, presentation, and full operator workflow
- Backend only: best for API testing and integration work
- Backend + frontend: best for continuing the migration away from Streamlit

## Docker

Run the production-style frontend (React + Nginx) and backend (FastAPI) with Docker. The Streamlit app is not containerized.

PowerShell (from project root):

```powershell
docker compose up --build
```

- Frontend: http://localhost:5173
- Backend API docs: http://localhost:8000/docs

Data and models persist in named volumes:

- `backend_data` stores the SQLite DB at `/data/project_alpha_api.db`
- `model_store` mounts to `/app/models`

Stop and remove containers:

```powershell
docker compose down
```

## Typical User Flow

1. Launch the app.
2. Generate synthetic Baku data or upload a CSV.
3. Review validation notes and dataset preview.
4. Train or retrain the forecasting model.
5. Explore the main heatmap.
6. Inspect hourly and daily demand forecasts.
7. Review rebalancing recommendations.
8. Check MAE, RMSE, MAPE, R^2, and feature importance.
9. Use the dashboard KPIs and charts for demo or review.

## Supported CSV Schema

Preferred columns:

- `timestamp`
- `zone`
- `latitude`
- `longitude`
- `vehicle_type`
- `trip_count` or `demand`
- `available_vehicles`
- `temperature`
- `precipitation`
- `wind_speed`
- `holiday_flag`
- `transit_score`
- `business_score`
- `leisure_score`
- `university_score`

Graceful degradation is implemented. If some fields are missing, the app derives:

- canonical zone names
- zone coordinates
- zone context scores
- holiday flags
- default weather profile values
- estimated vehicle availability

A small schema example is included at [data/raw/sample_baku_mobility.csv](/C:/Users/Kanan/OneDrive%20-%20Ministry%20of%20Education%20SABAH%20Groups/Documents/Project%20Alpha%20simple/data/raw/sample_baku_mobility.csv).

## Model Metrics

The Metrics tab shows:

- MAE
- RMSE
- MAPE
- R^2
- selected model name
- train and test sizes
- latest training run timestamp
- naive lag-1 benchmark comparison
- feature importance when available

## Assumptions

- Future weather is approximated from historical month and hour medians when true future exogenous values are unavailable.
- Daily forecasts are aggregated from recursive hourly predictions.
- Availability for future horizons is estimated from the historical hourly availability profile by zone and vehicle type.
- Rebalancing is heuristic, not route-optimized.

## Screenshots

Add screenshots here after running the app locally:

- `docs/screenshots/heatmap.png`
- `docs/screenshots/forecast.png`
- `docs/screenshots/allocation.png`
- `docs/screenshots/dashboard.png`

## Future Improvements

- hidden-demand calibration beyond the current unmet-demand proxy
- distance and fleet-truck cost optimization
- battery state and charging constraints
- event-aware demand spikes for concerts, match days, and conferences
- persistent experiment tracking and model registry metadata
- live weather and holiday API integration

