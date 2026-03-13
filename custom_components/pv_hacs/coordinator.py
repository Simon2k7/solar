from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any
from zoneinfo import ZoneInfo

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    CONF_AC_KW,
    CONF_ALBEDO,
    CONF_ALTITUDE,
    CONF_AZIMUTH,
    CONF_DC_KWP,
    CONF_DEGRADATION,
    CONF_FORECAST_HOURS,
    CONF_FORECAST_INTERVAL,
    CONF_GEOMETRY_MODE,
    CONF_LATITUDE,
    CONF_LEARNING_DAYS,
    CONF_LEARNING_ENABLED,
    CONF_LONGITUDE,
    CONF_LOSSES,
    CONF_PERFORMANCE_RATIO,
    CONF_PRODUCTION_SENSOR_ENTITY_ID,
    CONF_SCAN_INTERVAL,
    CONF_TASK,
    CONF_TEMPERATURE_COEFFICIENT,
    CONF_TILT,
    CONF_TIMEZONE,
    CONF_USE_HOMEASSISTANT_LOCATION,
    CONF_WEATHER_PROVIDER,
    DEFAULT_ALBEDO,
    DEFAULT_FORECAST_HOURS,
    DEFAULT_FORECAST_INTERVAL,
    DEFAULT_GEOMETRY_MODE,
    DEFAULT_LEARNING_DAYS,
    DEFAULT_LEARNING_ENABLED,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_TASK,
    DEFAULT_TEMPERATURE_COEFFICIENT,
    DEFAULT_WEATHER_PROVIDER,
    DOMAIN,
)
from .history import async_load_historical_production
from .model import run_plugin
from .providers import get_weather_provider


_LOGGER = logging.getLogger(__name__)


class PVHACSCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.entry = entry
        self.last_service_result: dict[str, Any] | None = None
        scan_interval = int(self._value(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))
        super().__init__(
            hass,
            logger=_LOGGER,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=timedelta(minutes=scan_interval),
        )

    def _value(self, key: str, default: Any = None) -> Any:
        if key in self.entry.options:
            return self.entry.options[key]
        return self.entry.data.get(key, default)

    def _build_runtime_config(self) -> dict[str, Any]:
        if self._value(CONF_USE_HOMEASSISTANT_LOCATION, True):
            latitude = self.hass.config.latitude
            longitude = self.hass.config.longitude
            timezone_name = self.hass.config.time_zone
            altitude = self.hass.config.elevation
        else:
            latitude = float(self._value(CONF_LATITUDE))
            longitude = float(self._value(CONF_LONGITUDE))
            timezone_name = str(self._value(CONF_TIMEZONE))
            altitude = float(self._value(CONF_ALTITUDE, 0.0))

        local_tz = ZoneInfo(timezone_name)
        start = dt_util.now().astimezone(local_tz).replace(minute=0, second=0, microsecond=0)
        end = start + timedelta(hours=int(self._value(CONF_FORECAST_HOURS, DEFAULT_FORECAST_HOURS)))

        geometry_mode = self._value(CONF_GEOMETRY_MODE, DEFAULT_GEOMETRY_MODE)
        geometry: dict[str, Any] = {"mode": geometry_mode}
        azimuth = self._value(CONF_AZIMUTH)
        tilt = self._value(CONF_TILT)
        if azimuth not in ("", None):
            geometry["azimuth"] = float(azimuth)
        if tilt not in ("", None):
            geometry["tilt"] = float(tilt)

        system: dict[str, Any] = {
            "dc_kwp": float(self._value(CONF_DC_KWP)),
            "degradation": float(self._value(CONF_DEGRADATION, 0.0)),
            "temperature_coefficient_pct_per_c": float(
                self._value(CONF_TEMPERATURE_COEFFICIENT, DEFAULT_TEMPERATURE_COEFFICIENT)
            ),
        }
        for key in (CONF_AC_KW, CONF_PERFORMANCE_RATIO, CONF_LOSSES):
            value = self._value(key)
            if value not in ("", None):
                system[key] = float(value)

        runtime_config = {
            "site": {
                "latitude": latitude,
                "longitude": longitude,
                "timezone": timezone_name,
                "altitude": altitude,
            },
            "system": system,
            "geometry": geometry,
            "forecast": {
                "task": self._value(CONF_TASK, DEFAULT_TASK),
                "start": start.isoformat(),
                "end": end.isoformat(),
                "interval_minutes": int(self._value(CONF_FORECAST_INTERVAL, DEFAULT_FORECAST_INTERVAL)),
                "albedo": float(self._value(CONF_ALBEDO, DEFAULT_ALBEDO)),
            },
            "learning": {
                "enabled": False,
                "allow_geometry_update": geometry_mode != "explicit",
                "historical_production": [],
            },
            "output": {"include_time_series": True},
        }
        return runtime_config

    async def _async_update_data(self) -> dict[str, Any]:
        raw_config = self._build_runtime_config()
        coordinator_notes: list[str] = []
        provider = get_weather_provider(str(self._value(CONF_WEATHER_PROVIDER, DEFAULT_WEATHER_PROVIDER)))
        raw_config["forecast"]["weather"] = await provider.async_get_weather_payload(self.hass, raw_config)
        production_sensor = str(self._value(CONF_PRODUCTION_SENSOR_ENTITY_ID, "")).strip()
        learning_enabled = bool(self._value(CONF_LEARNING_ENABLED, DEFAULT_LEARNING_ENABLED))
        historical_rows = 0
        if learning_enabled and production_sensor:
            local_tz = ZoneInfo(raw_config["site"]["timezone"])
            end_time = dt_util.now().astimezone(local_tz)
            start_time = end_time - timedelta(days=int(self._value(CONF_LEARNING_DAYS, DEFAULT_LEARNING_DAYS)))
            try:
                historical_production = await async_load_historical_production(
                    self.hass,
                    production_sensor,
                    start_time,
                    end_time,
                )
            except Exception as err:
                _LOGGER.warning("Failed to load recorder history for %s: %s", production_sensor, err)
                historical_production = []
                coordinator_notes.append(
                    f"Could not load recorder history for '{production_sensor}', so historical calibration was skipped."
                )
            raw_config["learning"] = {
                "enabled": bool(historical_production),
                "allow_geometry_update": raw_config["geometry"]["mode"] != "explicit",
                "historical_production": historical_production,
            }
            historical_rows = len(historical_production)
            if not historical_rows:
                coordinator_notes.append(
                    f"No usable recorder history was found for '{production_sensor}', so historical calibration was skipped."
                )
        try:
            result = await self.hass.async_add_executor_job(run_plugin, raw_config)
        except Exception as err:
            raise UpdateFailed(f"Solar Forecast Optimizer update failed: {err}") from err
        result.setdefault("diagnostic_notes", [])
        result["diagnostic_notes"].extend(coordinator_notes)
        if learning_enabled and production_sensor and historical_rows:
            result["diagnostic_notes"].append(
                f"Historical calibration used Home Assistant sensor '{production_sensor}' with {historical_rows} history rows."
            )
        return result

    def set_last_service_result(self, result: dict[str, Any]) -> None:
        self.last_service_result = result
        self.async_update_listeners()
