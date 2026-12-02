"""Bundled synthetic services and loopback-only process launch settings."""

import sys

import pytest
from fastapi.testclient import TestClient

from api_gateway import cli
from api_gateway.upstreams import create_upstream_app


def test_bundled_catalog_and_echo_service_contracts():
    with TestClient(create_upstream_app("catalog")) as catalog:
        assert catalog.get("/health").json() == {"status": "ok", "service": "catalog"}
        assert catalog.get("/catalog").json() == {
            "items": [
                {"id": 1, "name": "Demo notebook"},
                {"id": 2, "name": "Demo pencil"},
            ]
        }
        assert catalog.get("/catalog/2").json() == {"id": 2, "name": "Demo pencil"}
        assert catalog.get("/catalog/99999").status_code == 404
        assert catalog.post("/catalog", json={}).status_code == 405
    with TestClient(create_upstream_app("echo")) as echo:
        assert echo.get("/health").json() == {"status": "ok", "service": "echo"}
        response = echo.post("/echo", json={"message": "  Synthetic echo  "})
        assert response.status_code == 200 and response.json() == {
            "message": "Synthetic echo"
        }
        assert echo.post("/echo", json={"message": "x" * 501}).status_code == 422


def test_gateway_and_both_upstream_launchers_use_loopback(monkeypatch):
    calls = []
    monkeypatch.setattr(
        cli.uvicorn, "run", lambda app, **options: calls.append(options)
    )
    commands = [
        ["serve", "--catalog-port", "9101", "--echo-port", "9102", "--port", "9100"],
        ["upstream", "catalog", "--port", "9101"],
        ["upstream", "echo", "--port", "9102"],
    ]
    for command in commands:
        monkeypatch.setattr(sys, "argv", ["api-gateway", *command])
        assert cli.main() == 0
    assert [call["port"] for call in calls] == [9100, 9101, 9102]
    assert all(
        call["host"] == "127.0.0.1" and call["access_log"] is False for call in calls
    )


def test_cli_version_and_port_validation_are_safe(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["api-gateway", "--version"])
    with pytest.raises(SystemExit) as stopped:
        cli.main()
    assert stopped.value.code == 0
    assert capsys.readouterr().out.strip() == "api-gateway 1.0.0"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "api-gateway",
            "serve",
            "--catalog-port",
            "http://synthetic.invalid/private",
            "--echo-port",
            "9102",
        ],
    )
    with pytest.raises(SystemExit) as stopped:
        cli.main()
    assert stopped.value.code == 2
    assert "synthetic.invalid" not in capsys.readouterr().err
