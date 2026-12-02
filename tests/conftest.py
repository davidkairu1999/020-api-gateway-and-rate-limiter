"""Injected upstream transport and deterministic monotonic time; no sockets."""

import json
from dataclasses import dataclass

import httpx
import pytest
from fastapi.testclient import TestClient

from api_gateway.app import create_app

CATALOG = {
    "items": [{"id": 1, "name": "Demo notebook"}, {"id": 2, "name": "Demo pencil"}]
}


@dataclass
class MutableClock:
    value: float = 100.0

    def __call__(self):
        return self.value


@pytest.fixture
def clock():
    return MutableClock()


@pytest.fixture
def observed():
    return []


@pytest.fixture
def transport(observed):
    def handle(request):
        observed.append(request)
        if request.url.port == 9101 and request.method == "GET":
            if request.url.path == "/catalog":
                return httpx.Response(200, json=CATALOG)
            if request.url.path in ("/catalog/1", "/catalog/2"):
                return httpx.Response(
                    200, json=CATALOG["items"][int(request.url.path[-1]) - 1]
                )
            return httpx.Response(404, json={"upstream_detail": "synthetic-private"})
        if (
            request.url.port == 9102
            and request.method == "POST"
            and request.url.path == "/echo"
        ):
            return httpx.Response(200, json=json.loads(request.content))
        return httpx.Response(500, json={"unexpected": True})

    return httpx.MockTransport(handle)


@pytest.fixture
def app(clock, transport):
    return create_app(
        catalog_port=9101, echo_port=9102, monotonic_clock=clock, transport=transport
    )


@pytest.fixture
def client(app):
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client
