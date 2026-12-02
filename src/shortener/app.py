"""Application factory for the loopback-only URL shortening service."""

from collections.abc import Callable
from datetime import datetime
from pathlib import Path as FilePath
from typing import Annotated

from fastapi import Depends, FastAPI, Path, Query, Response
from fastapi.responses import RedirectResponse

from .database import Database
from .http_support import error_response, install_handlers
from .models import (
    CODE_PATTERN,
    ErrorResponse,
    Health,
    Link,
    LinkCreate,
    LinkStats,
    NoQuery,
)
from .service import ShortenerError, ShortenerService, utcnow

Code = Annotated[str, Path(pattern=CODE_PATTERN, min_length=8, max_length=8)]


def no_query_parameters(query: Annotated[NoQuery, Query()]) -> None:
    """Let Pydantic reject unsupported query parameters without echoing values."""


def create_app(
    database_path: str | FilePath,
    *,
    clock: Callable[[], datetime] = utcnow,
) -> FastAPI:
    database = Database(database_path)
    service = ShortenerService(database, clock=clock)
    app = FastAPI(
        title="Project 014 — URL Shortening Service",
        version="1.0.0",
        description=(
            "Local-only links and aggregate redirect counts. No destination fetching."
        ),
        dependencies=[Depends(no_query_parameters)],
        responses={
            status: {"model": ErrorResponse}
            for status in (404, 409, 413, 422, 500, 503)
        },
    )
    app.state.database = database
    app.state.service = service
    install_handlers(app)

    @app.exception_handler(ShortenerError)
    async def shortener_error(request, error):
        return error_response(
            error.status_code,
            {404: "not_found", 409: "conflict", 503: "service_unavailable"}[
                error.status_code
            ],
            error.message,
        )

    @app.get("/health", response_model=Health)
    def health():
        with database.connection() as connection:
            connection.execute("SELECT 1")
        return {"status": "ok"}

    @app.post("/links", response_model=Link, status_code=201)
    def create_link(data: LinkCreate):
        return service.create(data)

    @app.get("/links/{code}", response_model=Link)
    def get_link(code: Code):
        return service.get(code)

    @app.get("/links/{code}/stats", response_model=LinkStats)
    def link_stats(code: Code):
        return service.stats(code)

    @app.get("/r/{code}", status_code=302, response_class=RedirectResponse)
    def redirect_link(code: Code):
        destination = service.redirect(code)
        return RedirectResponse(
            destination, status_code=302, headers={"Cache-Control": "no-store"}
        )

    @app.delete("/links/{code}", status_code=204)
    def delete_link(code: Code):
        service.delete(code)
        return Response(status_code=204)

    return app
