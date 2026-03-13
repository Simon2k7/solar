from __future__ import annotations

import json

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError
import homeassistant.helpers.config_validation as cv

from .const import (
    ATTR_CONFIG_ENTRY_ID,
    ATTR_CONFIG_JSON,
    COORDINATOR,
    DOMAIN,
    PLATFORMS,
    SERVICE_RUN_ESTIMATE,
)
from .coordinator import PVHACSCoordinator
from .model import run_plugin


SERVICE_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_CONFIG_JSON): cv.string,
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
    }
)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN].setdefault(COORDINATOR, {})

    async def _handle_run_estimate(call: ServiceCall) -> dict:
        try:
            raw_config = json.loads(call.data[ATTR_CONFIG_JSON])
        except json.JSONDecodeError as err:
            raise HomeAssistantError("Invalid JSON in config_json.") from err

        try:
            result = await hass.async_add_executor_job(run_plugin, raw_config)
        except Exception as err:
            raise HomeAssistantError(f"Solar Forecast Optimizer estimate failed: {err}") from err

        config_entry_id = call.data.get(ATTR_CONFIG_ENTRY_ID)
        if config_entry_id:
            coordinator: PVHACSCoordinator | None = hass.data[DOMAIN][COORDINATOR].get(config_entry_id)
            if coordinator is not None:
                coordinator.set_last_service_result(result)

        return result

    if not hass.services.has_service(DOMAIN, SERVICE_RUN_ESTIMATE):
        hass.services.async_register(
            DOMAIN,
            SERVICE_RUN_ESTIMATE,
            _handle_run_estimate,
            schema=SERVICE_SCHEMA,
            supports_response=SupportsResponse.ONLY,
        )

    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    coordinator = PVHACSCoordinator(hass, entry)
    hass.data[DOMAIN][COORDINATOR][entry.entry_id] = coordinator
    await coordinator.async_config_entry_first_refresh()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN][COORDINATOR].pop(entry.entry_id, None)
    return unload_ok
