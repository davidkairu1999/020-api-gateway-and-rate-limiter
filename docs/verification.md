# Verification — Project 020

Observed with Python 3.12 and the pinned project-local environment. Evidence recorded at 2026-12-02T07:48:19.400666+00:00.

| Check | Actual result |
|---|---|
| Ruff lint / formatting | Passed |
| Automated pytest tests | 54 passed |
| Statement coverage | 389/416 = 93.51% |
| Branch coverage | 85/104 = 81.73% |
| Combined coverage | 91.15% |
| Dependency consistency | No broken requirements |
| Vulnerability audit | Zero known findings across 53 pinned dependencies |
| Source distribution / wheel | Built successfully |
| Clean installed wheel | Passed outside the source checkout; isolated import and both entry points |
| Installed loopback HTTP smoke | Passed with actual local servers |

Tests verify fixed loopback configuration/routes, method and URL-control refusal, header/cookie isolation, disabled proxies/redirects, actual streamed response byte limits and closure, compressed-response rejection, strict response schemas, HTTPX and total asynchronous deadlines for both headers and body, exact fixed-window boundaries, independent route groups, restart behavior, and six synchronized requests yielding five successes and one 429. The installed smoke launches both bundled upstreams plus the gateway and checks a real 502 after stopping one owned upstream. No database or external service is used by this application.


Actual clean installed-wheel demo launched three owned loopback processes and verified fixed catalog/list-item routing, a missing item (404), the sixth catalog request being rate limited (429 with Retry-After), an independent echo success, rejected unknown route/method (404/405), and an actual connection failure (502) after stopping the owned echo upstream. Request ID, elapsed time, status and rate metadata were checked; malformed echo input returned 422.

The [actual installed HTTP transcript](demo.txt) and rendered image use synthetic data.
Tests and demonstrations use only in-process or owned loopback services. Dependency
installation and vulnerability auditing are separate network-enabled development steps.
The reproducible quality commands are in README and `.github/workflows/ci.yml`.

Coverage measures in-process execution. Installed subprocess paths are verified
separately and are not added to the percentages. Uncovered defensive/error paths
remain visible in the generated coverage report; no arbitrary target was imposed.
Starlette emits an observed deprecation warning for its HTTPX-based TestClient
compatibility; the pinned supported combination passes and the warning is not
suppressed. Dependency versions are pinned, not hash locked. Audit results describe
known advisories at execution time and do not guarantee future vulnerability absence.

Public release, matching CI and consolidated portfolio/index evidence are recorded
in [project-report.md](project-report.md). Personal documentation review, code
walkthrough and the reserved independent challenge remain pending.
