import json
import stat
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url

from vizflow import database_settings as settings
from vizflow.config import get_settings
from vizflow.database_admin import administrator
from vizflow.main import app


@pytest.fixture
def connection_file(tmp_path, monkeypatch):
    path = tmp_path / 'connection.json'
    monkeypatch.setenv('VIZFLOW_DATABASE_SETTINGS_FILE', str(path))
    return path


def values():
    return {'host': 'postgres.example.internal', 'port': 5432, 'database': 'vizflow',
            'username': 'ops', 'password': 'p@ss/%:#', 'sslmode': 'require'}


def test_precedence_permissions_and_no_silent_fallback(connection_file):
    assert settings.primary_database_url() == get_settings().database_url
    settings.save_connection(values())
    url = make_url(settings.primary_database_url())
    assert url.password == values()['password']
    assert url.host == values()['host']
    assert stat.S_IMODE(connection_file.stat().st_mode) == 0o600
    connection_file.write_text('{invalid')
    with pytest.raises(json.JSONDecodeError):
        settings.primary_database_url()


def test_admin_settings_mask_secret_retain_password_and_clear(connection_file):
    app.dependency_overrides[administrator] = lambda: None
    try:
        client = TestClient(app)
        with patch('vizflow.database_admin.check') as check:
            assert client.put('/api/v1/admin/database', json=values()).status_code == 200
            check.assert_called_once_with(values())
            result = client.get('/api/v1/admin/database').json()
            assert 'password' not in result['connection']
            assert values()['password'] not in json.dumps(result)
            assert result['restart_required']
            changed = {**values(), 'password': '', 'database': 'other'}
            assert client.put('/api/v1/admin/database', json=changed).status_code == 200
            assert settings.read_connection()['password'] == values()['password']
            assert client.delete('/api/v1/admin/database').status_code == 200
            assert not connection_file.exists()
    finally:
        app.dependency_overrides.pop(administrator, None)


def test_connection_settings_require_authentication(connection_file):
    assert TestClient(app).get('/api/v1/admin/database').status_code == 401
