"""Vercel entrypoint for the full-stack deployment.

Exposes the backend routes under `/api/*` without relying on a mounted
sub-application. This keeps the URL shape the frontend expects while also
ensuring the backend initialization lifecycle runs for the deployed app.
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import Session

from backend.app.api import auth, data, experiment, metrics, overview, predict, rebalance, train, websocket
from backend.app.db.bootstrap import sync_workspace_assets
from backend.app.db.init_db import create_db_and_tables, get_engine


@asynccontextmanager
async def lifespan(_: FastAPI):
    create_db_and_tables()
    with Session(get_engine()) as session:
        sync_workspace_assets(session)
    yield


app = FastAPI(
    title="Project Alpha Backend",
    version="0.1.0",
    description="Backend API for scooter/bike demand forecasting and rebalancing",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(data.router, prefix="/api/datasets", tags=["datasets"])
app.include_router(train.router, prefix="/api/train", tags=["train"])
app.include_router(predict.router, prefix="/api/predict", tags=["predict"])
app.include_router(rebalance.router, prefix="/api/rebalance", tags=["rebalance"])
app.include_router(metrics.router, prefix="/api/metrics", tags=["metrics"])
app.include_router(experiment.router, prefix="/api/experiments", tags=["experiments"])
app.include_router(overview.router, prefix="/api/overview", tags=["overview"])
app.include_router(websocket.router, tags=["websocket"])


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "version": "0.1.0"}
