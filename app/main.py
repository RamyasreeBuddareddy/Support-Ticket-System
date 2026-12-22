"""FastAPI application entry point."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.database import engine, migrate_database
from app.models import password_reset as _password_reset_model  # noqa: F401 - registers models with Base
from app.models import ticket as _ticket_model  # noqa: F401
from app.models import ticket_history as _history_model  # noqa: F401
from app.models import user as _user_model  # noqa: F401
from app.routes import auth_router, tickets_router

STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    """Create tables and safely migrate older databases on startup."""
    migrate_database(engine)
    yield


app = FastAPI(
    title="Support Ticket Triage System",
    description="Submit, triage, filter, track history, and manage support tickets with auth & roles.",
    version="2.0.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.include_router(auth_router)
app.include_router(tickets_router)


@app.get("/", include_in_schema=False)
def serve_frontend() -> FileResponse:
    """Serve the single-page HTML/CSS/JS frontend."""
    return FileResponse(STATIC_DIR / "index.html")
