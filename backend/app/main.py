from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.config import get_cors_origins, get_upload_dir
from app.database.connection import check_db_connection, init_db
from app.errors import VetraAPIError
from app.routes.documents import router as documents_router
from app.routes.requirements import router as requirements_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize PostgreSQL tables and local upload storage on startup."""
    try:
        check_db_connection()
        init_db()
    except SQLAlchemyError as exc:
        raise RuntimeError(
            "Unable to connect to the configured PostgreSQL database. "
            "Ensure PostgreSQL is running and backend/.env is configured."
        ) from exc

    get_upload_dir().mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(
    title="VETRA API",
    description=(
        "FYP-I backend (Iterations 1-2): SRS document upload, validation, "
        "text extraction, and requirement identification with PostgreSQL."
    ),
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


@app.exception_handler(VetraAPIError)
async def vetra_error_handler(_request: Request, exc: VetraAPIError) -> JSONResponse:
    """Return structured, user-friendly errors with stable error codes and stages."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.detail,
            "error_code": exc.error_code,
            "stage": exc.stage,
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, _exc: Exception) -> JSONResponse:
    """Never expose internal stack traces, secrets, or filesystem paths (SEC-05)."""
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": "An unexpected server error occurred. Please try again.",
            "error_code": "internal_error",
            "stage": "server",
        },
    )


app.include_router(documents_router)
app.include_router(requirements_router)


@app.get("/api/health", tags=["Health"])
def health_check() -> dict[str, str]:
    """Health check used to verify frontend-to-backend connectivity."""
    return {
        "status": "ok",
        "app": "VETRA",
        "phase": "FYP-I (Iterations 1-2)",
    }
