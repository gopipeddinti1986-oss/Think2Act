"""Review public metadata before importing it as low-weight, unverified evidence."""
import re
from typing import Literal
from uuid import uuid5, NAMESPACE_URL

import httpx
from fastapi import APIRouter, Request, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.skill import Evidence
from app.models.user import User
from app.repositories.activity_repository import ActivityRepository
from app.schemas.evidence import EvidenceCreate
from app.services.catalog import DSA, GIT, JS, UX
from app.services.skill_service import SkillService

router = APIRouter()


class ImportRequest(BaseModel):
    platform: Literal["github", "codeforces", "leetcode"]
    links: str = Field(default="", max_length=16000)
    handle: str = Field(pattern=r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,38}$")
    selected: list[str] = Field(default_factory=list, max_length=50)


def submitted_links(text):
    """Accept problem links only. Never fetch user-supplied URLs or session data."""
    slugs = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        match = re.fullmatch(r"https://(?:www\.)?leetcode\.com/problems/([a-z0-9-]{1,150})(?:/description)?/?", line.strip())
        if not match:
            raise HTTPException(422, "Use one LeetCode problem URL per line.")
        slug = match[1]
        slugs[slug] = (slug, slug.replace("-", " ").title(), DSA, f"https://leetcode.com/problems/{slug}/")
    if not 1 <= len(slugs) <= 50:
        raise HTTPException(422, "Provide between 1 and 50 distinct problems.")
    return list(slugs.values())


async def public_items(platform, handle):
    async with httpx.AsyncClient(timeout=10, follow_redirects=False) as client:
        if platform == "github":
            response = await client.get(f"https://api.github.com/users/{handle}/repos",
                                        params={"sort":"pushed", "per_page":50, "type":"owner"})
        else:
            response = await client.get("https://codeforces.com/api/user.status",
                                        params={"handle":handle, "from":1, "count":100})
        response.raise_for_status()
        data = response.json()
    if platform == "github":
        mapping = {"Python":"Python", "JavaScript":JS, "TypeScript":JS, "HTML":UX, "CSS":UX}
        return [(str(r["id"]), r["full_name"], mapping.get(r["language"], GIT),
                 r["html_url"]) for r in data
                if not r["fork"] and r["size"] and r["owner"]["login"].casefold() == handle.casefold()
                and r["html_url"].startswith("https://github.com/")]
    if data["status"] != "OK":
        raise ValueError("Could not load submissions")
    problems = {}
    for row in data["result"]:
        p = row["problem"]
        if row.get("verdict") != "OK" or not p.get("contestId"):
            continue
        key = f'{p["contestId"]}/{p["index"]}'
        problems[key] = (key, p["name"], DSA, "https://codeforces.com/problemset/problem/" + key)
    return list(problems.values())[:50]


@router.post("/preview")
@router.post("/apply")
async def import_items(data: ImportRequest, request: Request,
                       user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    apply = request.url.path.endswith("/apply")
    if apply and not data.selected:
        raise HTTPException(422, "Select items before importing.")
    try:
        rows = (submitted_links(data.links) if data.platform == "leetcode"
                else await public_items(data.platform, data.handle))
    except (httpx.HTTPError, KeyError, TypeError, ValueError, AttributeError):
        raise HTTPException(502, "Check the public handle or retry after the provider rate limit resets.")
    return await save_items(data, rows, apply, user, db)


async def save_items(data, rows, apply, user, db):
    service = SkillService(db)
    catalog = {s.name:s.id for s in await service.list_skills()}
    ids = {key: uuid5(NAMESPACE_URL, f"think2act/{data.platform}/{key}") for key, *_ in rows}
    if apply and not set(data.selected).issubset(ids):
        raise HTTPException(409, "Public results changed. Preview them again.")
    await db.scalar(select(User.id).where(User.id == user.id).with_for_update())
    source = data.platform.upper()
    origin = "Self-reported" if source == "LEETCODE" else "Public"
    seen = set(await db.scalars(select(Evidence.source_id).where(
        Evidence.user_id == user.id, Evidence.source_type == source,
        Evidence.source_id.in_(list(ids.values()))
    )))
    items = []
    added = 0
    for key, name, skill, url in rows:
        if apply and key in data.selected and ids[key] not in seen:
            await service.add_evidence_and_recalculate(user.id, EvidenceCreate(
                skill_id=catalog[skill], source_type=source, source_id=ids[key],
                strength={"GITHUB":4, "CODEFORCES":2, "LEETCODE":1}[source],
                description=f"{origin} {data.platform} / {data.handle} / {name} / {url}"
            ), commit=False)
            seen.add(ids[key])
            added += 1
        items.append(dict(key=key, title=name, skill=skill, url=url, imported=ids[key] in seen))
    if added:
        await ActivityRepository(db).create(user.id, "EVIDENCE_IMPORTED",
            f"Imported {added} {data.platform} records", description=data.handle)
        await db.commit()
    return {"items":items, "added":added}
