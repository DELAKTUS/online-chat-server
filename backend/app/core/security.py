import asyncio
import hashlib
import secrets
from collections.abc import Callable

from fastapi import HTTPException
from pwdlib import PasswordHash

from app.core.config import settings

password_hash = PasswordHash.recommended()
DUMMY_HASH = password_hash.hash(secrets.token_urlsafe(16))
hash_slots = asyncio.Semaphore(settings.PASSWORD_HASH_CONCURRENCY)
queued = 0


async def run_in_slot[**P, R](work: Callable[P, R], *args: P.args, **kwargs: P.kwargs) -> R:
    global queued
    if queued >= settings.PASSWORD_HASH_QUEUE_LIMIT:
        raise HTTPException(
            status_code=503,
            detail="Server is busy. Try again shortly.",
            headers={"Retry-After": "5"},
        )
    queued += 1
    try:
        async with hash_slots:
            return await asyncio.to_thread(work, *args, **kwargs)
    finally:
        queued -= 1


async def hash_password(password: str) -> str:
    return await run_in_slot(password_hash.hash, password)


async def verify_password(password: str, hashed: str) -> bool:
    return await run_in_slot(password_hash.verify, password, hashed)


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_token() -> tuple[str, str]:
    token = secrets.token_urlsafe(32)
    return token, token_digest(token)
