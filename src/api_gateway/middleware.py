"""Server-generated metadata and rate reservations outside request validation."""

import math
import re
import time
import uuid
from collections.abc import Callable

from starlette.concurrency import run_in_threadpool
from starlette.types import ASGIApp, Receive, Scope, Send

from .http_support import error_response
from .limiter import FixedWindowLimiter, RateDecision


def route_group(path: str) -> str | None:
    if path == "/gateway/catalog" or re.fullmatch(r"/gateway/catalog/[^/]+", path):
        return "catalog"
    if path == "/gateway/echo":
        return "echo"
    return None


class GatewayMetadataMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        limiter: FixedWindowLimiter,
        monotonic_clock: Callable[[], float] = time.monotonic,
    ):
        self.app = app
        self.limiter = limiter
        self.clock = monotonic_clock

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request_id = uuid.uuid4().hex
        started = None
        sent_headers = False
        decision: RateDecision | None = None
        scope.setdefault("state", {})["request_id"] = request_id

        async def metadata_send(message):
            nonlocal sent_headers
            if message["type"] == "http.response.start":
                sent_headers = True
                elapsed = 0.0
                if started is not None:
                    try:
                        duration = (self.clock() - started) * 1000
                        if math.isfinite(duration):
                            elapsed = max(0.0, duration)
                    except Exception:
                        pass
                values = {
                    "X-Request-ID": request_id,
                    "X-Elapsed-Ms": f"{elapsed:.3f}",
                    "X-Status-Code": str(message["status"]),
                }
                if decision is not None:
                    values.update(decision.headers())
                reserved = {name.lower().encode("ascii") for name in values}
                headers = [
                    pair
                    for pair in message.get("headers", [])
                    if pair[0].lower() not in reserved
                ]
                headers.extend(
                    (name.lower().encode("ascii"), value.encode("ascii"))
                    for name, value in values.items()
                )
                message = {**message, "headers": headers}
            await send(message)

        try:
            started = self.clock()
            if (
                isinstance(started, bool)
                or not isinstance(started, (int, float))
                or not math.isfinite(started)
            ):
                raise ValueError("Clock must be finite.")
            group = route_group(scope["path"])
            if group is not None:
                # Offload the short lock operation so competing requests and
                # synchronized tests never block the ASGI event loop.
                decision = await run_in_threadpool(self.limiter.reserve, group)
                if not decision.allowed:
                    response = error_response(
                        429,
                        "rate_limited",
                        "Route group request limit exceeded.",
                        {"Retry-After": str(decision.reset_after)},
                    )
                    await response(scope, receive, metadata_send)
                    return
            await self.app(scope, receive, metadata_send)
        except Exception:
            if not sent_headers:
                response = error_response(
                    500, "internal_error", "Internal server error."
                )
                await response(scope, receive, metadata_send)
