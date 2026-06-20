import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends

from app.db import engine
from app.db_models import ApiClient
from app.auth import require_client
from app.analysis_router import router as analysis_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    os.makedirs(os.environ.get("SOUNDAPI_TEMP_DIR", "/tmp/soundapi"), exist_ok=True)
    yield
    await engine.dispose()


app = FastAPI(title="soundapi", version="0.1.0", lifespan=lifespan)
app.include_router(analysis_router)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/v1/whoami")
async def whoami(client: ApiClient = Depends(require_client)):
    return {"client_id": client.id, "name": client.name}
