import logging
import time
from pathlib import Path
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from app.core.database import get_db
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.api.v1 import api_router

app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=None if settings.ENVIRONMENT == "production" else f"{settings.API_V1_STR}/openapi.json"
)

if settings.BACKEND_CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[str(origin) for origin in settings.BACKEND_CORS_ORIGINS],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

from app.scheduler import router as scheduler_router
app.include_router(scheduler_router, prefix=settings.API_V1_STR)
app.include_router(api_router, prefix=settings.API_V1_STR)

# NOTE: Base.metadata.create_all(bind=engine) is explicitly removed.
# Database schema evolution must run strictly through: alembic upgrade head

@app.middleware("http")
async def monitor(request: Request, call_next):
    if request.url.path.endswith("/resume/parse"):
        size = request.headers.get("content-length", "")
        if not size.isdecimal() or len(size) > 8 or int(size) > 3_100_000:
            return JSONResponse({"detail": "Maximum upload is 3 MB"}, status_code=413)
    start = time.monotonic()
    response = await call_next(request)
    duration = round((time.monotonic() - start) * 1000)
    response.headers["Server-Timing"] = f"app;dur={duration}"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    if duration > 1000 or response.status_code >= 500:
        route = getattr(request.scope.get("route"), "path", "unknown")
        logging.warning("route=%s status=%d elapsed_ms=%d", route, response.status_code, duration)
    return response


@app.get("/health/live")
async def live():
    return {"status": "ok"}


@app.get("/api/v1/health/ready")
@app.get("/health/ready")
async def ready(db=Depends(get_db)):
    try:
        await db.execute(text("SELECT parent_id, recurrence, milestone FROM tasks LIMIT 0"))
        await db.execute(text("SELECT job_preferences, automation, coach FROM user_profiles LIMIT 0"))
        await db.execute(text("SELECT connection_vault FROM users LIMIT 0"))
    except Exception:
        raise HTTPException(503, "Database unavailable or migration pending")
    return {"status": "ready"}


if settings.STATIC_DIR:
    dist = Path(settings.STATIC_DIR)
    app.mount("/assets", StaticFiles(directory=dist / "assets"))

    @app.get("/notifications.js", include_in_schema=False)
    def notification_worker():
        return FileResponse(dist / "notifications.js", media_type="application/javascript")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith(("api/", "health/")):
            raise HTTPException(404)
        return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})
