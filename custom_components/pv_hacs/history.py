from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from functools import partial
from typing import Any

from homeassistant.components.recorder import get_instance
from homeassistant.core import HomeAssistant, State


def _as_kw(value: float, unit: str | None) -> float:
    normalized = (unit or "").strip().lower()
    if normalized == "w":
        return value / 1000.0
    return value


def _extract_state_rows(states: Iterable[State]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for state in states:
        if state.state in {"unknown", "unavailable", "none"}:
            continue
        try:
            power_value = float(state.state)
        except (TypeError, ValueError):
            continue
        rows.append(
            {
                "timestamp": state.last_updated.isoformat(),
                "measured_power_kw": round(_as_kw(power_value, state.attributes.get("unit_of_measurement")), 6),
            }
        )
    return rows


async def async_load_historical_production(
    hass: HomeAssistant,
    entity_id: str,
    start_time: datetime,
    end_time: datetime,
) -> list[dict[str, Any]]:
    from homeassistant.components.recorder.history import get_significant_states

    recorder = get_instance(hass)
    history_fetch = partial(
        get_significant_states,
        hass,
        start_time,
        end_time=end_time,
        entity_ids=[entity_id],
        include_start_time_state=False,
        significant_changes_only=False,
        minimal_response=False,
        no_attributes=False,
    )
    history_by_entity = await recorder.async_add_executor_job(history_fetch)
    entity_history = history_by_entity.get(entity_id, [])
    return _extract_state_rows(entity_history)
