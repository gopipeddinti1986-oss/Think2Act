"""Run once every ten minutes from a single scheduler."""
import asyncio
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
import json
import logging
import smtplib
import ssl

from pywebpush import webpush
from sqlalchemy import select
from app.core.config import settings
from app.core.database import AsyncSessionLocal, engine
from app.models.user import User, UserProfile
from app.models.job import JobApplication
from app.api.v1.connections import sync_account
from app.api.v1.execution import reminders
from app.services.daily import user_zone
from app.services.connections import read_links
from app.services.productivity_service import ProductivityService


def deliver(channel, target, text):
    if channel == "push":
        webpush(subscription_info=target, data=json.dumps({"text":text}), timeout=10,
                vapid_private_key=settings.VAPID_PRIVATE_KEY, vapid_claims={"sub":settings.VAPID_SUBJECT})
        return
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = settings.SMTP_FROM, target, "Think2Act update"
    msg.set_content(text+"\n"+settings.APP_ORIGIN+"/dashboard")
    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as client:
        client.starttls(context=ssl.create_default_context())
        client.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        client.send_message(msg)


async def run_user(db, user, now):
    config = dict(user.profile.automation or {})
    links = read_links(user)
    local = now.astimezone(await user_zone(db,user.id))
    day = local.date().isoformat()
    if config.get("sync") and config.get("last_sync") != local.strftime("%Y%m%d%H"):
        for name in ("google","microsoft","github"):
            if name in links:
                try:
                    await sync_account(user, db, name)
                except Exception:
                    logging.warning("Scheduled %s sync failed", name)
                    await db.rollback()
                    await db.refresh(user, ["profile","connection_vault","email","id"])
        config["last_sync"] = local.strftime("%Y%m%d%H")
    messages = {}
    if local.hour >= 8 and (user.profile.job_preferences or {}).get("discover") and config.get("last_discovery") != day:
        from app.api.v1.career import discover_jobs
        result = await discover_jobs(user,db)
        if result["added"]:
            messages["listings"] = f'{result["added"]} new job listings available for review.'
        config["last_discovery"] = day
    if local.hour >= 8:
        if config.get("daily"):
            items = await reminders(user, db)
            messages["day"] = f"Plan your day. {len(items)} current reminders in Think2Act."
        if config.get("weekly") and local.weekday() == 0:
            week = await ProductivityService(db).get_progress_trends(user.id, 7)
            messages["week"] = f"Seven-day review: {week.total_completed_tasks} tasks completed and {week.total_focus_hours} focus hours."
        if config.get("followups"):
            due = await db.scalar(select(JobApplication.id).where(JobApplication.user_id==user.id,
                JobApplication.follow_up_at<=local.date(), JobApplication.status.not_in(["REJECTED","WITHDRAWN"])))
            if due:
                messages["jobs"] = "Check your application follow-ups today."
    if config.get("deadlines"):
        for item in await reminders(user,db):
            if now-timedelta(minutes=10) <= item["at"] <= now+timedelta(minutes=15):
                messages["due"+str(item["task_id"])+item["at"].isoformat()] = "A task or planned block needs attention."
    sent = {k:v for k,v in config.get("sent",{}).items() if v == day}
    for channel, target in [("email",user.email if config.get("email") else None),("push",links.get("push"))]:
        pending = {channel+k:v for k,v in messages.items() if channel+k not in sent}
        if not target or not pending:
            continue
        try:
            await asyncio.to_thread(deliver, channel, target, " ".join(dict.fromkeys(pending.values())))
        except Exception:
            logging.warning("Scheduled %s delivery failed", channel)
        else:
            sent.update({k:day for k in pending})
    user.profile.automation = {**config,"sent":sent}
    await db.commit()


async def process_accounts():
    failed = False
    async with AsyncSessionLocal() as db:
        ids = list(await db.scalars(select(User.id).join(UserProfile).where(User.is_active.is_(True),
                                                                           (UserProfile.automation["sync"].as_boolean().is_(True)
                                                                            | UserProfile.automation["daily"].as_boolean().is_(True)
                                                                            | UserProfile.automation["weekly"].as_boolean().is_(True)
                                                                            | UserProfile.automation["followups"].as_boolean().is_(True)
                                                                            | UserProfile.automation["deadlines"].as_boolean().is_(True)
                                                                            | UserProfile.job_preferences["discover"].as_boolean().is_(True)))))
    for key in ids:
        async with AsyncSessionLocal() as db:
            try:
                user = await db.get(User, key)
                if user and user.is_active:
                    await run_user(db, user, datetime.now(timezone.utc))
            except Exception:
                failed = True
                logging.error("Scheduled account processing failed")
    return failed


async def main():
    try:
        if await process_accounts():
            raise SystemExit(1)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
