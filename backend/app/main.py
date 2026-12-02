from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .analytics.evidence import ensure_initial_decisions_for_dataset
from .auth import ensure_default_users_seeded
from .config import ALLOWED_CORS_ORIGINS, DB_PATH
from .data_generator import ensure_synthetic_demo_seeded
from .database import get_active_dataset, init_db, sqlite_cursor
from .routers import assistant, auth, customers, datasets, evidence, forensics, initiatives, overview, simulator


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db(DB_PATH)
    with sqlite_cursor(DB_PATH) as conn:
        ensure_synthetic_demo_seeded(conn)
        ensure_default_users_seeded(conn)
    with sqlite_cursor(DB_PATH) as conn:
        ensure_initial_decisions_for_dataset(conn, DB_PATH)
    yield


app = FastAPI(
    title="Revenue Intelligence — Revenue Forensics & Decision Command Center",
    version="1.1.0",
    description=(
        "Analytical backend using SQLite, DuckDB, Pandas, and SciPy for SaaS revenue forensics, "
        "cohort intelligence, causal initiative evaluation, scenario simulation, and RBAC governance."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(assistant.router)
app.include_router(overview.router)
app.include_router(forensics.router)
app.include_router(customers.router)
app.include_router(initiatives.router)
app.include_router(simulator.router)
app.include_router(evidence.router)
app.include_router(datasets.router)


@app.get("/api/health")
def health_check():
    with sqlite_cursor(DB_PATH) as conn:
        active = get_active_dataset(conn)
    return {
        "status": "ok",
        "active_dataset": active["name"] if active else None,
        "is_synthetic": active["is_synthetic"] if active else None,
    }
