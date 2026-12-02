# Learning guide

All exercises are pending. Generated implementation and automated checks do not
establish that you have reviewed the code or independently reproduced its design.
Keep documentation review, personal walkthrough and independent-change flags
false until you actually complete and verify those activities.

## Important new concepts

- **Gateway routing:** one public path selects one known service operation. It
  does not grant callers a general-purpose URL fetcher.
- **Boundary validation:** client input and upstream output are separate trust
  boundaries. A successful HTTP status does not prove a valid response shape.
- **Async I/O:** `await` lets other requests progress while network I/O waits.
  Context managers still need to close clients and streamed responses.
- **Fixed-window limiting:** a counter belongs to a time interval; admitting a
  request means checking and changing that counter as one operation.
- **Monotonic time:** elapsed durations use a clock that does not track calendar
  changes. Wall time and UTC are unnecessary for this temporary rate state.
- **Middleware:** shared request handling can add metadata or reject a request
  before endpoint logic. Ordering determines whether errors get those features.
- **Explicit failure mapping:** a timeout, bad upstream payload and missing
  catalog item communicate different outcomes without exposing raw failures.

## Source-reading order

1. Read `README.md` and `pyproject.toml`; identify the three processes and the
   package's console entry point.
2. Read `src/api_gateway/cli.py` and `__main__.py`; trace port validation and the
   choice between gateway and bundled upstream processes.
3. Read `models.py` and `upstreams.py` in `src/api_gateway/`; write down which
   response fields the gateway expects.
4. Read `limiter.py`. Identify every shared state value and the precise critical
   section protected by its lock.
5. Read `service.py`. Trace URL construction, client lifetime,
   timeout scope, raw byte counting and output validation.
6. Read `app.py`, `http_support.py` and `middleware.py`. Follow an allowed request,
   a known invalid request and a rate-limit rejection in order.
7. Read tests and `scripts/verify_wheel.py`; separate injected-transport checks
   from real installed-wheel loopback behavior.

During your walkthrough, draw the route from a catalog request through one
limiter group to its fixed destination. Name the exact point where a user-provided
header stops being relevant and the point where upstream bytes become validated
application data.

## Explain it simply

A gateway is a receptionist with a short directory. A request can ask for an
operation in that directory; it cannot give the receptionist a new address to
visit. The receptionist checks the answer before passing it back.

The fixed-window limiter is a shared five-ticket book lasting 60 seconds from
the first request. A lock makes taking the last ticket indivisible. A failed
request still spent its ticket. When the interval ends, the next request opens
a fresh book. Separate books serve catalog and echo, but every caller shares
those books inside this process.

An upstream read timeout is a limit on waiting for another piece of data. A
total deadline also limits a server that keeps sending small pieces just in time.
The byte cap separately limits how much data can be retained. These controls
answer different questions.

## Prediction exercises

Write your prediction before running or reading the corresponding test:

1. Four catalog collection calls and one detail call succeed. What happens to
   the next catalog call? Does the first echo call still have a budget?
2. A known catalog route receives an invalid method. Does it spend a ticket?
   How does an entirely unknown route differ?
3. Two requests race for the last ticket. How many may enter upstream work, and
   which lines prevent the other result?
4. Requests arrive just before and exactly at the 60-second boundary. Which
   window does each use, and why can fixed windows allow a short burst?
5. An upstream sends `302` with a remote `Location`, or a `Set-Cookie` header.
   Which values, if any, can reach a later outgoing request?
6. A response has status `200` but an extra field or a compressed body. Is it
   accepted? Which public status should a rejected response produce?
7. The process restarts or a second worker is added. What happens to the shared
   limit, and why does the behavior fail to represent a global quota?

## Debugging exercises

Use synthetic local fixtures and keep these changes in a disposable local branch.

- Stop the owned catalog upstream. Compare gateway health with a catalog request;
  explain why the gateway process can be healthy while its dependency fails.
- Use an injected transport to return malformed JSON, then valid JSON with the
  wrong model. Trace both failures without printing upstream secrets.
- Use a controlled clock to reproduce the exact reset boundary. Avoid fixing a
  failing timing test by adding arbitrary sleeps.
- Inspect outgoing headers in a test after sending authorization, cookies and
  forwarding headers to the gateway. Explain which headers HTTPX creates itself.
- In a local experiment, remove the limiter lock and design a synchronized race
  that demonstrates the lost check-and-increment guarantee; restore the code.
- Inspect metadata on `422`, `429`, `502` and `504`; locate the middleware order
  responsible for keeping request ID and status information present.

## Interview questions

1. Why are a fixed route map and disabled redirects both needed?
2. Why validate upstream JSON after validating the original client request?
3. What trade-off does a fresh HTTP client per request make for cookies and
   connection pooling?
4. How do an inactivity timeout, total deadline and byte cap differ?
5. What must be inside the limiter lock, and what should remain outside it?
6. Why use monotonic time, and why inject the clock into tests?
7. Why do five requests per window not guarantee a smooth rate?
8. What changes would be necessary for distributed or per-user quotas?

## Reserved independent challenge — not implemented

Implement a token-bucket rate-limiter strategy with deterministic clock and
concurrency tests. Decide on bucket capacity, refill rate, initial tokens and
precise retry-after semantics. Preserve the current fixed-window strategy for
comparison. Test fractional elapsed time, saturation, zero available tokens and
simultaneous attempts for the final token without sleeping in unit tests.

You must perform this change independently, explain the algorithm and verify its
tests before marking the challenge complete. Documentation review, walkthrough
and independent practice remain pending.
