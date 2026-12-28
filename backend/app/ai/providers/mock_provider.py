"""Deterministic offline coach and fallback. All writes go through proposal review."""
import re

from app.ai.providers.base import BaseAIProvider, AIProviderResponse, AIToolCall


class MockAIProvider(BaseAIProvider):
    async def generate_response(self, system_prompt, messages, tools=None, context=None):
        ctx = context or {}
        message = messages[-1]["content"].strip()
        text = message.lower()
        notes = ctx.get("coach_notes", "")
        tasks = ctx.get("recent_tasks", [])
        gaps = ctx.get("skill_gaps", [])
        sprint = ctx.get("user", {}).get("preferred_sprint_minutes", 45)
        calls = []
        if not ctx.get("breakdown") and ("roadmap" in text or "learning plan" in text) and ctx.get("role_id"):
            content = "Review a learning plan for " + ctx["role_benchmark"] + " based on your current gaps."
            calls.append(AIToolCall(name="create_roadmap", arguments={}))
        elif not ctx.get("breakdown") and "break down" in text and ctx.get("active_goals"):
            goal = next((g for g in ctx["active_goals"] if g["title"].casefold() in text), None)
            if goal:
                for stage in ["Define success for ", "Complete a first draft of ", "Review progress on "]:
                    calls.append(AIToolCall(name="create_task", arguments={"title":(stage+goal["title"])[:255],
                        "goal_id":goal["id"], "estimated_minutes":sprint}))
                content = "Review these three steps for your goal."
            else:
                content = "Name an active goal to break it into linked steps."
        elif ctx.get("breakdown") or re.search(r"^(create|add|break down)\b", text):
            thought = re.sub(r"^(?:create|add|break down)(?: a)?(?: tasks?)?[: ]+", "", message, flags=re.I)
            parts = re.split(r"[;\n,]+|\s+and\s+(?=apply|finish|update|test|build|review|write|study|learn|solve|submit|read|practice)", thought, flags=re.I)
            for part in parts:
                title = re.sub(r"^(?:and |I need to |I should )", "", part.strip(), flags=re.I).strip(" .")
                if not title:
                    continue
                minutes = re.search(r"(\d+)\s*(min|hour|hr)", title, re.I)
                duration = int(minutes[1]) * (1 if minutes[2].lower()=="min" else 60) if minutes else sprint
                matched = next((s for s in ctx.get("skill_gaps", [])
                                if s["skill_name"].split()[0].casefold() in title.casefold()), None)
                calls.append(AIToolCall(name="create_task", arguments={
                    **({"skill_id":matched["skill_id"]} if matched else {}),
                    "title": title, "estimated_minutes": duration,
                    "priority": "HIGH" if "urgent" in title.lower() else "MEDIUM"
                }))
            content = "Review the proposed actions and estimates before saving."
        elif re.search(r"^(complete|finish|mark)\b", text):
            matches = [t for t in tasks if t["title"].lower() in text]
            if len(matches) == 1:
                calls.append(AIToolCall(name="complete_task", arguments={"task_id":matches[0]["id"]}))
                content = "Review this completion before I record it."
            else:
                content = "Please include one exact open task title."
        elif any(w in text for w in ("progress", "productivity", "accomplish", "performance", "done today")):
            day, week = ctx.get("today", {}), ctx.get("week", {})
            advice = ("Try a shorter block with notifications off." if day.get("distraction_minutes",0)>5
                      else f"Try one {sprint}-minute sprint on your next priority.")
            content = (f"Today you completed {day.get('completed',0)} of {day.get('planned',0)} tasks "
                       f"with {ctx.get('today_focus_mins',0)} focused minutes. Your score is {day.get('score',0)}/100, "
                       f"split equally between completion and focus ratio ({ctx.get('focus_ratio',0)}%). "
                       f"Your seven-day average on active days is {week.get('average',0)}. {advice}")
        elif any(w in text for w in ("plan", "schedule", "what should i do", "work on", "prioritize")) and tasks:
            slots = ctx.get("available_blocks", [])
            if "tomorrow" in text or "today" in text:
                from datetime import datetime, timedelta
                from zoneinfo import ZoneInfo
                zone = ZoneInfo(ctx["user"]["timezone"])
                day = datetime.fromisoformat(ctx["now"]).date() + timedelta(days=int("tomorrow" in text))
                slots = [s for s in slots if datetime.fromisoformat(s["start_at"]).astimezone(zone).date() == day]
            requested = [t for t in tasks if t["title"].lower() in text]
            if requested:
                slots = [s for s in slots if s["task_id"] == requested[0]["id"]]
            used = set()
            for slot in slots:
                if slot["task_id"] in used:
                    continue
                used.add(slot["task_id"])
                calls.append(AIToolCall(name="schedule_task", arguments=slot))
                if len(calls) == 4 or requested:
                    break
            content = ("These blocks fit your work hours and avoid existing bookings. Review each time before adding it."
                       if calls else "No new block fits the requested window. Check existing bookings or shorten a task.")
        elif gaps:
            gap = next((g for g in gaps if g["skill_name"].split()[0].lower() in text), gaps[0])
            name = gap["skill_name"]
            content = (f"Your {ctx['role_benchmark']} benchmark is {ctx['readiness']}%. "
                       f"{name} has a remaining gap of {gap['gap']} points. "
                       f"Try a {sprint}-minute practice session and record what you learned.")
            if any(w in text for w in ("learn", "practice", "task", "study", "plan", "work on", "should i do")):
                calls.append(AIToolCall(name="create_task", arguments={
                    "title": f"Practice {name} and document one example", "skill_id":gap["skill_id"],
                    "estimated_minutes":sprint, "category":"Learning"
                }))
        else:
            content = "I can break down a thought, propose a plan or review your progress."
        if notes and not calls and not ctx.get("breakdown"):
            content += " Your saved reminder: " + notes
        return AIProviderResponse(content="Local coach · " + content, tool_calls=calls)
