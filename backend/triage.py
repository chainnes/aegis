"""Mission triage assistant with an optional LLM and a deterministic offline fallback."""

from __future__ import annotations

import json
import os
from typing import Any
from urllib import error, request


OFFLINE_SOURCE = "offline-fallback"
LLM_SOURCE = "llm"


def _severity_rank(severity: str) -> int:
    return {"critical": 3, "warning": 2, "info": 1}.get(severity, 0)


def offline_triage(
    *,
    mission: dict[str, Any] | None,
    alerts: list[dict[str, Any]],
    latest_frame: dict[str, Any] | None,
    prompt: str | None = None,
) -> dict[str, Any]:
    """Rule-based triage used when no LLM key is configured or the API call fails."""
    vehicle = (latest_frame or {}).get("vehicle") or {}
    failsafe = (latest_frame or {}).get("failsafe") or {}
    battery = vehicle.get("battery_pct")
    mode = vehicle.get("mode") or (mission or {}).get("status")
    open_alerts = [a for a in alerts if not a.get("acknowledged")]
    open_alerts.sort(key=lambda a: _severity_rank(str(a.get("severity"))), reverse=True)
    kinds = {a.get("kind") for a in open_alerts}
    top = open_alerts[0] if open_alerts else None

    recommendation = "continue_patrol"
    rationale = "No open critical alerts and the synthetic craft is within nominal limits."
    actions = ["Keep monitoring the live telemetry feed."]

    if failsafe.get("active") or mode in {"rth", "failsafe"}:
        recommendation = "hold_and_monitor_rth"
        rationale = (
            f"Return-to-home is active"
            f"{' (' + str(failsafe.get('reason')) + ')' if failsafe.get('reason') else ''}."
        )
        actions = [
            "Confirm the craft is tracking home.",
            "Keep the landing zone clear.",
            "Do not resume patrol until the failsafe is cleared.",
        ]
    elif battery is not None and battery <= 25:
        recommendation = "return_to_home"
        rationale = f"Battery is {battery:.1f}%, at or below the return-to-home threshold."
        actions = ["Command return-to-home.", "Prepare recovery at the home pad."]
    elif top and top.get("severity") == "critical" and "thermal" in kinds:
        recommendation = "dispatch_ground_team"
        rationale = "A critical synthetic thermal alert is open. Treat it as a possible canopy heat event."
        actions = [
            "Hold the craft on a safe orbit if battery allows.",
            "Dispatch a ground team to the alert coordinates.",
            "Capture additional thermal frames before leaving the site.",
        ]
    elif top and top.get("severity") == "critical" and "air" in kinds:
        recommendation = "expand_air_survey"
        rationale = "A critical synthetic air-quality alert is open."
        actions = [
            "Extend the waypoint loop downwind of the plume.",
            "Log PM2.5, CO2, and VOC peaks.",
            "Notify the environmental desk.",
        ]
    elif top and top.get("severity") == "critical" and "canopy" in kinds:
        recommendation = "map_canopy_stress"
        rationale = "A critical synthetic canopy-stress alert is open."
        actions = [
            "Refly the NDVI gap at a lower cruise speed.",
            "Mark the polygon for a field botanist.",
        ]
    elif top and top.get("severity") == "warning":
        recommendation = "investigate_alert"
        rationale = f"Open warning: {top.get('label')}."
        actions = [
            "Steer the next waypoint toward the alert.",
            "Watch whether severity rises on the next passes.",
        ]

    summary_bits = [
        f"Recommendation: {recommendation.replace('_', ' ')}.",
        rationale,
    ]
    if mission:
        summary_bits.append(
            f"Mission {mission.get('name')} is {mission.get('status')} "
            f"on a synthetic {mission.get('vehicle_kind')}."
        )
    if prompt:
        summary_bits.append(f"Operator note: {prompt}")

    return {
        "source": OFFLINE_SOURCE,
        "recommendation": recommendation,
        "summary": " ".join(summary_bits),
        "rationale": rationale,
        "actions": actions,
        "open_alert_count": len(open_alerts),
        "top_alert": top,
        "battery_pct": battery,
        "mode": mode,
        "synthetic": True,
        "notice": (
            "Deterministic offline triage. Sample alerts are synthetic. "
            "This is decision support, not a flight authorization."
        ),
        "mission_id": (mission or {}).get("mission_id"),
    }


def _llm_configured() -> bool:
    return bool(os.environ.get("AEGIS_LLM_API_KEY", "").strip())


def _call_llm(messages: list[dict[str, str]]) -> str:
    api_key = os.environ["AEGIS_LLM_API_KEY"].strip()
    base = os.environ.get("AEGIS_LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    model = os.environ.get("AEGIS_LLM_MODEL", "gpt-4o-mini")
    payload = json.dumps(
        {
            "model": model,
            "temperature": 0.2,
            "messages": messages,
        }
    ).encode("utf-8")
    req = request.Request(
        f"{base}/chat/completions",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    with request.urlopen(req, timeout=20) as response:
        body = json.loads(response.read().decode("utf-8"))
    return body["choices"][0]["message"]["content"]


def triage_mission(
    *,
    mission: dict[str, Any] | None,
    alerts: list[dict[str, Any]],
    latest_frame: dict[str, Any] | None,
    prompt: str | None = None,
) -> dict[str, Any]:
    fallback = offline_triage(
        mission=mission, alerts=alerts, latest_frame=latest_frame, prompt=prompt
    )
    if not _llm_configured():
        return fallback

    context = {
        "mission": mission,
        "open_alerts": [a for a in alerts if not a.get("acknowledged")][:12],
        "latest_frame": latest_frame,
        "offline_recommendation": fallback["recommendation"],
        "notice": "Telemetry and alerts in this MVP are synthetic sample data.",
    }
    messages = [
        {
            "role": "system",
            "content": (
                "You are the AEGIS mission-triage assistant for an environmental "
                "monitoring drone/rover. Reply in English JSON with keys "
                "recommendation, summary, rationale, actions (array of strings). "
                "Use conservative field guidance. Do not invent sensor values."
            ),
        },
        {
            "role": "user",
            "content": json.dumps({"operator_prompt": prompt, "context": context}),
        },
    ]
    try:
        raw = _call_llm(messages)
        parsed = json.loads(raw)
        return {
            "source": LLM_SOURCE,
            "recommendation": parsed.get("recommendation") or fallback["recommendation"],
            "summary": parsed.get("summary") or fallback["summary"],
            "rationale": parsed.get("rationale") or fallback["rationale"],
            "actions": parsed.get("actions") or fallback["actions"],
            "open_alert_count": fallback["open_alert_count"],
            "top_alert": fallback["top_alert"],
            "battery_pct": fallback["battery_pct"],
            "mode": fallback["mode"],
            "synthetic": True,
            "notice": "LLM triage over synthetic sample telemetry.",
            "mission_id": fallback["mission_id"],
        }
    except (error.URLError, error.HTTPError, TimeoutError, KeyError, json.JSONDecodeError, OSError):
        fallback["llm_error"] = "LLM unavailable; used deterministic offline fallback."
        return fallback
