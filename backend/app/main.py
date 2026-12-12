from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import auth, bookings, events
from app.config import Settings
from app.time import utc_now


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    engine = create_engine(
        settings.database_url, pool_pre_ping=True, isolation_level="READ COMMITTED"
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            engine.dispose()

    app = FastAPI(title="Doorlight API", lifespan=lifespan)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        detail = []
        for error in exc.errors():
            location = error["loc"]
            kind = error["type"]
            message = error["msg"]
            if kind == "extra_forbidden":
                location = location[:-1]
            elif kind == "value_error" and location[-1:] == ("email",):
                message = "Enter a valid email address."
            detail.append({"loc": location, "msg": message, "type": kind})
        return JSONResponse(status_code=422, content={"detail": detail})

    app.state.sessions = sessionmaker(engine, expire_on_commit=False)
    app.state.settings = settings
    app.state.clock = utc_now
    app.include_router(auth.router)
    app.include_router(events.router)
    app.include_router(bookings.router)

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_methods=["GET", "POST", "PUT", "DELETE"],
            allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
        )
    return app
