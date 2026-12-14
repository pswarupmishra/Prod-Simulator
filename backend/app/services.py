from __future__ import annotations

import ipaddress
import socket
from datetime import datetime
from io import BytesIO
from typing import Any
from urllib.parse import urlparse

import httpx
import pandas as pd
from fastapi import HTTPException
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from .models import KPI, KPIValue, SourceType
from .schemas import APIConnector


def upsert_values(db: Session, workspace_id: str, kpi_id: str, rows: list[dict], source: SourceType) -> int:
    payload = [
        {"workspace_id": workspace_id, "kpi_id": kpi_id, "observed_at": r["observed_at"], "value": float(r["value"]), "source": source}
        for r in rows
    ]
    if db.bind and db.bind.dialect.name == "sqlite":
        statement = sqlite_insert(KPIValue).values(payload)
        statement = statement.on_conflict_do_update(
            index_elements=["workspace_id", "kpi_id", "observed_at"],
            set_={"value": statement.excluded.value, "source": statement.excluded.source, "ingested_at": datetime.utcnow()},
        )
        db.execute(statement)
    else:
        for row in payload:
            existing = db.query(KPIValue).filter_by(workspace_id=workspace_id, kpi_id=kpi_id, observed_at=row["observed_at"]).one_or_none()
            if existing:
                existing.value, existing.source = row["value"], source
            else:
                db.add(KPIValue(**row))
    db.commit()
    return len(payload)


def parse_csv(contents: bytes, date_column: str, value_column: str) -> list[dict]:
    try:
        frame = pd.read_csv(BytesIO(contents))
    except Exception as exc:
        raise HTTPException(422, f"Could not parse CSV: {exc}") from exc
    if date_column not in frame or value_column not in frame:
        raise HTTPException(422, "Selected date/value columns are missing")
    dates = pd.to_datetime(frame[date_column], errors="coerce")
    values = pd.to_numeric(frame[value_column], errors="coerce")
    if dates.isna().any() or values.isna().any():
        raise HTTPException(422, "CSV contains invalid date or numeric values")
    return [{"observed_at": d.to_pydatetime(), "value": v} for d, v in zip(dates, values)]


def _get_path(value: Any, path: str) -> Any:
    for part in filter(None, path.split(".")):
        value = value[int(part)] if isinstance(value, list) else value[part]
    return value


def _reject_private_host(url: str) -> None:
    host = urlparse(url).hostname
    if not host:
        raise HTTPException(422, "Invalid connector URL")
    try:
        addresses = socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)
        if any(ipaddress.ip_address(item[4][0]).is_private or ipaddress.ip_address(item[4][0]).is_loopback for item in addresses):
            raise HTTPException(422, "Private network API targets are not allowed")
    except socket.gaierror as exc:
        raise HTTPException(422, "API hostname could not be resolved") from exc


def fetch_api_rows(connector: APIConnector) -> list[dict]:
    _reject_private_host(connector.url)
    with httpx.Client(timeout=20, follow_redirects=False) as client:
        response = client.get(connector.url, headers=connector.headers)
        response.raise_for_status()
        payload = response.json()
    records = _get_path(payload, connector.records_path) if connector.records_path else payload
    if not isinstance(records, list):
        raise HTTPException(422, "API records path must resolve to a list")
    try:
        return [{"observed_at": pd.to_datetime(_get_path(row, connector.date_path)).to_pydatetime(), "value": float(_get_path(row, connector.value_path))} for row in records]
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(422, "API response does not match the configured paths") from exc
