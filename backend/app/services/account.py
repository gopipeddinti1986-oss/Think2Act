from sqlalchemy import select
from app.core.database import Base


def owned_rows(user_id):
    """Follow child ownership only, never links to shared catalog records."""
    filters = {}
    for table in Base.metadata.sorted_tables:
        if "user_id" in table.c:
            filters[table] = table.c.user_id == user_id
            continue
        for fk in table.foreign_keys:
            parent = fk.column.table
            if parent in filters and fk.ondelete == "CASCADE":
                filters[table] = fk.parent.in_(select(fk.column).where(filters[parent]))
                break
    return list(filters.items())
