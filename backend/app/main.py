import asyncio
import logging
from contextlib import suppress
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path
from time import monotonic

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.router import api_router
from app.core.config import settings
from app.db.init_db import init_db
from app.core.email_delivery import deliver_pending


async def process_email_queue():
    while True:
        try:
            await asyncio.to_thread(deliver_pending)
        except Exception:
            logging.getLogger(__name__).exception("Email queue processing failed.")
        await asyncio.sleep(15)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    email_worker = asyncio.create_task(process_email_queue())
    try:
        yield
    finally:
        email_worker.cancel()
        with suppress(asyncio.CancelledError):
            await email_worker


app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    version="3.1.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_credentials=True,
    allow_headers=["Authorization", "Content-Type", "X-Campus-Request"],
)

@app.exception_handler(RequestValidationError)
async def invalid_request(_request, error):
    return JSONResponse({"detail": [
        {"loc": item["loc"], "msg": item["msg"], "type": item["type"]} for item in error.errors()
    ]}, status_code=422)


@app.middleware("http")
async def limit_request_size(request: Request, call_next):
    length = request.headers.get("content-length")
    if length and length.isdigit():
        allowed = 11 * 1024 * 1024 if request.url.path.endswith("/upload-file") else 1024 * 1024
        if request.url.path.startswith(settings.API_V1_STR + "/services/activities/") and request.url.path.endswith("/submit"):
            allowed = 21 * 1024 * 1024  # includes multipart framing
        if int(length) > allowed:
            return JSONResponse({"detail": "Request body is too large."}, status_code=413)
    return await call_next(request)


auth_windows = OrderedDict()
auth_limits = {
    "captcha": 90, "login": 20, "register": 10, "forgot-password": 8,
    "verify-code": 20, "reset-password": 12, "change-password": 12,
    "application/login": 15, "application/recovery": 6,
}


@app.middleware("http")
async def limit_auth_requests(request: Request, call_next):
    prefix = f"{settings.API_V1_STR}/auth/"
    operation = request.url.path.removeprefix(prefix)
    if operation.startswith('portal/') and operation.endswith('/login'):operation='login'
    if request.url.path.startswith(prefix) and operation in auth_limits:
        now = monotonic()
        while auth_windows and next(iter(auth_windows.values()))[0] <= now:
            auth_windows.popitem(last=False)
        address = request.client.host if request.client else "unknown"
        key = (address, operation)
        if key not in auth_windows and len(auth_windows) >= 12000:
            return JSONResponse({"detail": "Authentication service is busy. Try again shortly."}, status_code=429)
        expires, attempts = auth_windows.get(key, (now + 60, 0))
        if attempts >= auth_limits[operation]:
            return JSONResponse({"detail": "Too many requests. Try again in a minute."}, status_code=429)
        auth_windows[key] = (expires, attempts + 1)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["Referrer-Policy"]="same-origin"
    response.headers["X-Frame-Options"]="SAMEORIGIN"
    if request.url.path.startswith(settings.API_V1_STR):
        response.headers["Cache-Control"] = "no-store"
    return response


app.include_router(api_router, prefix=settings.API_V1_STR)
dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"

if (dist / "index.html").is_file():
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="frontend-assets")

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str):
        if path.startswith(("api/", "uploads/")):
            return JSONResponse({"detail": "Not found"}, status_code=404)
        requested = (dist / path).resolve()
        if requested.parent == dist and requested.is_file():
            return FileResponse(requested)
        return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})
else:
    @app.get("/", include_in_schema=False)
    def root():
        return {"service": "College ERP API", "docs_url": "/docs"}
