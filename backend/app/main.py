"""FastAPI entry point for Project Alpha backend.

Provides the FastAPI application instance, includes routers, sets up CORS,
and initializes the SQLite database.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import Session

from .db.bootstrap import sync_workspace_assets
from .db.init_db import create_db_and_tables
from .db.init_db import get_engine
from .api import data, train, predict, rebalance, metrics, auth, experiment, overview, websocket


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database on startup."""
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

# CORS – allow local React dev server (default 5173) and any origin for simplicity
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth.router, prefix="/auth", tags=["auth"])
app.include_router(data.router, prefix="/datasets", tags=["datasets"])
app.include_router(train.router, prefix="/train", tags=["train"])
app.include_router(predict.router, prefix="/predict", tags=["predict"])
app.include_router(rebalance.router, prefix="/rebalance", tags=["rebalance"])
app.include_router(metrics.router, prefix="/metrics", tags=["metrics"])
app.include_router(experiment.router, prefix="/experiments", tags=["experiments"])
app.include_router(overview.router, prefix="/overview", tags=["overview"])
app.include_router(websocket.router, tags=["websocket"])


@app.get("/health")
async def health() -> dict:
    """Health check endpoint."""
    return {"status": "ok", "version": "0.1.0"}
