"""Operator-only aggregate usage report. Run with python -m app.metrics."""
import asyncio
from datetime import datetime, timedelta, timezone
from sqlalchemy import func, select
from app.core.database import AsyncSessionLocal, engine
from app.models.activity import ActivityEvent


async def report(db):
    rows = await db.execute(select(ActivityEvent.event_type,func.count(),
        func.count(func.distinct(ActivityEvent.user_id))).where(
        ActivityEvent.occurred_at >= datetime.now(timezone.utc)-timedelta(days=28)
    ).group_by(ActivityEvent.event_type))
    return {kind:dict(events=count,accounts=accounts) for kind,count,accounts in rows}


async def main():
    async with AsyncSessionLocal() as db:
        print(await report(db))
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
