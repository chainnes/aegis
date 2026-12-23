"""CLI for the AEGIS synthetic patrol simulator."""

from __future__ import annotations

import argparse
import json
import sys

from simulator.engine import MissionEngine
from simulator.scenarios import get_scenario, list_scenarios
from simulator.telemetry import MqttPublisher, stream_frames


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "AEGIS synthetic patrol simulator. "
            "All output is labeled sample telemetry; no hardware is used."
        )
    )
    parser.add_argument("--scenario", default="canopy-patrol", help="Scenario identifier")
    parser.add_argument("--ticks", type=int, default=0, help="Max ticks (0 = until landed)")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--list", action="store_true", help="List synthetic scenarios")
    parser.add_argument(
        "--http",
        default="",
        help="Optional backend URL, e.g. http://127.0.0.1:8000/api/telemetry",
    )
    parser.add_argument("--mqtt", action="store_true", help="Publish to AEGIS_MQTT_BROKER")
    parser.add_argument("--quiet", action="store_true", help="Do not print frames")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.list:
        print(json.dumps(list_scenarios(), indent=2))
        return 0

    scenario = get_scenario(args.scenario)
    engine = MissionEngine(scenario=scenario, seed=args.seed)
    max_ticks = args.ticks if args.ticks > 0 else 500
    mqtt = MqttPublisher() if args.mqtt else MqttPublisher(host="")
    frames = engine.iter_frames(max_ticks=max_ticks)
    count = stream_frames(
        frames,
        http_url=args.http or None,
        mqtt=mqtt,
        stdout=not args.quiet,
    )
    if not args.quiet:
        print(
            json.dumps(
                {
                    "status": "complete" if engine.complete else "tick_limit",
                    "frames": count,
                    "scenario_id": args.scenario,
                    "synthetic": True,
                }
            ),
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
