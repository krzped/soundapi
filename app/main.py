import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends
from fastapi.openapi.utils import get_openapi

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


def _openapi():
    if app.openapi_schema:
        return app.openapi_schema
    schema = get_openapi(title=app.title, version=app.version, routes=app.routes)
    schema.setdefault("components", {})["securitySchemes"] = {
        "APIKey": {"type": "apiKey", "in": "header", "name": "X-API-Key"}
    }
    schema["security"] = [{"APIKey": []}]
    for path in schema.get("paths", {}).values():
        for operation in path.values():
            operation["parameters"] = [
                p for p in operation.get("parameters", [])
                if not (p.get("in") == "header" and p.get("name") == "x-api-key")
            ]
    app.openapi_schema = schema
    return schema


app.openapi = _openapi


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/v1/whoami")
async def whoami(client: ApiClient = Depends(require_client)):
    return {"client_id": client.id, "name": client.name}
