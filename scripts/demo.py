"""Verify the installed gateway with two owned, bundled loopback upstreams."""

import argparse
import json
import math
import re
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path


class NoRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def demonstrate(python: Path, output: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    processes = []
    probes = [socket.socket() for _ in range(3)]
    try:
        for probe in probes:
            probe.bind(("127.0.0.1", 0))
        catalog_port, echo_port, gateway_port = [
            probe.getsockname()[1] for probe in probes
        ]
    finally:
        for probe in probes:
            probe.close()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirects())
    lines = [
        "PROJECT 020 — ACTUAL INSTALLED SYNTHETIC HTTP DEMONSTRATION",
        "Three owned loopback processes; fixed synthetic catalog and echo services.",
        "Request IDs and elapsed times are actual observations, not benchmarks.",
        "",
    ]
    seen_ids = set()

    def request(port, method, path, expected, payload=None, *, record=True):
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}{path}",
            data=data,
            method=method,
            headers={"Content-Type": "application/json"},
        )
        try:
            response = opener.open(req, timeout=4)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            status, body = response.status, response.read(65536)
            headers = response.headers
        assert status == expected, (method, path, status)
        result = json.loads(body) if body else None
        shown_headers = {}
        if port == gateway_port:
            request_id = headers.get("X-Request-ID", "")
            assert re.fullmatch(r"[0-9a-f]{32}", request_id)
            assert request_id not in seen_ids
            seen_ids.add(request_id)
            elapsed = float(headers["X-Elapsed-Ms"])
            assert math.isfinite(elapsed) and elapsed >= 0
            assert headers["X-Status-Code"] == str(status)
            for name in (
                "X-Request-ID",
                "X-Elapsed-Ms",
                "X-Status-Code",
                "X-RateLimit-Limit",
                "X-RateLimit-Remaining",
                "X-RateLimit-Reset-After",
                "Retry-After",
            ):
                if headers.get(name) is not None:
                    shown_headers[name] = headers[name]
            if status == 429:
                assert headers["X-RateLimit-Limit"] == "5"
                assert headers["X-RateLimit-Remaining"] == "0"
                assert 1 <= int(headers["Retry-After"]) <= 60
        if record:
            lines.extend(
                [
                    f"{method} {path}"
                    + (" " + json.dumps(payload) if payload is not None else ""),
                    f"HTTP {status}",
                    json.dumps(shown_headers, sort_keys=True),
                    json.dumps(result, ensure_ascii=False, sort_keys=True),
                    "",
                ]
            )
        return result

    def launch(arguments, port):
        process = subprocess.Popen(
            [str(python), "-I", "-m", "api_gateway", *arguments],
            cwd=root.parent,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        processes.append(process)
        deadline = time.monotonic() + 15
        while True:
            if process.poll() is not None:
                raise RuntimeError("Owned demonstration process exited at startup.")
            try:
                health = request(port, "GET", "/health", 200, record=False)
                assert health["status"] == "ok"
                return process
            except (urllib.error.URLError, TimeoutError):
                if time.monotonic() >= deadline:
                    raise RuntimeError("Owned process did not become ready.") from None
                time.sleep(0.03)

    def stop(process):
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
        if process.stderr:
            process.stderr.close()

    try:
        launch(["upstream", "catalog", "--port", str(catalog_port)], catalog_port)
        echo = launch(["upstream", "echo", "--port", str(echo_port)], echo_port)
        launch(
            [
                "serve",
                "--catalog-port",
                str(catalog_port),
                "--echo-port",
                str(echo_port),
                "--port",
                str(gateway_port),
            ],
            gateway_port,
        )
        assert request(gateway_port, "GET", "/health", 200) == {"status": "ok"}
        catalog = request(gateway_port, "GET", "/gateway/catalog", 200)
        assert [item["id"] for item in catalog["items"]] == [1, 2]
        assert request(gateway_port, "GET", "/gateway/catalog/1", 200)["id"] == 1
        request(gateway_port, "GET", "/gateway/catalog/999", 404)
        for _ in range(2):
            request(gateway_port, "GET", "/gateway/catalog", 200, record=False)
        request(gateway_port, "GET", "/gateway/catalog/2", 429)
        echoed = request(
            gateway_port,
            "POST",
            "/gateway/echo",
            200,
            {"message": "Synthetic gateway check"},
        )
        assert echoed == {"message": "Synthetic gateway check"}
        request(gateway_port, "GET", "/gateway/unknown", 404)
        request(gateway_port, "GET", "/gateway/echo", 405)
        stop(echo)
        request(
            gateway_port,
            "POST",
            "/gateway/echo",
            502,
            {"message": "Owned echo upstream has been stopped"},
        )
        request(gateway_port, "POST", "/gateway/echo", 422, {})
        request(gateway_port, "GET", "/health", 200, record=False)
        request(gateway_port, "GET", "/openapi.json", 200, record=False)
    finally:
        for process in reversed(processes):
            stop(process)
    output.parent.mkdir(exist_ok=True)
    output.write_text("\n".join(lines), encoding="utf-8")
    print(
        "PASS: clean installed three-process routing, rate limits, metadata, "
        "independent groups and actual upstream connection failure"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--python", type=Path, default=Path(sys.executable))
    parser.add_argument("--output", type=Path, default=Path(".qa/demo.txt"))
    args = parser.parse_args()
    demonstrate(args.python.absolute(), args.output.absolute())
