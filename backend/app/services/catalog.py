"""Editable product benchmarks. Scores are practice targets, not hiring predictions."""
from sqlalchemy import select
from app.models.learning import Role, RoleSkill, LearningResource, LearningResourceSkill
from app.models.skill import Skill

DSA = "Data Structures & Algorithms"
SQL = "SQL & PostgreSQL"
GIT = "Git & Version Control"
WEB = "React & TypeScript"
DOCKER = "Docker & Containers"
CLOUD = "AWS Cloud"
DATA = "Data Analysis"
TEST = "Automated Testing"
UX = "HTML & CSS"
JS = "JavaScript"
ROLES = {
    "Backend Software Engineer": {"Python":80, "FastAPI":75, SQL:75, DOCKER:65, DSA:70, GIT:70, CLOUD:60},
    "Frontend Developer": {WEB: 80, JS: 80, UX: 75, TEST: 60, GIT: 60, DSA: 50},
    "Full Stack Developer": {WEB: 75, JS: 70, "FastAPI": 75, SQL: 70, "Python": 70, DOCKER: 55, GIT: 65},
    "Data Analyst": {SQL: 85, DATA: 80, "Python": 70, GIT: 45},
    "Data Engineer": {"Python": 80, SQL: 85, DATA: 65, CLOUD: 70, DOCKER: 65, TEST: 60},
    "Machine Learning Engineer": {"Python": 85, DATA: 80, "Machine Learning": 85, SQL: 60, DOCKER: 60, TEST: 65},
    "DevOps Engineer": {DOCKER: 85, CLOUD: 80, GIT: 75, "Linux": 80, "Python": 60, TEST: 55},
    "QA Automation Engineer": {TEST: 85, "Python": 75, JS: 60, SQL: 60, GIT: 60},
    "Software Engineer": {DSA: 80, "Python": 75, TEST: 70, GIT: 70, SQL: 65},
}
PRACTICE = {
    "Python": ("Parse a CSV and handle invalid rows", "a command-line expense report with tests", "https://docs.python.org/3/tutorial/"),
    SQL: ("Compare query plans before and after indexing", "a reporting database with joins and indexes", "https://www.postgresql.org/docs/current/tutorial.html"),
    "FastAPI": ("Validate request data and test error responses", "a documented task API with pagination", "https://fastapi.tiangolo.com/tutorial/"),
    DSA: ("Solve an array problem and explain its complexity", "a searchable collection with benchmarked algorithms", "https://docs.python.org/3/tutorial/datastructures.html"),
    GIT: ("Practice branching, merging and resolving a conflict", "a versioned project with release notes", "https://git-scm.com/book/en/v2"),
    WEB: ("Build a typed form with validation", "a responsive dashboard with loading and error states", "https://react.dev/learn"),
    JS: ("Practice promises and array transformations", "a filterable catalog with asynchronous loading", "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide"),
    UX: ("Practice semantics, keyboard navigation and grid layouts", "an accessible responsive portfolio", "https://developer.mozilla.org/en-US/docs/Learn_web_development"),
    TEST: ("Write boundary tests and parameterized cases", "a regression suite with reproducible fixtures", "https://docs.pytest.org/en/stable/getting-started.html"),
    DOCKER: ("Build an image and inspect container logs", "a local application stack with Compose", "https://docs.docker.com/get-started/"),
    CLOUD: ("Compare storage and compute options", "a documented cloud architecture and cost estimate", "https://docs.aws.amazon.com/"),
    "Linux": ("Practice processes, permissions and log filtering", "a local system resource dashboard", "https://ubuntu.com/tutorials/command-line-for-beginners"),
    DATA: ("Clean missing values and group records", "an exploratory notebook with three findings", "https://pandas.pydata.org/docs/getting_started/"),
    "Machine Learning": ("Compare a baseline and a classifier on held-out data", "a reproducible prediction pipeline with error analysis", "https://scikit-learn.org/stable/getting_started.html"),
}


async def seed_catalog(db, seeds):
    # Serialize the first load across workers on PostgreSQL.
    if db.get_bind().dialect.name == "postgresql":
        from sqlalchemy import text
        await db.execute(text("SELECT pg_advisory_xact_lock(31249018)"))
    defaults = {s["name"]: s for s in seeds}
    skills = {s.name: s for s in (await db.scalars(select(Skill))).all()}
    roles = {r.name for r in (await db.scalars(select(Role))).all()}
    linked = set(await db.scalars(select(LearningResourceSkill.skill_id)))
    for name, (exercise, _, url) in PRACTICE.items():
        if name not in skills:
            skills[name] = Skill(**defaults[name]) if name in defaults else Skill(name=name, category="Engineering", description=exercise)
            db.add(skills[name])
            await db.flush()
        skill = skills[name]
        if skill.id not in linked:
            resource = LearningResource(title=name + " reference", provider="Documentation",
                                        url=url, difficulty="Beginner", description=exercise)
            db.add(resource)
            await db.flush()
            db.add(LearningResourceSkill(resource_id=resource.id, skill_id=skill.id))
    for name, levels in ROLES.items():
        if name in roles:
            continue
        role = Role(name=name, category="Technology")
        db.add(role)
        await db.flush()
        for skill, level in levels.items():
            db.add(RoleSkill(role_id=role.id, skill_id=skills[skill].id, required_level=level,
                             importance="HIGH" if level >= 70 else "MEDIUM"))
    await db.commit()
