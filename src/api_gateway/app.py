"""Application factory for the fixed-route local API gateway."""

import time
from collections.abc import Callable
from typing import Annotated

import httpx
from fastapi import Depends, FastAPI, Path, Query

from .http_support import error_response, install_handlers
from .limiter import FixedWindowLimiter
from .middleware import GatewayMetadataMiddleware
from .models import (
    MAX_ITEM_ID,
    Catalog,
    CatalogItem,
    EchoRequest,
    EchoResponse,
    ErrorResponse,
    Health,
    NoQuery,
)
from .service import GatewayError, GatewayService

ItemId = Annotated[int, Path(ge=1, le=MAX_ITEM_ID)]


def no_query_parameters(query: Annotated[NoQuery, Query()]) -> None:
    """All routes use fixed paths and accept no query parameters."""


def create_app(
    *,
    catalog_port: int,
    echo_port: int,
    monotonic_clock: Callable[[], float] = time.monotonic,
    transport: httpx.AsyncBaseTransport | None = None,
) -> FastAPI:
    service = GatewayService(
        catalog_port=catalog_port, echo_port=echo_port, transport=transport
    )
    limiter = FixedWindowLimiter(monotonic_clock)
    app = FastAPI(
        title="Project 020 — API Gateway and Rate Limiter",
        version="1.0.0",
        description="Fixed routing to two configured loopback demonstration services.",
        redirect_slashes=False,
        dependencies=[Depends(no_query_parameters)],
        responses={
            status: {"model": ErrorResponse}
            for status in (404, 405, 413, 422, 429, 500, 502, 504)
        },
    )
    app.state.service = service
    app.state.limiter = limiter
    install_handlers(app)
    # Last added is outermost: validation, size-limit and routing failures all
    # receive server-generated metadata and consume known-route budgets.
    app.add_middleware(
        GatewayMetadataMiddleware, limiter=limiter, monotonic_clock=monotonic_clock
    )

    @app.exception_handler(GatewayError)
    async def gateway_error(request, error):
        return error_response(
            error.status_code,
            {404: "not_found", 502: "bad_gateway", 504: "gateway_timeout"}[
                error.status_code
            ],
            error.message,
        )

    @app.get("/health", response_model=Health)
    def health():
        return {"status": "ok"}

    @app.get("/gateway/catalog", response_model=Catalog)
    async def catalog():
        return await service.catalog()

    @app.get("/gateway/catalog/{item_id}", response_model=CatalogItem)
    async def catalog_item(item_id: ItemId):
        return await service.catalog_item(item_id)

    @app.post("/gateway/echo", response_model=EchoResponse)
    async def echo(data: EchoRequest):
        return await service.echo(data)

    return app
