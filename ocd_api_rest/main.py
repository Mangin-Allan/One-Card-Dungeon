"""Point d'entrée de l'API REST One Card Dungeon."""

import os

from fastapi import FastAPI

_public_url = os.environ.get("API_PUBLIC_URL")

app = FastAPI(
    title="One Card Dungeon API",
    servers=[{"url": _public_url}] if _public_url else None,
)


@app.get("/health")
def health() -> dict[str, str]:
    """Indique que l'API répond."""
    return {"status": "ok"}
