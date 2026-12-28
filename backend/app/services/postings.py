import html
import re

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator
from app.services import catalog as c

ALIASES = {
    c.SQL: "sql|postgres|postgresql|mysql", c.GIT: "git|github",
    c.WEB: "react|reactjs|typescript", c.DOCKER: "docker|containers",
    c.CLOUD: "aws|amazon web services", c.DATA: "data analysis|pandas|excel",
    c.TEST: "automated testing|pytest|playwright|selenium",
    c.UX: "html|css", c.DSA: "data structures|algorithms",
}
for role in c.ROLES.values():
    for skill in role:
        ALIASES.setdefault(skill, re.escape(skill))


def skills(text):
    return [name for name, pattern in ALIASES.items()
            if re.search(r"\b(?:" + pattern + r")\b", text, re.I)]


class Posting(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=255)
    company: str = Field(min_length=1, max_length=255)
    location: str = Field(default="Unspecified", max_length=255)
    salary_range: str | None = Field(default=None, max_length=100)
    source_url: HttpUrl | None = None
    description: str = Field(min_length=1, max_length=30000)
    required_level: int = Field(default=60, ge=1, le=100)

    @field_validator("source_url")
    @classmethod
    def safe_link(cls, value):
        if value and (value.scheme != "https" or value.username or value.password or len(str(value)) > 1024):
            raise ValueError("Use a public HTTPS link")
        return value


async def board(token):
    url = f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true"
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            async with client.stream("GET", url) as response:
                response.raise_for_status()
                data = bytearray()
                async for part in response.aiter_bytes():
                    data.extend(part)
                    if len(data) > 12_000_000:
                        raise HTTPException(413, "Board too large. Paste an individual posting.")
        import json
        results = []
        for row in json.loads(data)["jobs"][:100]:
            plain = re.sub(r"<[^>]+>", " ", html.unescape(row.get("content") or ""))
            try:
                results.append(Posting(title=row["title"], company=row.get("company_name") or token,
                                       location=(row.get("location") or {}).get("name") or "Unspecified",
                                       description=" ".join(html.unescape(plain).split())[:30000],
                                       source_url=row["absolute_url"]))
            except ValueError:
                continue
        return results
    except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError):
        raise HTTPException(502, "Could not read this board. Check the token or paste a listing.")
