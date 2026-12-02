"""Exact fixed-window timing, route groups and synchronized requests."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from fastapi.testclient import TestClient

from api_gateway.app import create_app


def test_five_requests_fixed_window_boundary_and_restart_reset(
    client, clock, transport
):
    for remaining in range(4, -1, -1):
        response = client.get("/gateway/catalog")
        assert response.status_code == 200
        assert response.headers["x-ratelimit-limit"] == "5"
        assert response.headers["x-ratelimit-remaining"] == str(remaining)
        assert response.headers["x-ratelimit-reset-after"] == "60"
    response = client.get("/gateway/catalog")
    assert response.status_code == 429 and response.headers["retry-after"] == "60"
    assert response.headers["x-ratelimit-remaining"] == "0"
    clock.value = 159.999
    response = client.get("/gateway/catalog")
    assert response.status_code == 429 and response.headers["retry-after"] == "1"
    clock.value = 160.0
    response = client.get("/gateway/catalog")
    assert (
        response.status_code == 200 and response.headers["x-ratelimit-remaining"] == "4"
    )
    with TestClient(
        create_app(
            catalog_port=9101,
            echo_port=9102,
            monotonic_clock=clock,
            transport=transport,
        )
    ) as restarted:
        response = restarted.get("/gateway/catalog")
        assert (
            response.status_code == 200
            and response.headers["x-ratelimit-remaining"] == "4"
        )


def test_catalog_paths_share_budget_echo_independent_health_and_unknown_excluded(
    client,
):
    for _ in range(6):
        assert client.get("/health").status_code == 200
        assert client.get("/unknown").status_code == 404
    for path in (
        "/gateway/catalog",
        "/gateway/catalog/1",
        "/gateway/catalog/2",
        "/gateway/catalog",
        "/gateway/catalog/1",
    ):
        assert client.get(path).status_code == 200
    assert client.get("/gateway/catalog/2").status_code == 429
    echo = client.post("/gateway/echo", json={"message": "Synthetic"})
    assert echo.status_code == 200 and echo.headers["x-ratelimit-remaining"] == "4"
    assert "x-ratelimit-limit" not in client.get("/health").headers


def test_method_validation_and_upstream_failures_consume_known_route_budget(client):
    responses = [
        client.post("/gateway/catalog"),
        client.get("/gateway/catalog/0"),
        client.get("/gateway/catalog", params={"url": "outside"}),
        client.get("/gateway/catalog/99999"),
        client.get("/gateway/catalog"),
    ]
    assert [response.status_code for response in responses] == [405, 422, 422, 404, 200]
    assert [response.headers["x-ratelimit-remaining"] for response in responses] == [
        "4",
        "3",
        "2",
        "1",
        "0",
    ]
    assert client.get("/gateway/catalog").status_code == 429


def test_six_synchronized_requests_reserve_only_five_slots(
    client, app, monkeypatch, observed
):
    ready = Barrier(6)
    original = app.state.limiter.reserve

    def synchronized(group):
        ready.wait(timeout=10)
        return original(group)

    monkeypatch.setattr(app.state.limiter, "reserve", synchronized)
    with ThreadPoolExecutor(max_workers=6) as pool:
        responses = list(pool.map(lambda _: client.get("/gateway/catalog"), range(6)))
    assert sorted(response.status_code for response in responses) == [200] * 5 + [429]
    assert len(observed) == 5
    assert sorted(
        int(response.headers["x-ratelimit-remaining"]) for response in responses
    ) == [0, 0, 1, 2, 3, 4]
