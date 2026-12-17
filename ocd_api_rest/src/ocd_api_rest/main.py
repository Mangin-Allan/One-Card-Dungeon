"""One Card Dungeon FastAPI application.

This module initializes the application, creates SQL tables at startup, and
registers the routers that expose the REST resources.
"""

import asyncio
import logging
import os
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager, suppress
from datetime import timedelta

from fastapi import FastAPI
from ocd_api_rest.controllers.AdminController import AdminController
from ocd_api_rest.controllers.PlayerController import PlayerController
from ocd_api_rest.controllers.SaveController import SaveController
from ocd_api_rest.controllers.UserAuthController import UserAuthController
from ocd_api_rest.services.SaveService import SaveService
from ocd_api_rest.shared.S3Engine import S3Engine
from ocd_api_rest.shared.SqlEngine import SqlEngine

_logger = logging.getLogger(__name__)

CRASH_MAX_AGE = timedelta(days=7)
"""Age from which a crash save is deleted."""
PURGE_INTERVAL_SECONDS = 3600
"""Time between two purges of the old crash saves."""


async def purge_crashes_forever() -> None:
    """Deletes the old crash saves at startup, then every hour.

    An error (database or file server down) is logged and the next purge retries.
    """
    while True:
        try:
            await SaveService().purge_crashes(CRASH_MAX_AGE)
        except Exception:
            _logger.exception("Purge of the old crash saves failed")
        await asyncio.sleep(PURGE_INTERVAL_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Create SQL tables and the S3 bucket, and purge old crash saves, for the application's lifetime.

    Args:
        app (FastAPI): FastAPI instance whose lifecycle triggers this function.

    Yields:
        None: No object; the context remains active until application shutdown.

    Raises:
        EnvironmentError: If ``DATABASE_URL`` is not configured.
    """
    del app  # FastAPI provides the parameter, but it is not needed here.
    SqlEngine.initialize_database()
    S3Engine().ensure_bucket()
    purge = asyncio.create_task(purge_crashes_forever())
    yield
    purge.cancel()
    with suppress(asyncio.CancelledError):
        await purge


app = FastAPI(
    title="One card dungeon API",
    lifespan=lifespan,
    servers=[{"url": os.getenv("API_PUBLIC_URL", "/")}],
)
app.include_router(SaveController.router, prefix="/saves")
app.include_router(UserAuthController.router, prefix="/auth")
app.include_router(PlayerController.router, prefix="/players")
app.include_router(AdminController.router, prefix="/admin")

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=3000)