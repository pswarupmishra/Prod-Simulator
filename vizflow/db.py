from pathlib import Path

from fastapi import Header
from sqlalchemy import create_engine, event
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
    engine = create_engine(url, connect_args={"timeout": 10} if url.startswith("sqlite") else {})
    if url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def sqlite_pragmas(connection, _):
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=10000")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()

    return engine


engine = _engine(get_settings().database_url)
SessionLocal = sessionmaker(engine, expire_on_commit=False)
demo_engine = _engine(f"sqlite:///{ROOT / 'data' / 'vizflow-demo.db'}")
DemoSessionLocal = sessionmaker(demo_engine, expire_on_commit=False)


def get_db(x_data_mode: str = Header(default="primary")):
    session_factory = DemoSessionLocal if x_data_mode == "demo" else SessionLocal
    if x_data_mode == "demo":
        Base.metadata.create_all(demo_engine)
    with session_factory() as session:
        yield session
