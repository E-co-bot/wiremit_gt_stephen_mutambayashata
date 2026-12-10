"""GET /health"""

import dataclasses

from fastapi.testclient import TestClient

from app.main import create_app


def test_health_ok_when_database_is_up(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_error_when_database_is_unreachable(test_settings):
    # Point the app at a port where no database is listening.
    broken = dataclasses.replace(test_settings, db_host="127.0.0.1", db_port=1)

    with TestClient(create_app(broken)) as client:
        response = client.get("/health")

    assert response.status_code == 503
    assert response.json()["status"] == "error"
