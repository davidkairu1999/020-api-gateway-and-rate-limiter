"""Fixed upstream mappings, bounded HTTP input and explicit header isolation."""

import json
import re

import httpx
import pytest
from fastapi.testclient import TestClient

from api_gateway import service
from api_gateway.app import create_app


def assert_metadata(response):
    assert re.fullmatch(r"[0-9a-f]{32}", response.headers["x-request-id"])
    assert float(response.headers["x-elapsed-ms"]) >= 0
    assert response.headers["x-status-code"] == str(response.status_code)


def test_fixed_route_paths_methods_payloads_and_metadata(client, observed):
    health = client.get("/health")
    assert health.json() == {"status": "ok"}
    assert_metadata(health)
    listing = client.get(
        "/gateway/catalog", headers={"X-Request-ID": "untrusted-inbound-id"}
    )
    assert listing.status_code == 200
    assert listing.json() == {
        "items": [{"id": 1, "name": "Demo notebook"}, {"id": 2, "name": "Demo pencil"}]
    }
    detail = client.get("/gateway/catalog/2")
    assert detail.json() == {"id": 2, "name": "Demo pencil"}
    echo = client.post("/gateway/echo", json={"message": "  Synthetic echo  "})
    assert echo.status_code == 200 and echo.json() == {"message": "Synthetic echo"}
    for response in (listing, detail, echo):
        assert_metadata(response)
    assert (
        len({response.headers["x-request-id"] for response in (listing, detail, echo)})
        == 3
    )
    assert [(request.method, str(request.url)) for request in observed] == [
        ("GET", "http://127.0.0.1:9101/catalog"),
        ("GET", "http://127.0.0.1:9101/catalog/2"),
        ("POST", "http://127.0.0.1:9102/echo"),
    ]
    assert json.loads(observed[-1].content) == {"message": "Synthetic echo"}


def test_unknown_paths_methods_and_upstream_url_controls_never_forward(
    client, observed
):
    requests = [
        client.get("/gateway/arbitrary"),
        client.get("/gateway/catalog/1/extra"),
        client.post("/gateway/catalog", json={}),
        client.get(
            "/gateway/catalog", params={"url": "http://outside.invalid/private"}
        ),
        client.post(
            "/gateway/echo",
            json={"message": "Synthetic", "url": "http://outside.invalid/"},
        ),
    ]
    assert [response.status_code for response in requests] == [404, 404, 405, 422, 422]
    assert observed == []
    for response in requests:
        assert_metadata(response)


@pytest.mark.parametrize("message", [None, " ", "x" * 501, "first\nsecond", 123])
def test_echo_request_model_is_strict_and_bounded(client, observed, message):
    response = client.post("/gateway/echo", json={"message": message})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"
    assert observed == []
    assert_metadata(response)


def test_oversized_body_error_has_metadata_and_consumes_known_route_budget(
    client, observed
):
    response = client.post(
        "/gateway/echo",
        content=b"x" * (16 * 1024 + 1),
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 413
    assert response.headers["x-ratelimit-remaining"] == "4"
    assert_metadata(response)
    assert observed == []


def test_request_and_response_headers_and_cookie_state_never_cross_requests(
    clock, monkeypatch
):
    requests = []
    client_options = []
    original_client = service.httpx.AsyncClient

    def recording_client(*args, **kwargs):
        client_options.append(kwargs)
        return original_client(*args, **kwargs)

    monkeypatch.setattr(service.httpx, "AsyncClient", recording_client)

    def handle(request):
        requests.append(request)
        return httpx.Response(
            200,
            json={"items": []},
            headers={
                "set-cookie": "synthetic_session=do-not-retain; Path=/",
                "authorization": "synthetic-upstream-value",
                "connection": "x-private",
                "x-private": "synthetic-private-value",
                "x-forwarded-for": "192.0.2.20",
                "x-request-id": "untrusted-upstream-id",
            },
        )

    app = create_app(
        catalog_port=9101,
        echo_port=9102,
        monotonic_clock=clock,
        transport=httpx.MockTransport(handle),
    )
    inbound = {
        "authorization": "Bearer synthetic-not-a-secret",
        "cookie": "synthetic=inbound",
        "proxy-authorization": "synthetic-proxy",
        "connection": "x-hidden",
        "x-hidden": "synthetic-hidden",
        "keep-alive": "timeout=5",
        "te": "trailers",
        "upgrade": "synthetic",
        "forwarded": "for=192.0.2.20",
        "x-forwarded-for": "192.0.2.20",
        "x-forwarded-host": "outside.invalid",
        "x-forwarded-proto": "https",
        "x-real-ip": "192.0.2.20",
        "host": "outside.invalid",
        "x-request-id": "untrusted-inbound-id",
    }
    with TestClient(app) as client:
        responses = [
            client.get("/gateway/catalog", headers=inbound),
            client.get("/gateway/catalog"),
        ]
    assert [response.status_code for response in responses] == [200, 200]
    forbidden = set(inbound) - {"host", "x-request-id"}
    for request in requests:
        assert not forbidden.intersection(request.headers)
        assert request.headers["host"] == "127.0.0.1:9101"
        assert request.headers.get("accept-encoding") == "identity"
        assert request.headers.get("x-request-id") != "untrusted-inbound-id"
    for response in responses:
        assert not {
            "set-cookie",
            "authorization",
            "connection",
            "x-private",
            "x-forwarded-for",
        }.intersection(response.headers)
        assert_metadata(response)
    assert len(client_options) == 2
    assert all(
        options["trust_env"] is False and options["follow_redirects"] is False
        for options in client_options
    )


@pytest.mark.parametrize(
    "ports", [(True, 9102), ("9101", 9102), (1023, 9102), (65536, 9102), (9101, 9101)]
)
def test_configuration_only_accepts_distinct_bounded_integer_loopback_ports(ports):
    with pytest.raises(ValueError):
        create_app(catalog_port=ports[0], echo_port=ports[1])


def test_catalog_detail_missing_is_safe_404(client, observed):
    response = client.get("/gateway/catalog/99999")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
    assert "synthetic-private" not in response.text
    assert observed[-1].url.path == "/catalog/99999"
    assert_metadata(response)
