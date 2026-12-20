import logging

from fastapi import FastAPI

from app.api import auth, health
from app.config import get_settings
from app.errors import register_error_handlers

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
get_settings()  # emits the insecure-secret warning once at startup

app = FastAPI(title="DataPilot API", version="0.1.0")
register_error_handlers(app)

app.include_router(health.router)
app.include_router(auth.router, prefix="/api/v1")
