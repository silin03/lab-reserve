"""FastAPI 应用入口。"""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .db import init_db
from .routers import admin, auth, reservations, resources
from .services import BusinessError

STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="实验室资源预约系统",
    description="面向高校实验室工位与设备的预约、审核与统计服务。",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(auth.router)
app.include_router(resources.router)
app.include_router(reservations.router)
app.include_router(admin.router)


@app.exception_handler(BusinessError)
async def business_error_handler(_request, exc: BusinessError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


@app.get("/api/health", tags=["运维"])
def health():
    return {"status": "ok"}


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC_DIR / "index.html")
