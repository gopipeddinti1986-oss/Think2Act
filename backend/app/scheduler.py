"""Run only from this project's public main-branch GitHub Actions workflow."""
import httpx
from fastapi import APIRouter, Header, HTTPException
from jose import jwt, JOSEError

from app import worker
from app.core.config import settings

router = APIRouter()
ISSUER = "https://token.actions.githubusercontent.com"
REPO = "gopipeddinti1986-oss/Think2Act"
WORKFLOW = REPO + "/.github/workflows/reminders.yml@refs/heads/main"
AUDIENCE = "https://think2-act.vercel.app/api/v1/scheduled"


async def signing_keys():
    async with httpx.AsyncClient(timeout=8) as client:
        response = await client.get(ISSUER + "/.well-known/jwks")
        response.raise_for_status()
        return response.json()


@router.post("/scheduled", include_in_schema=False)
async def scheduled(authorization: str = Header(default="")):
    if settings.VERCEL_ENV != "production" or settings.APP_ORIGIN + "/api/v1/scheduled" != AUDIENCE:
        raise HTTPException(404)
    denied = HTTPException(403, "Scheduler authentication required")
    token = authorization.removeprefix("Bearer ")
    if token == authorization or len(token) > 12000:
        raise denied
    try:
        if jwt.get_unverified_header(token).get("alg") != "RS256":
            raise denied
        claims = jwt.decode(token, await signing_keys(), algorithms=["RS256"], issuer=ISSUER,
                            audience=AUDIENCE, options={"require_exp": True, "require_iat": True})
    except (JOSEError, ValueError, TypeError):
        raise denied
    except httpx.HTTPError:
        raise HTTPException(503, "Scheduler verification unavailable")
    if (claims.get("repository_id") != "1354181082" or claims.get("repository_visibility") != "public"
            or claims.get("workflow_ref") != WORKFLOW or claims.get("ref") != "refs/heads/main"
            or claims.get("event_name") not in {"schedule", "workflow_dispatch", "push"}):
        raise denied
    if await worker.process_accounts():
        raise HTTPException(503, "Some scheduled work failed")
    return {"status": "complete"}
