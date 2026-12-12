"""Command line entry point.

``python -m gatelen demo``      documented jitter scenario, both decisions
``python -m gatelen bench``     timing + order-invariance check
``python -m gatelen fuzz``      randomised robustness check
``python -m gatelen check``     invariant self-check
``python -m gatelen serve``     run the HTTP service
"""

import argparse
import json
import sys

from gatelen.diagnostics import bench, demo, fuzz, self_check


def _print(payload):
    json.dump(payload, sys.stdout, sort_keys=True, indent=1)
    sys.stdout.write("\n")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="gatelen", description=__doc__)
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("demo", help="run the documented jitter scenario")
    sub.add_parser("bench", help="run the benchmark")
    sub.add_parser("fuzz", help="run the fuzz harness")
    sub.add_parser("check", help="run invariant self-checks")
    serve = sub.add_parser("serve", help="run the HTTP service")
    serve.add_argument("--host", default="0.0.0.0")
    serve.add_argument("--port", type=int, default=8080)
    args = parser.parse_args(argv)

    if args.command in (None, "demo"):
        _print(demo())
    elif args.command == "bench":
        _print(bench())
    elif args.command == "fuzz":
        _print(fuzz())
    elif args.command == "check":
        result = self_check()
        _print(result)
        return 0 if result["ok"] else 1
    elif args.command == "serve":
        from gatelen.server import serve as run_server

        run_server(host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
