"""Point d'entrée de l'API REST One Card Dungeon."""

from fastapi import FastAPI

app = FastAPI(title="One Card Dungeon API")


@app.get("/health")
def health() -> dict[str, str]:
    """Indique que l'API répond."""
    return {"status": "ok"}
