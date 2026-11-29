import logging
from datetime import timedelta

import psycopg
from fastapi import BackgroundTasks, HTTPException
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from ua_parser import parse

from app.core.config import settings
from app.core.rate_limit import RateLimiter
from app.core.security import (
    DUMMY_HASH,
    hash_password,
    new_token,
    token_digest,
    verify_password,
)
from app.db.base import SessionLocal
from app.models.user import User
from app.realtime.hub import hub, run_after_commit
from app.repositories.password_reset import password_reset_repository
from app.repositories.user import user_repository
from app.repositories.user_session import user_session_repository
from app.schemas.auth import (
    LoginRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    PasswordResetRequested,
)
from app.schemas.user import UserCreate
from app.schemas.xmpp import XmppAuthOp, XmppAuthRequest
from app.services.mail_client import MailUnavailable, mail_client
from app.services.xmpp_client import xmpp_client

logger = logging.getLogger(__name__)


def enforce_limit(limiter: RateLimiter, key: str, subject: str) -> None:
    wait = limiter.retry_after(key)
    if wait:
        raise HTTPException(
            status_code=429,
            detail=f"{subject}. Try again in {wait} seconds.",
            headers={"Retry-After": str(wait)},
        )
    limiter.record(key)


class AuthService:
    def __init__(self) -> None:
        self.login_ip_limiter = RateLimiter(
            settings.LOGIN_IP_LIMIT, settings.ANONYMOUS_WRITE_WINDOW_SECONDS
        )
        self.login_limiter = RateLimiter(
            settings.LOGIN_FAILURE_LIMIT, settings.LOGIN_FAILURE_WINDOW_SECONDS
        )
        self.xmpp_limiter = RateLimiter(
            settings.LOGIN_FAILURE_LIMIT, settings.LOGIN_FAILURE_WINDOW_SECONDS
        )
        self.password_check_limiter = RateLimiter(
            settings.LOGIN_FAILURE_LIMIT, settings.LOGIN_FAILURE_WINDOW_SECONDS
        )
        self.reset_limiter = RateLimiter(
            settings.RESET_REQUEST_LIMIT, settings.RESET_REQUEST_WINDOW_SECONDS
        )
        self.anonymous_limiter = RateLimiter(
            settings.ANONYMOUS_WRITE_LIMIT, settings.ANONYMOUS_WRITE_WINDOW_SECONDS
        )

    async def check_xmpp(self, db: AsyncSession, *, obj_in: XmppAuthRequest) -> bool:
        username = obj_in.username.lower()
        user = await user_repository.get_by_username(db, username=username)
        if obj_in.op == XmppAuthOp.isuser:
            return user is not None
        if obj_in.op == XmppAuthOp.removeuser:
            return user is None
        key = f"xmpp|{username}"
        if self.xmpp_limiter.retry_after(key):
            return False
        self.xmpp_limiter.record(key)
        try:
            password_ok = await verify_password(
                obj_in.password, user.password_hash if user else DUMMY_HASH
            )
        except HTTPException:
            self.xmpp_limiter.refund(key)
            raise
        if user is None or not password_ok:
            return False
        self.xmpp_limiter.clear(key)
        return True

    async def create_user(
        self, db: AsyncSession, *, email: str, username: str, password: str
    ) -> User:
        hashed = await hash_password(password)
        try:
            return await user_repository.create(
                db, obj_in={"email": email, "username": username, "password_hash": hashed}
            )
        except IntegrityError as exc:
            await db.rollback()
            if isinstance(exc.orig, psycopg.Error):
                constraint = exc.orig.diag.constraint_name
                if constraint == "uq_users_email":
                    raise HTTPException(status_code=409, detail="Email already registered") from exc
                if constraint in ("pk_usernames", "uq_users_username"):
                    raise HTTPException(status_code=409, detail="Username already taken") from exc
            raise

    async def ensure_site_admin(self, db: AsyncSession) -> None:
        if await user_repository.get_by_username(db, username="admin"):
            return
        try:
            admin = await self.create_user(
                db,
                email=settings.ADMIN_EMAIL,
                username="admin",
                password=settings.ADMIN_PASSWORD,
            )
        except HTTPException as exc:
            logger.warning("Site admin not created: %s", exc.detail)
            return
        await user_repository.update(db, db_obj=admin, obj_in={"is_admin": True})
        await db.commit()
        logger.info("Site admin created: admin")

    async def register(self, db: AsyncSession, *, obj_in: UserCreate, ip: str | None) -> User:
        enforce_limit(self.anonymous_limiter, f"register|{ip}", "Too many sign-up attempts")
        user = await self.create_user(
            db, email=obj_in.email, username=obj_in.username, password=obj_in.password
        )
        await db.commit()
        return user

    async def login(
        self, db: AsyncSession, *, obj_in: LoginRequest, user_agent: str | None, ip: str | None
    ) -> tuple[User, str]:
        email = obj_in.email.strip().lower()
        key = f"{ip}|{email}"
        ip_key = f"login|{ip}"
        enforce_limit(self.login_ip_limiter, ip_key, "Too many sign-in attempts")
        enforce_limit(self.login_limiter, key, "Too many sign-in attempts")
        user = await user_repository.get_by_email(db, email=email)
        try:
            password_ok = await verify_password(
                obj_in.password, user.password_hash if user else DUMMY_HASH
            )
        except HTTPException:
            self.login_ip_limiter.refund(ip_key)
            self.login_limiter.refund(key)
            raise
        if user is None or not password_ok:
            raise HTTPException(status_code=401, detail="Invalid email or password")
        self.login_limiter.clear(key)
        token = await self.issue_session(
            db,
            user_id=user.id,
            user_agent=user_agent,
            ip=ip,
            keep_signed_in=obj_in.keep_signed_in,
        )
        await db.commit()
        return user, token

    async def issue_session(
        self,
        db: AsyncSession,
        *,
        user_id: int,
        user_agent: str | None,
        ip: str | None,
        keep_signed_in: bool,
    ) -> str:
        token, digest = new_token()
        parsed = parse(user_agent or "")
        if parsed.user_agent is None:
            label = "Unknown browser"
        else:
            label = " ".join(filter(None, [parsed.user_agent.family, parsed.user_agent.major]))
            if parsed.os is not None:
                label += f" on {parsed.os.family}"
        lifetime = (
            timedelta(days=settings.SESSION_REMEMBER_DAYS)
            if keep_signed_in
            else timedelta(hours=settings.SESSION_SHORT_HOURS)
        )
        await user_session_repository.delete_expired_by_user(db, user_id=user_id)
        await user_session_repository.create(
            db,
            obj_in={
                "user_id": user_id,
                "token_hash": digest,
                "client_label": label[:100],
                "ip": ip,
                "expires_at": func.now() + lifetime,
            },
        )
        return token

    async def request_password_reset(
        self,
        db: AsyncSession,
        *,
        obj_in: PasswordResetRequest,
        background_tasks: BackgroundTasks,
        ip: str | None,
    ) -> PasswordResetRequested:
        email = obj_in.email.strip().lower()
        enforce_limit(self.anonymous_limiter, f"reset-request|{ip}", "Too many reset requests")
        enforce_limit(self.reset_limiter, f"{ip}|{email}", "Too many reset requests")
        answer = PasswordResetRequested(inbox_url=settings.bundled_inbox_url)
        user = await user_repository.get_by_email(db, email=email)
        if user is None:
            return answer
        background_tasks.add_task(self.issue_reset_token, user.id, user.email)
        return answer

    async def issue_reset_token(self, user_id: int, to: str) -> None:
        token, digest = new_token()
        async with SessionLocal() as db:
            await password_reset_repository.delete_by_user(db, user_id=user_id)
            await password_reset_repository.create(
                db,
                obj_in={
                    "user_id": user_id,
                    "token_hash": digest,
                    "expires_at": func.now() + timedelta(hours=settings.PASSWORD_RESET_HOURS),
                },
            )
            await db.commit()
        try:
            await mail_client.send_reset(
                to=to, link=f"{settings.PUBLIC_URL}/reset-password#token={token}"
            )
        except MailUnavailable:
            logger.warning("Password reset mail could not be sent")

    async def confirm_password_reset(
        self, db: AsyncSession, *, obj_in: PasswordResetConfirm, ip: str | None
    ) -> None:
        enforce_limit(self.anonymous_limiter, f"reset-confirm|{ip}", "Too many reset attempts")
        user_id = await password_reset_repository.consume(db, token_hash=token_digest(obj_in.token))
        user = await user_repository.get(db, user_id) if user_id is not None else None
        if user is None:
            raise HTTPException(status_code=404, detail="Reset link is invalid or has expired")
        hashed = await hash_password(obj_in.new_password)
        await user_repository.update(db, db_obj=user, obj_in={"password_hash": hashed})
        await user_session_repository.delete_by_user(db, user_id=user.id)
        await password_reset_repository.delete_by_user(db, user_id=user.id)
        ended_user_id = user.id
        ended_username = user.username
        await db.commit()

        async def after_commit() -> None:
            hub.close_user(ended_user_id, 4401)

        await run_after_commit(after_commit)
        await run_after_commit(lambda: xmpp_client.kick(ended_username))


auth_service = AuthService()
