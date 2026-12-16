from pathlib import Path

from fastapi import Header, Request
from sqlalchemy import create_engine, event, inspect
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import ROOT, get_settings


class Base(DeclarativeBase):
    pass


def _engine(url: str):
    if url.startswith("sqlite:///"):
        raw = url.removeprefix("sqlite:///")
        path = Path(raw)
        if not path.is_absolute():
            path = ROOT / path
        path.parent.mkdir(parents=True, exist_ok=True)
        url = f"sqlite:///{path}"
    engine = create_engine(url, pool_pre_ping=True, connect_args={"timeout": 10} if url.startswith("sqlite") else {})
    if url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def sqlite_pragmas(connection, _):
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=10000")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()

    return engine


from .database_settings import primary_database_url

engine = _engine(primary_database_url())
SessionLocal = sessionmaker(engine, expire_on_commit=False)
demo_engine = _engine(get_settings().demo_database_url)
DemoSessionLocal = sessionmaker(demo_engine, expire_on_commit=False)


def ensure_demo_schema_compatibility():
    """Apply small SQLite-only compatibility upgrades without resetting demo data."""
    from .prediction_schema import upgrade_prediction_history
    from .workspace_schema import upgrade_scopes, upgrade_kpi_codes
    with demo_engine.connect() as connection:
        old_codes = any(c['name']=='uq_kpi_set' and 'library_scope_id' not in c['column_names'] for c in inspect(connection).get_unique_constraints('kpi_definitions'))
        if 'workspace' not in {c['name'] for c in inspect(connection).get_columns('kpi_library_scopes')} or old_codes:
            connection.exec_driver_sql('PRAGMA foreign_keys=OFF')
            connection.commit()
            try:
                with connection.begin():
                    upgrade_scopes(connection)
                    upgrade_kpi_codes(connection)
            finally:
                connection.exec_driver_sql('PRAGMA foreign_keys=ON')
                connection.commit()
            if connection.exec_driver_sql('PRAGMA foreign_key_check').fetchall():
                raise RuntimeError('Demo workspace migration failed foreign-key verification')
    with demo_engine.begin() as connection:
        upgrade_prediction_history(connection)
    inspector = inspect(demo_engine)
    if "simulation_input_runs" in inspector.get_table_names():
        if "name" not in {column["name"] for column in inspector.get_columns("simulation_input_runs")}:
            with demo_engine.begin() as connection:
                connection.exec_driver_sql("ALTER TABLE simulation_input_runs ADD COLUMN name VARCHAR(200) NOT NULL DEFAULT ''")
        if "description" not in {column["name"] for column in inspector.get_columns("simulation_input_runs")}:
            with demo_engine.begin() as connection:
                connection.exec_driver_sql("ALTER TABLE simulation_input_runs ADD COLUMN description VARCHAR(1000) NOT NULL DEFAULT ''")
    if "simulation_definitions" not in inspector.get_table_names():
        return
    columns = {item["name"] for item in inspector.get_columns("simulation_definitions")}
    if "is_archived" not in columns:
        with demo_engine.begin() as connection:
            connection.exec_driver_sql("ALTER TABLE simulation_definitions ADD COLUMN is_archived BOOLEAN NOT NULL DEFAULT 0")
    if "configuration" not in columns:
        with demo_engine.begin() as connection:
            connection.exec_driver_sql("ALTER TABLE simulation_definitions ADD COLUMN configuration JSON NOT NULL DEFAULT '{}'")
    if "description" not in columns:
        with demo_engine.begin() as connection:
            connection.exec_driver_sql(
                "ALTER TABLE simulation_definitions ADD COLUMN description VARCHAR(1000) NOT NULL DEFAULT ''"
            )
        inspector = inspect(demo_engine)
    constraints = {item.get("name") for item in inspector.get_unique_constraints("simulation_definitions")}
    if "uq_simulation_dataset" not in constraints:
        return
    connection = demo_engine.raw_connection()
    try:
        connection.executescript(
            """
            PRAGMA foreign_keys=OFF;
            BEGIN;
            ALTER TABLE simulation_definitions RENAME TO simulation_definitions_legacy;
            CREATE TABLE simulation_definitions (
                id VARCHAR(36) NOT NULL PRIMARY KEY,
                simulation_group_id VARCHAR(36) NOT NULL,
                historical_dataset_id VARCHAR(36) NOT NULL,
                name VARCHAR(200) NOT NULL,
                description VARCHAR(1000) NOT NULL DEFAULT '',
                position INTEGER NOT NULL DEFAULT 0,
                configuration JSON NOT NULL DEFAULT '{}',
                is_archived BOOLEAN NOT NULL DEFAULT 0,
                created_by VARCHAR(100) NOT NULL,
                created_at DATETIME NOT NULL,
                edited_at DATETIME NOT NULL,
                CONSTRAINT uq_simulation_group_name UNIQUE (simulation_group_id, name),
                FOREIGN KEY(simulation_group_id) REFERENCES simulation_groups (id) ON DELETE CASCADE,
                FOREIGN KEY(historical_dataset_id) REFERENCES historical_datasets (id) ON DELETE RESTRICT
            );
            INSERT INTO simulation_definitions
                (id, simulation_group_id, historical_dataset_id, name, description, position, configuration, is_archived, created_by, created_at, edited_at)
            SELECT id, simulation_group_id, historical_dataset_id, name, description, position, configuration, is_archived, created_by, created_at, edited_at
            FROM simulation_definitions_legacy;
            DROP TABLE simulation_definitions_legacy;
            CREATE INDEX ix_simulation_definitions_simulation_group_id
                ON simulation_definitions (simulation_group_id);
            CREATE INDEX ix_simulation_definitions_historical_dataset_id
                ON simulation_definitions (historical_dataset_id);
            COMMIT;
            PRAGMA foreign_keys=ON;
            """
        )
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def get_db(request: Request, x_data_mode: str = Header(default="primary")):
    session_factory = DemoSessionLocal if x_data_mode == "demo" else SessionLocal
    if x_data_mode == "demo":
        Base.metadata.create_all(demo_engine)
        ensure_demo_schema_compatibility()
    with session_factory() as session:
        from .identity import ready_identity
        from .context_access import restrict_session
        user = ready_identity(request)
        metadata = request.url.path == '/api/v1/kpi-config' and request.method == 'GET'
        assigned = user['workspaces']
        workspace = request.headers.get('X-Workspace') or ('Production' if user['is_superadmin'] else (assigned[0] if assigned else None))
        if not metadata and not user['is_superadmin'] and workspace not in assigned:
            from fastapi import HTTPException
            raise HTTPException(403, 'Workspace access is not assigned.')
        session.info['workspace'] = None if metadata else workspace
        restrict_session(session, None if user['is_superadmin'] else user['contexts'],
                         None if user['is_superadmin'] else assigned, None if metadata else workspace)
        yield session
