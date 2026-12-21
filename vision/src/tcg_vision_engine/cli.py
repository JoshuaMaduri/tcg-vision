"""Command-line entry point. Phase 0: configuration and contract inspection only."""

import argparse
import json
import sys

from tcg_vision_engine import CONTRACT_VERSION, __version__
from tcg_vision_engine.config import VisionSettings
from tcg_vision_engine.contracts import FrameObservations


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tcg-vision-engine")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("info", help="Show version and effective configuration")
    sub.add_parser("schema", help="Print the JSON schema of the observation contract")
    args = parser.parse_args(argv)

    if args.command == "info":
        info = {
            "version": __version__,
            "contract_version": CONTRACT_VERSION,
            "settings": VisionSettings().model_dump(),
        }
        print(json.dumps(info, indent=2))
    elif args.command == "schema":
        print(json.dumps(FrameObservations.model_json_schema(), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
