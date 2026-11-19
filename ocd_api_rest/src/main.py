"""One Card Dungeon FastAPI application.

This module initializes the application, creates SQL tables at startup, and
registers the routers that expose the REST resources.
"""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from ocd_api_rest.controllers.SaveController import SaveController
from ocd_api_rest.shared.SqlEngine import SqlEngine


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Initialize persistent dependencies for the application's lifetime.

    Args:
        app (FastAPI): FastAPI instance whose lifecycle triggers this function.

    Yields:
        None: No object; the context remains active until application shutdown.

    Raises:
        EnvironmentError: If ``BDDLINK`` is not configured.
    """
    del app  # FastAPI provides the parameter, but it is not needed here.
    SqlEngine.initialize_database()
    yield


app = FastAPI(title="One card dungeon API", lifespan=lifespan)
app.include_router(SaveController.router, prefix="/saves")

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=3000)