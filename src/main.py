from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from src.domain.exceptions import (
    AuthenticationError,
    ConflictError,
    DomainError,
    NotFoundError,
    ValidationError,
)
from src.infrastructure.seed import seed_data
from src.presentation.api.routers.auth import router as auth_router
from src.presentation.api.routers.categories import router as categories_router
from src.presentation.api.routers.customers import router as customers_router
from src.presentation.api.routers.equipment import router as equipment_router
from src.presentation.api.routers.pricing import router as pricing_router
from src.presentation.api.routers.rentals import router as rentals_router
from src.presentation.api.routers.reports import router as reports_router
from src.presentation.api.routers.reservations import router as reservations_router
from src.presentation.api.routers.services import router as services_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Naplnění syntetických dat při startu aplikace (schéma spravuje Alembic)
    seed_data()
    yield


app = FastAPI(
    title="Půjčovna sportovního vybavení 'Hory a voda'",
    description="Informační systém půjčovny – Zadání D, předmět PPRO (ZS 2026/2027, FIM UHK).",
    version="2.0.0",
    lifespan=lifespan,
)


@app.exception_handler(NotFoundError)
async def not_found_handler(request: Request, exc: NotFoundError) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": exc.message})


@app.exception_handler(ValidationError)
async def validation_error_handler(request: Request, exc: ValidationError) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": exc.message})


@app.exception_handler(ConflictError)
async def conflict_error_handler(request: Request, exc: ConflictError) -> JSONResponse:
    return JSONResponse(status_code=409, content={"detail": exc.message})


@app.exception_handler(AuthenticationError)
async def auth_error_handler(request: Request, exc: AuthenticationError) -> JSONResponse:
    return JSONResponse(status_code=401, content={"detail": exc.message})


@app.exception_handler(DomainError)
async def domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": exc.message})


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Registrace REST API routerů
app.include_router(auth_router)
app.include_router(categories_router)
app.include_router(equipment_router)
app.include_router(customers_router)
app.include_router(pricing_router)
app.include_router(reservations_router)
app.include_router(rentals_router)
app.include_router(services_router)
app.include_router(reports_router)


@app.get("/api/v1/health", tags=["Systém"])
def health_check():
    return {"status": "ok", "service": "Hory a voda API", "version": "2.0.0"}


static_dir = Path(__file__).resolve().parent / "presentation" / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    @app.get("/", include_in_schema=False)
    async def serve_index():
        return FileResponse(
            static_dir / "index.html",
            headers={"Cache-Control": "no-store, no-cache, must-revalidate"},
        )
