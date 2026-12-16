from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, text

from .database_settings import (
    connection_url,
    primary_database_url,
    read_connection,
    save_connection,
    settings_path,
)

router = APIRouter(prefix='/admin/database')


def administrator(request: Request):
    from .identity import ready_identity
    if not ready_identity(request)['is_superadmin']:
        raise HTTPException(403, 'Only superadmin can configure the primary database.')


class ConnectionDetails(BaseModel):
    host: str = Field(min_length=1, max_length=253, pattern=r'^[A-Za-z0-9.:_-]+$')
    port: int = Field(default=5432, ge=1, le=65535)
    database: str = Field(min_length=1, max_length=128)
    username: str = Field(min_length=1, max_length=128)
    password: str = Field(default='', max_length=4096)
    sslmode: Literal['require', 'verify-ca', 'verify-full', 'prefer', 'disable'] = 'require'


@router.get('', dependencies=[Depends(administrator)])
def details():
    from .db import engine
    saved = read_connection()
    return {'configured': saved is not None,
            'connection': {k: v for k, v in (saved or {}).items() if k != 'password'},
            'password_saved': bool(saved and saved.get('password')),
            'restart_required': engine.url.render_as_string(hide_password=False) != primary_database_url(),
            'source': 'Admin settings' if saved is not None else 'Environment (.env)',
            'active_backend': engine.dialect.name}


def resolved(body):
    values = body.model_dump()
    saved = read_connection()
    if not values['password'] and saved:
        values['password'] = saved['password']
    if not values['password']:
        raise HTTPException(422, 'A database password is required.')
    return values


def check(values):
    engine = None
    try:
        engine = create_engine(connection_url(values), pool_pre_ping=True)
        with engine.connect() as connection:
            connection.execute(text('SELECT 1'))
    except Exception:
        # Driver messages can contain connection credentials; never expose them.
        raise HTTPException(422, 'Connection failed. Check server address, network access, credentials and TLS configuration.') from None
    finally:
        if engine is not None:
            engine.dispose()


@router.post('/test', dependencies=[Depends(administrator)])
def test_connection(body: ConnectionDetails):
    check(resolved(body))
    return {'message': 'PostgreSQL connection succeeded.'}


@router.put('', dependencies=[Depends(administrator)])
def update_connection(body: ConnectionDetails):
    values = resolved(body)
    check(values)
    save_connection(values)
    return {'message': 'Connection saved. Restart the API and worker to apply. Existing data is not migrated automatically.'}


@router.delete('', dependencies=[Depends(administrator)])
def clear_connection():
    settings_path().unlink(missing_ok=True)
    return {'message': 'Saved connection removed. Restart the API and worker to use environment settings.'}
