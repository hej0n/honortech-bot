from __future__ import annotations

from fastapi import FastAPI

app = FastAPI(title="HonorTech Space health")


@app.get("/")
@app.get("/health")
async def health() -> dict[str, bool]:
    return {"ok": True}
