import hashlib
import secrets

from fastapi import Header, HTTPException, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.db_models import ApiClient


def generate_api_key() -> tuple[str, str]:
    """Zwraca (raw_key, sha256_hash). raw_key wysyłamy klientowi, hash zapisujemy w DB."""
    raw = secrets.token_urlsafe(32)
    hashed = hashlib.sha256(raw.encode()).hexdigest()
    return raw, hashed


def hash_api_key(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


async def require_client(
    x_api_key: str = Header(...),
    db: AsyncSession = Depends(get_db),
) -> ApiClient:
    key_hash = hash_api_key(x_api_key)
    result = await db.execute(
        select(ApiClient).where(
            ApiClient.api_key_hash == key_hash,
            ApiClient.is_active == True,
        )
    )
    client = result.scalar_one_or_none()
    if client is None:
        raise HTTPException(status_code=401, detail="Invalid or inactive API key")
    return client
