"""WebSocket router for real-time updates.

Provides WebSocket endpoint for training progress and notifications.
"""

import asyncio
import json
from typing import Dict, Set
from datetime import datetime

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter()


class ConnectionManager:
    """Manages active WebSocket connections."""

    def __init__(self):
        self.active_connections: Set[WebSocket] = set()
        self._training_progress: Dict[str, dict] = {}

    async def connect(self, websocket: WebSocket):
        """Accept a new WebSocket connection."""
        await websocket.accept()
        self.active_connections.add(websocket)

    def disconnect(self, websocket: WebSocket):
        """Remove a WebSocket connection."""
        self.active_connections.discard(websocket)

    async def broadcast(self, message: dict):
        """Broadcast a message to all connected clients."""
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                # Connection might be closed
                pass

    async def send_personal(self, message: dict, websocket: WebSocket):
        """Send a message to a specific client."""
        try:
            await websocket.send_json(message)
        except Exception:
            pass

    def set_training_progress(self, job_id: str, progress: dict):
        """Store training progress for a job."""
        self._training_progress[job_id] = {
            **progress,
            "updated_at": datetime.utcnow().isoformat()
        }

    def get_training_progress(self, job_id: str) -> dict | None:
        """Get training progress for a job."""
        return self._training_progress.get(job_id)


# Global connection manager
manager = ConnectionManager()


@router.websocket("/ws/training")
async def websocket_training(websocket: WebSocket):
    """WebSocket endpoint for training progress updates.

    Clients can connect and receive real-time updates about model training.

    Message format (server -> client):
    {
        "type": "progress" | "complete" | "error",
        "job_id": str,
        "progress": float (0-100),
        "message": str,
        "metrics": dict (optional, on complete)
    }

    Message format (client -> server):
    {
        "action": "subscribe" | "unsubscribe",
        "job_id": str (optional)
    }
    """
    await manager.connect(websocket)
    try:
        # Send welcome message
        await manager.send_personal({
            "type": "connected",
            "message": "WebSocket connected successfully",
            "timestamp": datetime.utcnow().isoformat()
        }, websocket)

        while True:
            # Wait for messages from client
            data = await websocket.receive_text()
            try:
                message = json.loads(data)

                # Handle subscription requests
                if message.get("action") == "subscribe":
                    job_id = message.get("job_id")
                    if job_id:
                        progress = manager.get_training_progress(job_id)
                        if progress:
                            await manager.send_personal({
                                "type": "progress",
                                "job_id": job_id,
                                **progress
                            }, websocket)
                        else:
                            await manager.send_personal({
                                "type": "info",
                                "message": f"No progress found for job {job_id}"
                            }, websocket)

            except json.JSONDecodeError:
                await manager.send_personal({
                    "type": "error",
                    "message": "Invalid JSON message"
                }, websocket)

    except WebSocketDisconnect:
        manager.disconnect(websocket)


@router.websocket("/ws/updates")
async def websocket_updates(websocket: WebSocket):
    """WebSocket endpoint for general real-time updates.

    Broadcasts system-wide notifications for:
    - New datasets uploaded
    - Model training started/completed
    - New predictions available
    """
    await manager.connect(websocket)
    try:
        await manager.send_personal({
            "type": "connected",
            "message": "Connected to update stream",
            "timestamp": datetime.utcnow().isoformat()
        }, websocket)

        while True:
            # Keep connection alive, wait for client disconnect
            await websocket.receive_text()

    except WebSocketDisconnect:
        manager.disconnect(websocket)


# Helper functions to broadcast events from other modules

async def broadcast_training_started(job_id: str, model_name: str, dataset_id: int):
    """Broadcast that training has started."""
    await manager.broadcast({
        "type": "training_started",
        "job_id": job_id,
        "model_name": model_name,
        "dataset_id": dataset_id,
        "timestamp": datetime.utcnow().isoformat()
    })


async def broadcast_training_progress(job_id: str, progress: float, message: str):
    """Broadcast training progress update."""
    manager.set_training_progress(job_id, {"progress": progress, "message": message})
    await manager.broadcast({
        "type": "progress",
        "job_id": job_id,
        "progress": progress,
        "message": message,
        "timestamp": datetime.utcnow().isoformat()
    })


async def broadcast_training_complete(job_id: str, metrics: dict):
    """Broadcast that training has completed."""
    await manager.broadcast({
        "type": "complete",
        "job_id": job_id,
        "metrics": metrics,
        "timestamp": datetime.utcnow().isoformat()
    })


async def broadcast_training_error(job_id: str, error: str):
    """Broadcast a training error."""
    await manager.broadcast({
        "type": "error",
        "job_id": job_id,
        "error": error,
        "timestamp": datetime.utcnow().isoformat()
    })


async def broadcast_dataset_uploaded(dataset_id: int, name: str):
    """Broadcast that a new dataset was uploaded."""
    await manager.broadcast({
        "type": "dataset_uploaded",
        "dataset_id": dataset_id,
        "name": name,
        "timestamp": datetime.utcnow().isoformat()
    })