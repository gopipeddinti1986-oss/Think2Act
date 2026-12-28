import base64
import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import httpx
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException
from app.core.config import settings

GOOGLE = ("https://accounts.google.com/o/oauth2/v2/auth", "https://oauth2.googleapis.com/token")
MS = "https://login.microsoftonline.com/common/oauth2/v2.0/"
GH = "https://github.com/login/oauth/"
PROVIDERS = {
    "login": (*GOOGLE, "openid email profile", "GOOGLE"),
    "google": (*GOOGLE, "https://www.googleapis.com/auth/calendar.freebusy", "GOOGLE"),
    "microsoft": (MS+"authorize", MS+"token", "offline_access Calendars.ReadBasic", "MICROSOFT"),
    "github": (GH+"authorize", GH+"access_token", "read:user", "GITHUB"),
}


def vault():
    try:
        return Fernet(settings.CONNECTION_KEY.encode())
    except (ValueError, TypeError):
        raise HTTPException(503, "Connection encryption is not configured.")


def read_links(user):
    if not user.connection_vault:
        return {}
    try:
        return json.loads(vault().decrypt(user.connection_vault.encode()))
    except InvalidToken:
        raise HTTPException(503, "Connection key unavailable.")


def save_links(user, links):
    user.connection_vault = vault().encrypt(json.dumps(links).encode()).decode() if links else None


def config(name):
    if name not in PROVIDERS:
        raise HTTPException(404, "Unknown connection.")
    auth, token, scope, prefix = PROVIDERS[name]
    return auth, token, scope, getattr(settings, prefix+"_CLIENT_ID"), getattr(settings, prefix+"_CLIENT_SECRET")


def enabled(name):
    return bool(settings.CONNECTION_KEY and all(config(name)[3:]))


def start(name, user_id=None):
    if not enabled(name):
        raise HTTPException(503, "Provider is not configured.")
    auth, _, scope, client_id, _ = config(name)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    state = vault().encrypt(json.dumps([name, str(user_id), verifier]).encode()).decode()
    params = dict(client_id=client_id, redirect_uri=settings.APP_ORIGIN+"/connect", response_type="code",
                  scope=scope, state=state, code_challenge=challenge, code_challenge_method="S256")
    if name == "google":
        params.update(access_type="offline", prompt="consent")
    return dict(url=auth+"?"+urlencode(params), state=state)


async def request(method, url, token=None, **kwargs):
    headers = {"Accept":"application/json"}
    if token:
        headers["Authorization"] = "Bearer "+token
    async with httpx.AsyncClient(timeout=12) as client:
        response = await client.request(method, url, headers=headers, **kwargs)
        response.raise_for_status()
        return response.json()


async def exchange(name, state, code, user_id=None):
    try:
        provider, owner, verifier = json.loads(vault().decrypt(state.encode(), ttl=600))
    except (InvalidToken, ValueError):
        raise HTTPException(400, "Sign-in expired. Try again.")
    if provider != name or owner != str(user_id):
        raise HTTPException(400, "Connection does not belong to this session.")
    _, endpoint, _, client_id, secret = config(name)
    data = await request("POST", endpoint, data=dict(client_id=client_id, client_secret=secret, code=code,
        grant_type="authorization_code", redirect_uri=settings.APP_ORIGIN+"/connect", code_verifier=verifier))
    token = data["access_token"]
    if name == "login":
        identity = await request("GET", "https://openidconnect.googleapis.com/v1/userinfo", token)
        if identity.get("email_verified") is not True or not identity.get("sub") or not identity.get("email"):
            raise HTTPException(400, "A verified Google account is required.")
        return identity
    if name == "github":
        profile = await request("GET", "https://api.github.com/user", token)
        return {"handle":profile["login"], "id":profile["id"]}
    return {"refresh":data["refresh_token"]}


async def sync_calendar(name, link):
    _, endpoint, _, client_id, secret = config(name)
    result = await request("POST", endpoint, data=dict(client_id=client_id, client_secret=secret,
                           grant_type="refresh_token", refresh_token=link["refresh"]))
    now = datetime.now(timezone.utc)
    start, end = now.isoformat(), (now+timedelta(days=14)).isoformat()
    if name == "google":
        data = await request("POST", "https://www.googleapis.com/calendar/v3/freeBusy", result["access_token"],
                             json={"timeMin":start,"timeMax":end,"items":[{"id":"primary"}]})
        primary = data["calendars"]["primary"]
        if primary.get("errors"):
            raise ValueError("Calendar unavailable")
        busy = [[i["start"], i["end"]] for i in primary["busy"]]
    else:
        url = "https://graph.microsoft.com/v1.0/me/calendarView"
        params = {"startDateTime":start, "endDateTime":end, "$select":"start,end,showAs,isCancelled", "$top":500}
        busy = []
        for _ in range(10):
            data = await request("GET", url, result["access_token"], **({"params":params} if params else {}))
            busy.extend([i["start"]["dateTime"]+"Z", i["end"]["dateTime"]+"Z"] for i in data["value"]
                        if not i["isCancelled"] and i["showAs"] != "free")
            url = data.get("@odata.nextLink")
            if not url:
                break
            if not url.startswith("https://graph.microsoft.com/"):
                raise ValueError("Invalid continuation")
            params = None
        else:
            raise ValueError("Calendar exceeds sync limit")
    link.update(refresh=result.get("refresh_token",link["refresh"]), busy=busy, synced=start)


def busy_slots(user, start, end):
    result = []
    for name, data in read_links(user).items():
        if name not in ("google","microsoft"):
            continue
        for left,right in data.get("busy", []):
            a,b = datetime.fromisoformat(left), datetime.fromisoformat(right)
            if a < end and b > start:
                result.append((max(start,a),min(end,b)))
    return result
