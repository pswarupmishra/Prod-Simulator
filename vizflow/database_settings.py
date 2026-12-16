"""Persistent primary database configuration, independent of either database."""
import json
import os
from pathlib import Path

from sqlalchemy.engine import URL

from .config import ROOT


def settings_path():
    return Path(os.environ.get('VIZFLOW_DATABASE_SETTINGS_FILE', str(ROOT / 'data' / 'database-connection.json')))


def read_connection():
    path = settings_path()
    if not path.exists():
        return None
    # Invalid saved settings must fail explicitly, never silently select another DB.
    return json.loads(path.read_text())


def connection_url(values):
    return URL.create('postgresql+psycopg', username=values['username'], password=values['password'],
                      host=values['host'], port=values['port'], database=values['database'],
                      query={'sslmode': values['sslmode'], 'connect_timeout': '10'}).render_as_string(hide_password=False)


def primary_database_url():
    from .config import get_settings
    saved = read_connection()
    return connection_url(saved) if saved is not None else get_settings().database_url


def save_connection(values):
    path = settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    import tempfile
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix='.database-')
    try:
        with os.fdopen(descriptor, 'w') as stream:
            json.dump(values, stream)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
