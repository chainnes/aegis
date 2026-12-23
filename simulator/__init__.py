"""AEGIS edge simulator and telemetry engine.

All vehicle motion, GPS tracks, and sensor readings produced here are
synthetic sample data for local demonstration. No hardware is required.
"""

from simulator.engine import MissionEngine, run_scenario
from simulator.scenarios import SCENARIOS, get_scenario

__all__ = ["MissionEngine", "SCENARIOS", "get_scenario", "run_scenario"]
