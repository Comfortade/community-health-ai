"""FastAPI application factory and ASGI application."""

from fastapi import FastAPI

from app.api.routes import router
from app.core.config import get_settings


def create_app() -> FastAPI:
    """Create the API application."""
    settings = get_settings()
    application = FastAPI(title=settings.app_name, version="0.1.0")
    application.include_router(router)
    return application


app = create_app()
