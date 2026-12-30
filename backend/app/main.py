import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api import auth, datasets, health, jobs, meta
from app.config import get_settings
from app.errors import register_error_handlers

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
get_settings()  # emits the insecure-secret warning once at startup

app = FastAPI(title="DataPilot API", version="0.1.0")
register_error_handlers(app)



@app.middleware("http")
async def reject_oversized_uploads(request: Request, call_next):
    """Reject by Content-Length before the multipart body is parsed/spooled."""
    if request.method == "POST" and request.url.path == "/api/v1/datasets":
        limit = get_settings().max_upload_mb * 1024 * 1024 + 64 * 1024  # multipart overhead allowance
        try:
            too_big = int(request.headers.get("content-length", "0")) > limit
        except ValueError:
            too_big = True
        if too_big:
            return JSONResponse(
                {"error": {"code": "file_too_large", "message": "The upload exceeds the size limit.", "details": None}},
                status_code=413,
            )
    return await call_next(request)


app.include_router(health.router)
app.include_router(auth.router, prefix="/api/v1")
app.include_router(datasets.router, prefix="/api/v1")
app.include_router(jobs.router, prefix="/api/v1")
app.include_router(meta.router, prefix="/api/v1")
