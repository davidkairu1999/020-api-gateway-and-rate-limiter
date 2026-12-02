"""Fixed loopback routing with bounded, validated, credential-free HTTPX calls."""

import asyncio
import json

import httpx
from pydantic import BaseModel

from .models import Catalog, CatalogItem, EchoRequest, EchoResponse

UPSTREAM_TIMEOUT_SECONDS = 2.0
MAX_RESPONSE_BYTES = 32 * 1024


class GatewayError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def validate_port(value: int) -> int:
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or not 1024 <= value <= 65535
    ):
        raise ValueError("Upstream ports must be integers from 1024 to 65535.")
    return value


def _invalid_response() -> GatewayError:
    return GatewayError(502, "Upstream response is invalid or exceeds its limit.")


def _json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON keys are invalid.")
        result[key] = value
    return result


def _nonfinite_json(value):
    raise ValueError("Non-finite JSON numbers are invalid.")


def _check_headers(response: httpx.Response) -> None:
    encodings = response.headers.get_list("content-encoding")
    if encodings and (
        len(encodings) != 1 or encodings[0].strip().lower() != "identity"
    ):
        raise _invalid_response()
    types = response.headers.get_list("content-type")
    if (
        len(types) != 1
        or types[0].split(";", 1)[0].strip().lower() != "application/json"
    ):
        raise _invalid_response()
    lengths = response.headers.get_list("content-length")
    if lengths and (
        len(lengths) != 1
        or not lengths[0].isascii()
        or not lengths[0].isdigit()
        or len(lengths[0]) > 10
        or int(lengths[0]) > MAX_RESPONSE_BYTES
    ):
        raise _invalid_response()


async def _bounded_body(response: httpx.Response) -> bytes:
    if response.is_stream_consumed:
        # MockTransport may supply already-buffered synthetic responses.
        body = response.content
        if len(body) > MAX_RESPONSE_BYTES:
            raise _invalid_response()
        return body
    body = bytearray()
    async for chunk in response.aiter_raw():
        if len(body) + len(chunk) > MAX_RESPONSE_BYTES:
            raise _invalid_response()
        body.extend(chunk)
    return bytes(body)


class GatewayService:
    def __init__(
        self,
        *,
        catalog_port: int,
        echo_port: int,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.catalog_port = validate_port(catalog_port)
        self.echo_port = validate_port(echo_port)
        if self.catalog_port == self.echo_port:
            raise ValueError("The two upstream services require distinct ports.")
        self.transport = transport

    async def _fetch(
        self,
        method: str,
        port: int,
        path: str,
        model: type[BaseModel],
        *,
        payload: dict | None = None,
        allow_missing: bool = False,
    ) -> BaseModel:
        url = f"http://127.0.0.1:{port}{path}"
        try:
            async with asyncio.timeout(UPSTREAM_TIMEOUT_SECONDS):
                # Exactly one request per client: upstream Set-Cookie values can
                # never survive into another call. No input headers are copied.
                async with httpx.AsyncClient(
                    transport=self.transport,
                    timeout=httpx.Timeout(UPSTREAM_TIMEOUT_SECONDS),
                    trust_env=False,
                    follow_redirects=False,
                ) as client:
                    client.headers.clear()
                    headers = {
                        "Accept": "application/json",
                        "Accept-Encoding": "identity",
                        "User-Agent": "Project100-Gateway/1.0",
                    }
                    async with client.stream(
                        method, url, headers=headers, json=payload
                    ) as response:
                        if allow_missing and response.status_code == 404:
                            raise GatewayError(404, "Catalog item not found.")
                        if response.status_code != 200:
                            raise GatewayError(
                                502, "Upstream returned an unsupported status."
                            )
                        _check_headers(response)
                        raw = await _bounded_body(response)
                        try:
                            data = json.loads(
                                raw.decode("utf-8"),
                                object_pairs_hook=_json_object,
                                parse_constant=_nonfinite_json,
                            )
                            return model.model_validate(data, strict=True)
                        except (ValueError, RecursionError):
                            raise _invalid_response() from None
        except (TimeoutError, httpx.TimeoutException):
            raise GatewayError(504, "Upstream request timed out.") from None
        except (httpx.HTTPError, httpx.StreamError):
            raise GatewayError(502, "Upstream connection failed.") from None

    async def catalog(self) -> Catalog:
        return await self._fetch("GET", self.catalog_port, "/catalog", Catalog)

    async def catalog_item(self, item_id: int) -> CatalogItem:
        return await self._fetch(
            "GET",
            self.catalog_port,
            f"/catalog/{item_id}",
            CatalogItem,
            allow_missing=True,
        )

    async def echo(self, data: EchoRequest) -> EchoResponse:
        return await self._fetch(
            "POST", self.echo_port, "/echo", EchoResponse, payload=data.model_dump()
        )
