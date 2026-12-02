# Architecture

## Scope and flow

The gateway accepts only a catalog collection, a catalog item and an echo request.
Two separate bundled applications provide those synthetic responses. There is no
database, durable queue or configurable destination URL in the HTTP API.

```text
client request
  -> generated request metadata
  -> locked route-group window / bounded request handling
  -> FastAPI route and Pydantic input validation
  -> fixed local destination and fresh asynchronous HTTP client
  -> bounded, validated upstream JSON
  -> reconstructed response and safe metadata
```

The CLI configures three distinct ports and binds each application to
`127.0.0.1`. The gateway factory receives catalog and echo ports explicitly.
An injected monotonic clock and optional HTTPX transport make timing and network
outcomes controllable in tests without real remote dependencies.

## Contracts at both boundaries

Input validation rejects undocumented query parameters, body fields and invalid
path values. The echo message is trimmed, printable and 1–500 characters. The
request byte limit is separate from the string character limit: middleware counts
actual body bytes up to 16 KiB, including streamed bodies.

The outgoing URL is assembled from a fixed literal host, a validated port and a
known path template. No incoming URL, hostname, authorization header, cookie or
forwarding header becomes upstream configuration. Only validated application
values form an echo JSON body or catalog identifier.

Responses have their own contracts. A successful status alone is insufficient:
the gateway bounds raw response bytes at 32 KiB, requires identity encoding,
decodes UTF-8 JSON and validates the expected model. It returns selected data,
not an upstream response object. An upstream cookie, location or arbitrary header
therefore does not become a gateway response header.

## Async client lifecycle and failure mapping

Each request opens and closes its own `AsyncClient` and streamed response. This
makes cookie state local to one request and ensures connection cleanup on success,
failure and cancellation. It also gives up pooling across requests; the design is
intentionally small and makes no throughput claim. HTTPX describes async clients
and streaming context management in its
[async guide](https://www.python-httpx.org/async/).

`trust_env=False` disables ambient proxy configuration, following the documented
[HTTPX environment behavior](https://www.python-httpx.org/environment_variables/).
Redirect following is disabled. The gateway does not retry a rejected response
or expand its routing boundary based on a `Location` header.

HTTPX's connect, read, write and pool timeout controls concern individual network
operations; a read timeout alone is not a total download deadline. This service
uses two-second HTTPX timeouts and an additional two-second asynchronous budget
for upstream work. See the official
[timeout definitions](https://www.python-httpx.org/advanced/timeouts/).
Scheduling and response processing still mean this is not a guaranteed endpoint
latency or service-level objective.

An upstream `404` for a catalog detail request maps to a controlled `404` without
forwarding its body. Connection failures,
unexpected status codes, redirects, invalid models and oversized or compressed
upstream bodies map to `502`. Timeout exceptions map to `504`. Error bodies do
not expose raw upstream content or exception values.

## Fixed-window state and concurrency

The limiter stores only a window start and accepted count for each of two fixed
groups. A monotonic clock measures elapsed duration, avoiding wall-clock and time
zone changes. The first request starts a 60-second window. Before accepting a
request, the limiter resets an elapsed window, checks the five-request budget and
increments the count while holding one lock. Concurrent requests cannot all read
the same remaining slot and overspend it.

The lock covers only state transitions; it is not held during upstream I/O.
Catalog collection and detail share the catalog state. Echo has independent
state. Requests to known templates are charged before their method, validation or
upstream result is known. A failed upstream request still consumed gateway work.
Health and unknown paths are outside these groups.

Allowed and rejected group responses report the budget and remaining wait.
The limiter rounds wait durations up to whole seconds. `Retry-After` on `429`
helps a caller avoid retrying early. Request metadata is outermost so controlled
failures also receive a generated request ID, elapsed milliseconds and status.
Incoming metadata cannot overwrite those generated values. Elapsed milliseconds
measure the interval until response headers, not the subsequent body transfer.

This policy has deliberate limits: all callers share each group, process restart
forgets usage, multiple workers do not coordinate, and a boundary can permit five
requests just before reset and five immediately after. It is not per-user,
distributed, persistent or a token bucket.

## Verification and operational limits

Injected transports exercise outgoing destinations, stripped headers, response
validation, connection failures, timeouts and refused redirects. Injected clocks
exercise exact window boundaries without minute-long waits. Synchronized calls
exercise the remaining-slot race. Installed-wheel checks use owned loopback
upstreams so packaging and actual HTTP execution are checked separately from
in-process tests. Actual results belong in [verification](verification.md).

Only use ports occupied by the bundled services you started. Literal loopback
restricts network reach, but it does not authenticate the listening process.
There is no public TLS or identity layer, process-wide concurrency cap, distributed
state, circuit breaker, connection pool reuse or production deployment claim.
No secret or real customer fixture is needed for this project.
