from datetime import datetime, timezone
from urllib.parse import urlsplit
import secrets

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from app.api.deps import get_db, get_current_user
from app.core.config import settings
from app.core.security import get_password_hash, create_access_token
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.services import connections as c
from app.api.v1.imports import ImportRequest, public_items, save_items

router = APIRouter()


class Callback(BaseModel):
    state: str = Field(max_length=2000)
    code: str = Field(max_length=5000)


class Automation(BaseModel):
    email: bool = False
    daily: bool = False
    weekly: bool = False
    followups: bool = False
    deadlines: bool = False
    sync: bool = False


class Subscription(BaseModel):
    endpoint: str = Field(max_length=1500)
    keys: dict[str, str]


@router.get("/providers")
def providers():
    return {"enabled":[n for n in c.PROVIDERS if c.enabled(n)],
            "push_key":settings.VAPID_PUBLIC_KEY if settings.VAPID_PRIVATE_KEY and settings.CONNECTION_KEY else "",
            "email":bool(settings.SMTP_HOST)}


@router.get("")
async def connected(user=Depends(get_current_user)):
    return {"settings":Automation(**(user.profile.automation or {})),
            "links":{key:{k:v for k,v in info.items() if k in ("handle","synced")}
                     for key,info in c.read_links(user).items()}}


@router.put("/automation")
async def automate(data: Automation, user=Depends(get_current_user), db=Depends(get_db)):
    if data.email and not settings.SMTP_HOST:
        raise HTTPException(503, "Email delivery is not configured.")
    existing = user.profile.automation or {}
    user.profile.automation = {**existing, **data.model_dump()}
    await db.commit()
    return data


@router.post("/push")
async def subscribe(data: Subscription, user=Depends(get_current_user), db=Depends(get_db)):
    url = urlsplit(data.endpoint)
    if not providers()["push_key"] or url.scheme != "https" or url.netloc not in {
        "fcm.googleapis.com","updates.push.services.mozilla.com","web.push.apple.com"
    } or not {"auth","p256dh"}.issubset(data.keys):
        raise HTTPException(422, "Push delivery unavailable for this browser.")
    links = c.read_links(user)
    links["push"] = data.model_dump()
    c.save_links(user, links)
    await db.commit()
    return {"subscribed":True}


@router.post("/login/start")
def sign_in():
    return c.start("login")


async def exchange(name, data, owner=None):
    try:
        return await c.exchange(name, data.state, data.code, owner)
    except (KeyError, ValueError, httpx.HTTPError):
        raise HTTPException(400, "Could not authorize the provider. Try reconnecting.")


@router.post("/login/finish")
async def finish_login(data: Callback, db=Depends(get_db)):
    identity = await exchange("login", data)
    user = await db.scalar(select(User).where(User.google_subject == identity["sub"]))
    if not user:
        repo = UserRepository(db)
        if await repo.get_by_email(identity["email"]):
            raise HTTPException(409, "Existing account. Use your password to sign in.")
        user = await repo.create(identity.get("name",identity["email"])[:255], identity["email"],
                                 get_password_hash(secrets.token_urlsafe(42)), commit=False)
        user.google_subject = identity["sub"]
        await db.commit()
    if not user.is_active:
        raise HTTPException(403, "Account unavailable.")
    return dict(access_token=create_access_token(user.id, version=user.session_version))


@router.post("/{name}/start")
async def start_link(name: str, user=Depends(get_current_user)):
    return c.start(name, user.id)


@router.post("/{name}/finish")
async def finish(name: str, data: Callback, user=Depends(get_current_user), db=Depends(get_db)):
    info = await exchange(name, data, user.id)
    links = c.read_links(user)
    links[name] = info
    c.save_links(user, links)
    await db.commit()
    return {"connected":name}


async def sync_account(user, db, name):
    links = c.read_links(user)
    if name not in links or name not in ("google","microsoft","github"):
        raise HTTPException(404, "Connect the provider first.")
    info = links[name]
    if name == "github":
        profile = await c.request("GET", "https://api.github.com/user/"+str(info["id"]))
        if profile["id"] != info["id"]:
            raise ValueError("Identity changed")
        info["handle"] = profile["login"]
        rows = await public_items("github", info["handle"])
        data = ImportRequest(platform="github", handle=info["handle"], selected=[r[0] for r in rows][:50])
        await save_items(data, rows, True, user, db)
        info["synced"] = datetime.now(timezone.utc).isoformat()
    else:
        await c.sync_calendar(name, info)
    c.save_links(user, links)
    await db.commit()


@router.post("/{name}/sync")
async def sync(name: str, user=Depends(get_current_user), db=Depends(get_db)):
    try:
        await sync_account(user, db, name)
    except (httpx.HTTPError, KeyError, TypeError, ValueError):
        raise HTTPException(502, "Sync failed. Check access or reconnect.")
    return {"synced":name}


@router.delete("/{name}")
async def remove(name: str, user=Depends(get_current_user), db=Depends(get_db)):
    links = c.read_links(user)
    links.pop(name, None)
    c.save_links(user, links)
    await db.commit()
    return {"removed":name}
