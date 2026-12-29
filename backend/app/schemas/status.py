"""Schemas for health and application status responses."""

from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Basic API liveness response."""

    status: Literal["ok"]


class StatusResponse(BaseModel):
    """Non-sensitive runtime status response."""

    status: Literal["ok"]
    app_name: str
    environment: str
    version: str
    database_configured: bool
    inference_mode: Literal["local", "mock"]
    inference_runtime: Literal["mlx", "transformers", "mock", "unavailable"]
    inference_device: str
    inference_ready: bool
    inference_issue: str
