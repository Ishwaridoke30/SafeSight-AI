
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import inspect, text

from app.database import Base, engine
from app.models.user import User
from app.models.analysis import AnalysisHistory

from app.routes.auth import router as auth_router
from app.routes.analysis import router as analysis_router
from app.routes.dashboard import router as dashboard_router
from app.routes.documents import router as documents_router
from app.routes.assistant import router as assistant_router
from app.routes.advanced_analytics import router as advanced_analytics_router


BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# Create database tables
Base.metadata.create_all(bind=engine)

# Add zone column to existing database if missing
columns = [
    column["name"]
    for column in inspect(engine).get_columns("analysis_history")
]

if "zone" not in columns:
    with engine.begin() as conn:
        conn.execute(
            text(
                "ALTER TABLE analysis_history "
                "ADD COLUMN zone VARCHAR(20)"
            )
        )

app = FastAPI(
    title="SafeSight AI",
    description="AI Powered Industrial Safety Monitoring System - Milestone 4",
    version="4.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(analysis_router)
app.include_router(dashboard_router)
app.include_router(documents_router)
app.include_router(assistant_router)
app.include_router(advanced_analytics_router)

app.mount(
    "/uploads",
    StaticFiles(directory=str(UPLOAD_DIR)),
    name="uploads"
)


@app.get("/")
def home():
    return {
        "message": "Welcome to SafeSight AI Milestone 4",
        "status": "Running Successfully",
        "version": "4.0.0"
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/database-status")
def database_status():
    return {
        "database": "SQLite",
        "status": "connected",
        "tables": ["users", "analysis_history"]
    }
