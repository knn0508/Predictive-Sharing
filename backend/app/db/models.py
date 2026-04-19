"""SQLModel database models for Project Alpha.

Tables:
- datasets: uploaded data files metadata
- model_meta: trained model metadata
- experiments: experiment tracking records
- users: user accounts for authentication
"""

from datetime import datetime
from typing import Optional
from sqlmodel import Field, SQLModel


class Dataset(SQLModel, table=True):
    """Represents an uploaded dataset."""
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    filename: str
    source_path: str
    uploaded_at: datetime = Field(default_factory=datetime.utcnow)


class ModelMeta(SQLModel, table=True):
    """Represents a trained model's metadata."""
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    version: str
    trained_at: datetime = Field(default_factory=datetime.utcnow)
    metrics_json: str  # JSON string of metrics (MAE, RMSE, etc.)


class Experiment(SQLModel, table=True):
    """Represents a training experiment."""
    id: Optional[int] = Field(default=None, primary_key=True)
    model_id: Optional[int] = Field(default=None, foreign_key="modelmeta.id")
    dataset_id: Optional[int] = Field(default=None, foreign_key="dataset.id")
    params_json: str  # JSON string of hyperparameters
    metrics_json: str  # JSON string of experiment metrics
    run_at: datetime = Field(default_factory=datetime.utcnow)


class User(SQLModel, table=True):
    """Represents a user account."""
    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(unique=True, index=True)
    hashed_password: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    is_admin: bool = Field(default=False)


# Pydantic models for API request/response bodies (not tables)

class UserCreate(SQLModel):
    """Schema for creating a new user."""
    username: str
    password: str
    is_admin: bool = False


class UserRead(SQLModel):
    """Schema for reading user data (without password)."""
    id: int
    username: str
    is_admin: bool
    created_at: datetime


class DatasetCreate(SQLModel):
    """Schema for creating a dataset entry."""
    name: str
    filename: str
    source_path: str


class DatasetRead(SQLModel):
    """Schema for reading dataset data."""
    id: int
    name: str
    filename: str
    source_path: str
    uploaded_at: datetime


class ModelMetaCreate(SQLModel):
    """Schema for creating a model metadata entry."""
    name: str
    version: str
    metrics_json: str


class ModelMetaRead(SQLModel):
    """Schema for reading model metadata."""
    id: int
    name: str
    version: str
    trained_at: datetime
    metrics_json: str


class ExperimentCreate(SQLModel):
    """Schema for creating an experiment record."""
    model_id: Optional[int]
    dataset_id: Optional[int]
    params_json: str
    metrics_json: str


class ExperimentRead(SQLModel):
    """Schema for reading experiment data."""
    id: int
    model_id: Optional[int]
    dataset_id: Optional[int]
    params_json: str
    metrics_json: str
    run_at: datetime


class Token(SQLModel):
    """Schema for JWT token response."""
    access_token: str
    token_type: str = "bearer"


class PredictRequest(SQLModel):
    """Schema for prediction request."""
    zone: str
    timestamp: str  # ISO format datetime
    vehicle_type: str = "scooter"  # scooter or bike


class PredictResponse(SQLModel):
    """Schema for prediction response."""
    zone: str
    timestamp: str
    vehicle_type: str
    predicted_demand: float
    confidence_interval: Optional[tuple] = None


class RebalanceRequest(SQLModel):
    """Schema for rebalancing request."""
    zone: Optional[str] = None
    timestamp: Optional[str] = None
    vehicle_type: str = "scooter"


class RebalanceSuggestion(SQLModel):
    """Schema for a single rebalancing suggestion."""
    from_zone: str
    to_zone: str
    vehicle_type: str
    count: int
    priority: str  # high, medium, low


class RebalanceResponse(SQLModel):
    """Schema for rebalancing response."""
    suggestions: list[RebalanceSuggestion]
    timestamp: str