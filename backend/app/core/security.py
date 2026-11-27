import asyncio
import hashlib
import secrets

from pwdlib import PasswordHash

from app.core.config import settings

password_hash = PasswordHash.recommended()
DUMMY_HASH = password_hash.hash(secrets.token_urlsafe(16))
hash_slots = asyncio.Semaphore(settings.PASSWORD_HASH_CONCURRENCY)


async def hash_password(password: str) -> str:
    async with hash_slots:
        return await asyncio.to_thread(password_hash.hash, password)


async def verify_password(password: str, hashed: str) -> bool:
    async with hash_slots:
        return await asyncio.to_thread(password_hash.verify, password, hashed)


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_token() -> tuple[str, str]:
    token = secrets.token_urlsafe(32)
    return token, token_digest(token)
