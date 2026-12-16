"""Request-local context boundaries, including indirect object-ID access."""

from fastapi import HTTPException
from sqlalchemy import and_, or_, false, select, event
from sqlalchemy.orm import with_loader_criteria
from .db import Base
from .models import KPILibraryScope


def matches(grants, site, process, plant):
    return any(
        g["site"] == site
        and (not g.get("process") or g["process"] == process)
        and (not g.get("plant") or g["plant"] == plant)
        for g in grants
    )


def restrict_session(session, grants, workspaces=None, active_workspace=None):
    scope = KPILibraryScope.__table__
    allowed = (
        or_(
            *[
                and_(
                    scope.c.site == g["site"],
                    scope.c.process == g["process"] if g.get("process") else True,
                    scope.c.plant == g["plant"] if g.get("plant") else True,
                )
                for g in grants
            ]
        )
        if grants
        else (True if grants is None else false())
    )
    allowed = and_(
        allowed,
        scope.c.workspace.in_(workspaces) if workspaces is not None else True,
        scope.c.workspace == active_workspace if active_workspace else True,
    )
    cache = {scope.name: allowed}

    def criterion(table, visiting=()):
        if table.name in cache:
            return cache[table.name]
        if table.name in visiting:
            return None
        clauses = []
        for column in table.columns:
            for fk in column.foreign_keys:
                parent = fk.column.table
                condition = criterion(parent, (*visiting, table.name))
                if condition is not None:
                    clauses.append(column.in_(select(fk.column).where(condition)))
        # Legacy unit-only historical data cannot be safely attributed to a context.
        if (
            not clauses
            and table.name in {"observations", "snapshots"}
            and (grants is not None or active_workspace not in {None, "Production"})
        ):
            clauses.append(false())
        result = and_(*clauses) if clauses else None
        cache[table.name] = result
        return result

    restrictions = [
        (mapper.class_, criterion(mapper.local_table))
        for mapper in Base.registry.mappers
        if not mapper.local_table.name.startswith("access_")
    ]
    restrictions = [(cls, condition) for cls, condition in restrictions if condition is not None]

    @event.listens_for(session, "do_orm_execute")
    def filter_queries(state):
        if state.is_select:
            state.statement = state.statement.options(
                *[
                    with_loader_criteria(cls, condition, include_aliases=True)
                    for cls, condition in restrictions
                ]
            )

    @event.listens_for(session, "before_flush")
    def validate_writes(db, *_):
        for obj in db.new | db.dirty | db.deleted:
            table = obj.__table__
            if table.name.startswith("access_"):
                continue
            if isinstance(obj, KPILibraryScope):
                if obj.workspace is None:
                    obj.workspace = "Production"
                if (
                    (grants is not None and not matches(grants, obj.site, obj.process, obj.plant))
                    or (workspaces is not None and obj.workspace not in workspaces)
                    or (active_workspace and obj.workspace != active_workspace)
                ):
                    raise HTTPException(403, "Library context access is not assigned.")
                continue
            condition = criterion(table)
            if condition is None:
                continue
            for column in table.columns:
                for fk in column.foreign_keys:
                    parent_condition = criterion(fk.column.table)
                    if parent_condition is not None:
                        value = getattr(obj, column.key)
                        if value is None and column.nullable and fk.column.table is table:
                            continue
                        if value is None or not db.connection().scalar(
                            select(fk.column).where(fk.column == value, parent_condition).limit(1)
                        ):
                            raise HTTPException(403, "Library context access is not assigned.")
            if table.name in {"observations", "snapshots"} and (
                grants is not None or active_workspace not in {None, "Production"}
            ):
                raise HTTPException(403, "Unit-only legacy data requires superadmin.")
