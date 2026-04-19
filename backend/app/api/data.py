"""Data upload router.

Provides endpoints for uploading and managing datasets.
"""

from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlmodel import Session, select

from ..api.websocket import broadcast_dataset_uploaded
from ..core.data_loader import save_dataset, validate_upload
from ..db.init_db import get_session
from ..db.models import Dataset, DatasetRead
from src.data.synthetic_generator import SyntheticGenerationConfig, generate_synthetic_baku_data

router = APIRouter()


@router.post("/upload", response_model=DatasetRead, status_code=status.HTTP_201_CREATED)
async def upload_dataset(
    file: UploadFile = File(...),
    name: Optional[str] = Form(None),
    session: Session = Depends(get_session)
) -> Dataset:
    """Upload, validate, and persist a dataset for backend workflows."""

    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No filename provided"
        )

    # Validate file type
    allowed_extensions = {".csv", ".xlsx", ".xls"}
    file_ext = Path(file.filename).suffix.lower()
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File type {file_ext} not supported. Allowed: {allowed_extensions}"
        )

    file_content = await file.read()
    validation = validate_upload(file_content, file.filename)
    if validation.errors:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=" ".join(validation.errors),
        )

    # Create database record
    dataset_name = name or Path(file.filename).stem
    file_path = save_dataset(validation.data, dataset_name, synthetic=False)
    dataset = Dataset(
        name=dataset_name,
        filename=file.filename,
        source_path=str(file_path),
    )
    session.add(dataset)
    session.commit()
    session.refresh(dataset)
    await broadcast_dataset_uploaded(dataset.id, dataset.name)

    return dataset


@router.get("/", response_model=list[DatasetRead])
async def list_datasets(
    session: Session = Depends(get_session)
) -> list[Dataset]:
    """List all uploaded datasets."""
    statement = select(Dataset).order_by(Dataset.uploaded_at.desc())
    datasets = session.exec(statement).all()
    return list(datasets)


@router.get("/{dataset_id}", response_model=DatasetRead)
async def get_dataset(
    dataset_id: int,
    session: Session = Depends(get_session)
) -> Dataset:
    """Get a specific dataset by ID."""
    dataset = session.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset {dataset_id} not found"
        )
    return dataset


@router.post("/generate-synthetic", response_model=DatasetRead, status_code=status.HTTP_201_CREATED)
async def generate_synthetic_dataset(
    history_days: int = Form(120),
    seed: int = Form(42),
    session: Session = Depends(get_session),
) -> Dataset:
    """Generate and persist a synthetic Baku dataset for backend and frontend flows."""
    dataframe = generate_synthetic_baku_data(
        SyntheticGenerationConfig(history_days=int(history_days), seed=int(seed))
    )
    dataset_name = f"baku_synthetic_{history_days}d_seed_{seed}"
    file_path = save_dataset(dataframe, dataset_name, synthetic=True)
    dataset = Dataset(
        name=dataset_name,
        filename=Path(file_path).name,
        source_path=str(file_path),
    )
    session.add(dataset)
    session.commit()
    session.refresh(dataset)
    await broadcast_dataset_uploaded(dataset.id, dataset.name)
    return dataset


@router.delete("/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_dataset(
    dataset_id: int,
    session: Session = Depends(get_session)
) -> None:
    """Delete a dataset and its file."""
    dataset = session.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset {dataset_id} not found"
        )

    # Delete file from disk
    dataset_path = Path(dataset.source_path)
    if dataset.source_path and dataset_path.exists():
        dataset_path.unlink()

    # Delete database record
    session.delete(dataset)
    session.commit()
