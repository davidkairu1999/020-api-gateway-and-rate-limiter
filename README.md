# Project 020 — API Gateway and Rate Limiter

A local FastAPI gateway routes a small, fixed API to two bundled synthetic
services. It demonstrates bounded upstream communication, request metadata and
a thread-safe fixed-window rate limiter. Quality and release evidence are
recorded in [verification](docs/verification.md) and the
[project report](docs/project-report.md). Personal learning remains pending.

## Install

Use Python 3.12 and run these commands from this repository:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pip install --no-build-isolation -e .
api-gateway --version
```

The runtime uses FastAPI, Pydantic, Uvicorn and HTTPX. Dependencies for the
reproducible development environment are pinned in `requirements-dev.txt`.

## Run three local processes

Open three terminals in this repository and activate `.venv` in each. Start the
bundled catalog in the first:

```bash
api-gateway upstream catalog --port 8021
```

Start the bundled echo service in the second:

```bash
api-gateway upstream echo --port 8022
```

Start the gateway in the third:

```bash
api-gateway serve --catalog-port 8021 --echo-port 8022 --port 8020
```

All three bind to `127.0.0.1`. Ports must be distinct integers from 1024 through
65535. Configure only the bundled services you started and own. Stop each with
Ctrl-C. There is no database initialization step or persistent application state.

The gateway's interactive documentation is at
<http://127.0.0.1:8020/docs>; its schema is at
<http://127.0.0.1:8020/openapi.json>.

```bash
curl -i http://127.0.0.1:8020/health
curl -i http://127.0.0.1:8020/gateway/catalog
curl -i http://127.0.0.1:8020/gateway/catalog/1
curl -i -X POST http://127.0.0.1:8020/gateway/echo \
  -H 'Content-Type: application/json' \
  -d '{"message":"Synthetic gateway request"}'
```

These examples use fictional data and consume the documented route budgets.
Actual captured output is in [the synthetic demonstration](docs/demo.txt).

## API contract

| Method and path | Successful result | Rate group |
| --- | --- | --- |
| `GET /health` | `200`, `{"status":"ok"}` | None |
| `GET /gateway/catalog` | `200`, catalog `items` | `catalog` |
| `GET /gateway/catalog/{id}` | `200`, one catalog item | `catalog` |
| `POST /gateway/echo` | `200`, `{"message":"..."}` | `echo` |

The fixed catalog contains `{"id":1,"name":"Demo notebook"}` and
`{"id":2,"name":"Demo pencil"}`. Echo accepts a JSON object with `message`,
a trimmed, printable string of 1–500 characters. Catalog IDs range from 1 to
1,000,000; the two bundled entries are the only existing items. Validated upstream
catalogs contain at most ten items with unique IDs and printable names of 1–100
characters. Extra body fields and query parameters are rejected. No request can
choose an upstream URL or route.

| Status | Meaning |
| --- | --- |
| `404` | Unknown public route or missing catalog item |
| `405` | Unsupported method |
| `413` | Request body exceeds 16 KiB |
| `422` | Invalid body, path parameter or query parameters |
| `429` | Route group's fixed-window budget exhausted |
| `502` | Connection failure or rejected upstream response |
| `504` | Upstream timeout |

Errors expose controlled messages rather than raw upstream bodies or exception
details. Redirects, compressed responses, oversized responses and invalid JSON
or response schemas are rejected rather than forwarded.

Every response carries a generated UUID hex `X-Request-ID`, `X-Elapsed-Ms` and
`X-Status-Code`. Incoming request IDs are not trusted. Elapsed time is measured
until response headers are emitted; it is not a full body-transfer measurement,
a benchmark or a guaranteed service latency.

## Rate-limit semantics

Each process has two independent budgets: five requests per 60 seconds for the
catalog group and five for echo. Catalog collection and detail share one budget.
A group's first request anchors its window; at elapsed time 60 seconds the next
request starts a new window. A lock protects the check-and-increment operation.

Requests to known gateway route templates consume budget even when the method,
input, body size or upstream result fails. Health, API documentation and unknown
routes do not consume it. Trailing slashes are not automatically redirected.
Once exhausted, a known-route request returns `429` before normal route handling.
Group responses report `X-RateLimit-Limit`, `X-RateLimit-Remaining` and
`X-RateLimit-Reset-After`. Reset-after and `Retry-After` are seconds to wait, not
timestamps; `Retry-After` accompanies a rate-limit rejection.

This is a shared process budget, not a per-user or per-IP quota. Restarting resets
it; multiple workers have separate budgets. Five requests immediately before a
window boundary and five after it can form a short burst of ten.

## Routing and data boundaries

Routing is a fixed mapping to literal `127.0.0.1` and the two configured ports.
Incoming authorization, cookies, forwarding and hop-by-hop headers are never
copied upstream. A fresh HTTPX client per request prevents retained upstream
cookies from reaching a later request. Redirects and ambient proxy configuration
are disabled. Responses are reconstructed from validated data rather than
copying upstream headers.

Incoming bodies are limited to 16 KiB. Upstream raw bodies are streamed with a
32 KiB cap and must use identity encoding and valid UTF-8 JSON. HTTPX has
two-second timeouts, with a separate two-second asynchronous total budget for
upstream work. The synthetic catalog is fixed; echo has no persistence. Only the
two in-memory rate windows change during operation.

## Verify and install a release wheel

```bash
mkdir -p .qa
python -m ruff check .
python -m ruff format --check .
python -m pytest --cov=api_gateway --cov-branch --cov-report=term-missing --cov-report=json --cov-report=xml
python -m pip check
python -m pip_audit --disable-pip --no-deps -r requirements-dev.txt
python -m build --no-isolation
python scripts/verify_wheel.py
# Optional: repeat the synthetic demonstration.
python scripts/demo.py --output .qa/demo.txt
```

Coverage output includes root `coverage.json` and `coverage.xml`. The wheel
verifier checks an isolated installation and real local HTTP behavior. See
[verification](docs/verification.md) for the actual checks and their limits.

To install the built wheel separately:

```bash
python3.12 -m venv .qa/wheel-venv
.qa/wheel-venv/bin/python -m pip install --constraint requirements-dev.txt dist/project100_api_gateway_and_rate_limiter-1.0.0-py3-none-any.whl
.qa/wheel-venv/bin/python -m api_gateway --version
```

## Scope and learning

This is a trusted local demonstration without authentication, public deployment,
distributed rate storage, per-client quotas, retries, caching or service discovery.
It does not verify the identity of another process that takes a configured local
port. Fresh clients deliberately give up cross-request connection pooling. Body
caps and rate windows do not provide a global concurrency or resource quota.

Read [architecture](docs/architecture.md), then work through the
[learning guide](docs/learning-guide.md). Documentation review, a personal code
walkthrough and independent implementation are all pending. The reserved exercise
is a token-bucket strategy with deterministic clock and concurrency tests; it is
not implemented.

MIT licensed; see [LICENSE](LICENSE).
