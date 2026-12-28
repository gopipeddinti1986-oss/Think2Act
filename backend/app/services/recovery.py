from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
import hashlib
import logging
import secrets
import smtplib
import ssl

from fastapi import HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import update, or_
from app.core.config import settings
from app.core.security import get_password_hash, verify_password
from app.models.user import User


class Forgot(BaseModel):
    email: EmailStr


class NewPassword(BaseModel):
    password: str = Field(min_length=10, max_length=72)

    @field_validator("password")
    @classmethod
    def byte_limit(cls, value):
        if len(value.encode()) > 72:
            raise ValueError("Password exceeds 72 bytes")
        return value


class Reset(NewPassword):
    token: str = Field(min_length=40, max_length=80)


class Change(NewPassword):
    current_password: str


def deliver(email, token):
    msg = EmailMessage()
    msg["From"], msg["To"] = settings.SMTP_FROM, email
    msg["Subject"] = "Reset your Think2Act password"
    msg.set_content(f"Use this link within 20 minutes. Ignore it if you did not request it.\n"
                    f"{settings.APP_ORIGIN}/forgot-password#token={token}")
    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            smtp.send_message(msg)
    except (OSError, smtplib.SMTPException):
        logging.error("Password reset delivery failed")


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


async def request_link(db, email, tasks):
    if not settings.SMTP_HOST:
        raise HTTPException(503, "Password recovery email is not configured")
    now = datetime.now(timezone.utc)
    token = secrets.token_urlsafe(32)
    result = await db.execute(update(User).where(
        User.email == email.lower(), User.is_active.is_(True),
        or_(User.reset_until.is_(None), User.reset_until < now + timedelta(minutes=19))
    ).values(reset_digest=digest(token), reset_until=now + timedelta(minutes=20))
        .execution_options(synchronize_session=False))
    await db.commit()
    if result.rowcount:
        tasks.add_task(deliver, email.lower(), token)
    return {"message": "If the account exists, check your inbox for a reset link."}


async def replace_password(db, data, user=None):
    if user:
        if not await run_in_threadpool(verify_password, data.current_password, user.password_hash):
            raise HTTPException(400, "Check your current password.")
        conditions = (User.id == user.id, User.session_version == user.session_version)
    else:
        conditions = (User.reset_digest == digest(data.token), User.reset_until > datetime.now(timezone.utc))
    password_hash = await run_in_threadpool(get_password_hash, data.password)
    result = await db.execute(update(User).where(User.is_active.is_(True), *conditions).values(
        password_hash=password_hash, session_version=User.session_version + 1,
        reset_digest=None, reset_until=None).execution_options(synchronize_session=False))
    if result.rowcount != 1:
        await db.rollback()
        raise HTTPException(400, "Link expired or already used. Request a new one.")
    await db.commit()
    db.expire_all()
    return {"message": "Password updated. Sign in again."}
