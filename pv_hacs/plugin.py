from __future__ import annotations

import json

from .model import run_plugin


def main(argv: list[str] | None = None) -> int:
    import argparse
    import sys

    parser = argparse.ArgumentParser(description="HACS-ready photovoltaic forecasting and yield estimation plugin")
    parser.add_argument("config", nargs="?", help="Path to a JSON config file. Reads stdin when omitted.")
    args = parser.parse_args(argv)

    if args.config:
        with open(args.config, "r", encoding="utf-8") as handle:
            raw = json.load(handle)
    else:
        raw = json.load(sys.stdin)

    result = run_plugin(raw)
    json.dump(result, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0
