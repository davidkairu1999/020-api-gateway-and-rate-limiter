"""Bounded raw upstream responses, strict schemas and deterministic timeouts."""

import asyncio
import gzip
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from api_gateway import service
from api_gateway.app import create_app


def test_client(clock, handler):
    return TestClient(
        create_app(
            catalog_port=9101,
            echo_port=9102,
            monotonic_clock=clock,
            transport=httpx.MockTransport(handler),
        ),
        raise_server_exceptions=False,
    )


test_client.__test__ = False


@pytest.mark.parametrize(
    "case",
    [
        "redirect",
        "failure",
        "list-not-found",
        "content-type",
        "missing-content-type",
        "compressed",
        "json",
        "utf8",
        "shape",
        "strict-id",
        "extra",
    ],
)
def test_untrusted_upstream_response_is_generic_502_without_forwarding(clock, case):
    calls = []

    def handle(request):
        calls.append(request)
        responses = {
            "redirect": lambda: httpx.Response(
                302, headers={"location": "http://outside.invalid/"}
            ),
            "failure": lambda: httpx.Response(
                500, text="synthetic-private-upstream-error"
            ),
            "list-not-found": lambda: httpx.Response(
                404, json={"synthetic-private": True}
            ),
            "content-type": lambda: httpx.Response(200, text='{"items":[]}'),
            "missing-content-type": lambda: httpx.Response(
                200, content=b'{"items":[]}'
            ),
            "compressed": lambda: httpx.Response(
                200,
                content=gzip.compress(b'{"items":[]}'),
                headers={
                    "content-encoding": "gzip",
                    "content-type": "application/json",
                },
            ),
            "json": lambda: httpx.Response(
                200, content=b"not-json", headers={"content-type": "application/json"}
            ),
            "utf8": lambda: httpx.Response(
                200, content=b"\xff", headers={"content-type": "application/json"}
            ),
            "shape": lambda: httpx.Response(200, json=[]),
            "strict-id": lambda: httpx.Response(
                200, json={"items": [{"id": "1", "name": "Synthetic"}]}
            ),
            "extra": lambda: httpx.Response(
                200, json={"items": [], "unexpected": True}
            ),
        }
        return responses[case]()

    with test_client(clock, handle) as client:
        response = client.get("/gateway/catalog")
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "bad_gateway"
    assert (
        "synthetic-private" not in response.text and "location" not in response.headers
    )
    assert response.headers["x-status-code"] == "502"
    assert response.headers["x-ratelimit-remaining"] == "4"
    assert len(calls) == 1


@pytest.mark.parametrize(
    "error,status",
    [
        (httpx.ConnectError, 502),
        (httpx.ReadError, 502),
        (httpx.ReadTimeout, 504),
        (httpx.ConnectTimeout, 504),
    ],
)
def test_connection_and_timeout_errors_map_to_safe_status(clock, error, status):
    def handle(request):
        raise error("synthetic-private-upstream-detail", request=request)

    with test_client(clock, handle) as client:
        response = client.get("/gateway/catalog")
    assert response.status_code == status
    assert response.json()["error"]["code"] == (
        "gateway_timeout" if status == 504 else "bad_gateway"
    )
    assert "synthetic-private" not in response.text
    assert response.headers["x-status-code"] == str(status)


class ChunkStream(httpx.AsyncByteStream):
    def __init__(self, chunks):
        self.chunks = chunks
        self.read_count = 0
        self.closed = False

    async def __aiter__(self):
        for chunk in self.chunks:
            self.read_count += 1
            yield chunk

    async def aclose(self):
        self.closed = True


def test_raw_response_exact_limit_is_accepted_and_one_extra_byte_refused(clock):
    content = json.dumps({"items": []}).encode()
    for size, expected in ((32 * 1024, 200), (32 * 1024 + 1, 502)):
        stream = ChunkStream([content, b" " * (size - len(content))])
        with test_client(
            clock,
            lambda _, stream=stream: httpx.Response(
                200,
                stream=stream,
                headers={"content-type": "application/json", "content-length": "1"},
            ),
        ) as client:
            response = client.get("/gateway/catalog")
        assert response.status_code == expected
        assert stream.closed


def test_oversized_response_stops_stream_and_closes_it(clock):
    stream = ChunkStream([b"x" * 16384] * 20)
    with test_client(
        clock,
        lambda _: httpx.Response(
            200, stream=stream, headers={"content-type": "application/json"}
        ),
    ) as client:
        response = client.get("/gateway/catalog")
    assert response.status_code == 502
    assert stream.read_count <= 3
    assert stream.closed


@pytest.mark.parametrize("phase", ["headers", "body"])
def test_total_async_timeout_cancels_stalled_transport(clock, monkeypatch, phase):
    cancelled = []
    monkeypatch.setattr(service, "UPSTREAM_TIMEOUT_SECONDS", 0.01)

    async def wait_forever():
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.append(True)

    class StalledStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b"{"
            await wait_forever()

    async def stalled(request):
        if phase == "headers":
            await wait_forever()
        return httpx.Response(
            200,
            stream=StalledStream(),
            headers={"content-type": "application/json"},
        )

    with test_client(clock, stalled) as client:
        response = client.get("/gateway/catalog")
    assert response.status_code == 504
    assert response.json()["error"]["code"] == "gateway_timeout"
    assert cancelled == [True]
