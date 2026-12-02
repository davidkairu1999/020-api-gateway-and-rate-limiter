"""Explicit loopback ports for the gateway and its bundled upstream services."""

import argparse

import uvicorn

from . import __version__
from .app import create_app
from .upstreams import create_upstream_app


class SafeParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "error: Invalid command arguments; use --help for usage.\n")


def port_number(value: str) -> int:
    if not value.isascii() or not value.isdigit() or len(value) > 5:
        raise argparse.ArgumentTypeError("Port must be an integer from 1024 to 65535.")
    port = int(value)
    if not 1024 <= port <= 65535:
        raise argparse.ArgumentTypeError("Port must be between 1024 and 65535.")
    return port


def main() -> int:
    parser = SafeParser(description="Local fixed-route gateway and synthetic upstreams")
    parser.add_argument(
        "--version", action="version", version=f"api-gateway {__version__}"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="Serve the gateway on 127.0.0.1")
    serve.add_argument("--catalog-port", type=port_number, required=True)
    serve.add_argument("--echo-port", type=port_number, required=True)
    serve.add_argument(
        "--port",
        type=port_number,
        default=8020,
        metavar="1024..65535",
    )
    upstream = commands.add_parser(
        "upstream", help="Serve a bundled synthetic upstream"
    )
    upstream.add_argument("kind", choices=("catalog", "echo"))
    upstream.add_argument("--port", type=port_number, required=True)
    args = parser.parse_args()
    try:
        if args.command == "serve":
            if len({args.port, args.catalog_port, args.echo_port}) != 3:
                raise ValueError("Gateway and upstream ports must be distinct.")
            app = create_app(catalog_port=args.catalog_port, echo_port=args.echo_port)
        else:
            app = create_upstream_app(args.kind)
        uvicorn.run(
            app, host="127.0.0.1", port=args.port, access_log=False, log_level="warning"
        )
    except (ValueError, OSError):
        parser.exit(
            2, "error: Local service configuration is invalid or unavailable.\n"
        )
    return 0
