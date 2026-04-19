 ⎿  Current Plan
     /home/kanan/.claude/plans/rosy-weaving-pike.md

     ---name: Advanced FastAPI + React Backend & Frontend Plan
     description: Implementation plan for adding a FastAPI backend, React frontend,
     and SQLite database to the Streamlit MVP, covering data upload, model training,
     prediction, rebalancing, authentication, experiment tracking, result export, and
      real‑time updates.
     type: plan

     Context

     The project is a Streamlit MVP that forecasts scooter/bike demand for Baku zones
      and suggests rebalancing actions. The user wants a more advanced architecture
     with a FastAPI backend and a React frontend, persisting data in SQLite. All core
      functionalities (data upload, model training, prediction, rebalancing) should
     be exposed, plus additional features such as authentication, experiment
     tracking, result export, and real‑time dashboard updates. Integration with
     external weather or holiday APIs is not required.

     Recommended Approach

     1. Directory Layout

     project_root/
     ├─ backend/                 # FastAPI application
     │   ├─ app/
     │   │   ├─ main.py          # FastAPI entry point
     │   │   ├─ api/             # Router modules
     │   │   │   ├─ data.py       # /upload, /datasets endpoints
     │   │   │   ├─ train.py      # /train endpoint
     │   │   │   ├─ predict.py    # /predict endpoint
     │   │   │   ├─ rebalance.py  # /rebalance endpoint
     │   │   │   ├─ metrics.py    # /metrics endpoint
     │   │   │   ├─ auth.py       # JWT auth routes
     │   │   │   └─ experiment.py # experiment logging endpoints
     │   │   ├─ core/            # Re‑use existing logic from src/*
     │   │   │   ├─ data_loader.py   (wrap src/data/loader.py)
     │   │   │   ├─ trainer.py        (wrap src/models/trainer.py)
     │   │   │   ├─ predictor.py      (wrap src/models/predictor.py)
     │   │   │   └─ rebalancer.py     (wrap src/optimization/rebalancer.py)
     │   │   ├─ db/               # SQLite models via SQLModel/Pydantic
     │   │   │   ├─ models.py      # Dataset, ModelMeta, Experiment, User tables
     │   │   │   └─ init_db.py     # create tables on startup
     │   │   └─ utils/            # JWT utilities, background tasks
     │   └─ requirements.txt
     ├─ frontend/                # React application (Create‑React‑App or Vite)
     │   ├─ src/
     │   │   ├─ components/      # UploadForm, TrainButton, PredictForm,
     RebalanceView, MetricsTable, Auth components
     │   │   ├─ pages/           # Dashboard page assembling components
     │   │   ├─ services/        # API wrappers using fetch/axios
     │   │   ├─ App.tsx
     │   │   └─ index.tsx
     │   ├─ package.json
     │   └─ vite.config.js
     ├─ app.py (original Streamlit entry – kept for reference or optional hybrid
     mode)
     ├─ src/ (existing code – untouched, imported by backend core)
     ├─ data/ (raw & processed data – will be loaded into DB)
     └─ README.md
     2. Backend Implementation Details

     a. FastAPI Core

     - Use FastAPI with SQLModel (Pydantic + SQLAlchemy) for SQLite ORM.
     - Enable CORS for the React dev server.
     - Provide dependency injection for DB session.
     b. Authentication

     - JWT‑based auth (login endpoint, token issuance, dependency that validates
     token).
     - Simple User table with username, hashed_password, is_admin fields.
     c. Database Schema (backend/db/models.py)

     ┌──────────────────────┬────────────────────────────────────────────────────────┐
     │        Table         │                        Columns                         │
     ├──────────────────────┼────────────────────────────────────────────────────────┤
     │ datasets             │ id PK, name, filename, uploaded_at, source_path        │
     ├──────────────────────┼────────────────────────────────────────────────────────┤
     │ model_meta           │ id PK, name, version, trained_at, metrics_json         │
     ├──────────────────────┼────────────────────────────────────────────────────────┤
     │ experiments          │ id PK, model_id FK, dataset_id FK, params_json,        │
     ├──────────────────────┼────────────────────────────────────────────────────────┤
     │ metrics_json, run_at │                                                        │
     ├──────────────────────┼────────────────────────────────────────────────────────┤
     │ users                │ id PK, username, hashed_password, created_at, is_admin │
     └──────────────────────┴────────────────────────────────────────────────────────┘

     d. Endpoints

     - /auth/login – returns JWT.
     - /datasets/ – POST multipart upload, stores file on disk, creates
     datasets record.
     - /train/ – accepts dataset_id, optional hyper‑params, triggers training
     (sync for simplicity, async background task possible). Stores model_meta and
     experiment rows.
     - /predict/ – body { zone, timestamp, vehicle_type } → returns forecast
     using loaded model.
     - /rebalance/ – body { zone, timestamp, vehicle_type } → returns
     rebalancing suggestions using rebalancer.py.
     - /metrics/ – returns latest model metrics from model_meta.
     - /export/ – CSV export of predictions or rebalancing results.
     - /experiments/ – list, detail endpoints for experiment tracking.
     e. Reusing Existing Logic

     - Import existing modules from src/ (e.g., src/models/trainer.py). Wrap them
      in thin adapters that accept/return Pydantic models.
     - Keep all domain logic unchanged; only move I/O to FastAPI.
     f. Real‑time Updates (optional but included)

     - Use FastAPI WebSocket endpoint /ws/updates that pushes model training
     progress or new predictions to connected clients. Frontend will subscribe and
     display a progress bar.
     g. Testing

     - Add pytest suite under backend/tests/ covering each router, DB models,
     and auth.
     - CI: run pytest on each commit.
     3. Frontend Implementation Details

     - Scaffold with Vite + React + TypeScript.
     - Use React Router for page navigation (Dashboard, Upload, Train, Predict,
     Rebalance, Experiments, Login).
     - UI Library: MUI or Chakra UI for quick form components.
     - Auth Flow – store JWT in HttpOnly cookie or localStorage (with caution).
      Provide login page, protect routes via a higher‑order component.
     - API Service Layer (services/api.ts) – centralize fetch/axios calls,
     attach Authorization header.
     - Components:
       - UploadForm – multipart file upload, shows progress.
       - TrainForm – selects dataset, optional params, shows training status (via
     WebSocket).
       - PredictForm – input zone, timestamp, vehicle_type → shows forecast.
       - RebalanceView – displays suggested transfers in a table.
       - MetricsTable – shows MAE, RMSE, etc.
       - ExperimentList – list past experiments with links to details.
     - State Management – use React Context or Zustand for auth state and
      shared data.
     - Styling – keep consistent with existing Streamlit colour palette for
     familiarity.
     4. Migration Strategy

     1. Add backend alongside existing Streamlit app; keep app.py untouched.
     2. Run backend (uvicorn backend/app/main:app --reload). Verify endpoints
     with curl/Postman.
     3. Develop frontend locally (npm run dev). Point API base URL to backend.
     4. Optional Hybrid Mode – embed the Streamlit app in an iframe inside a
     React page if the user wants to retain Streamlit visualizations while using
     React for forms.
     5. Deprecate Streamlit after the new UI is stable.
     5. Verification & Testing Plan

     - Unit Tests – backend routers, DB models, auth utilities.
     - Integration Tests – end‑to‑end flow: upload CSV → train → predict →
     rebalance → export.
     - Frontend Tests – use React Testing Library for component rendering and
      API mock interactions.
     - Manual QA – run the full stack, upload synthetic data, trigger training,
     verify predictions match original Streamlit outputs.
     - Performance – ensure SQLite queries are indexed on dataset_id and
     model_id for fast look‑ups.

     ---Next Steps
     1. Create the backend directory structure and install dependencies.
     2. Implement DB models and migration script.
     3. Build authentication and the core routers.
     4. Scaffold the React project and wire up the API service.
     5. Add unit and integration tests.
     6. Conduct manual verification and iterate.

    