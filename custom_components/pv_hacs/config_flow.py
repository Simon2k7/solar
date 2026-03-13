from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector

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
    CONF_NAME,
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
    DEFAULT_NAME,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_TASK,
    DEFAULT_TEMPERATURE_COEFFICIENT,
    DEFAULT_WEATHER_PROVIDER,
    DOMAIN,
    GEOMETRY_MODES,
    TASK_MODES,
    WEATHER_PROVIDERS,
)


def _optional_float(value: Any) -> float | None:
    if value in ("", None):
        return None
    return float(value)


def _validate_user_step(user_input: dict[str, Any]) -> dict[str, Any]:
    validated = dict(user_input)
    try:
        validated[CONF_DC_KWP] = float(user_input[CONF_DC_KWP])
        validated[CONF_PRODUCTION_SENSOR_ENTITY_ID] = str(user_input.get(CONF_PRODUCTION_SENSOR_ENTITY_ID, "")).strip()
        validated[CONF_LEARNING_ENABLED] = bool(user_input.get(CONF_LEARNING_ENABLED, DEFAULT_LEARNING_ENABLED))
        validated[CONF_LEARNING_DAYS] = int(user_input.get(CONF_LEARNING_DAYS, DEFAULT_LEARNING_DAYS))
        if not user_input[CONF_USE_HOMEASSISTANT_LOCATION]:
            validated[CONF_LATITUDE] = float(user_input[CONF_LATITUDE])
            validated[CONF_LONGITUDE] = float(user_input[CONF_LONGITUDE])
            validated[CONF_ALTITUDE] = float(user_input[CONF_ALTITUDE])
            validated[CONF_TIMEZONE] = str(user_input[CONF_TIMEZONE])
    except (TypeError, ValueError) as err:
        raise ValueError("invalid_numeric") from err
    return validated


def _validate_options_step(user_input: dict[str, Any]) -> dict[str, Any]:
    validated = dict(user_input)
    try:
        validated[CONF_DEGRADATION] = float(user_input[CONF_DEGRADATION])
        validated[CONF_TEMPERATURE_COEFFICIENT] = float(user_input[CONF_TEMPERATURE_COEFFICIENT])
        validated[CONF_FORECAST_INTERVAL] = int(user_input[CONF_FORECAST_INTERVAL])
        validated[CONF_SCAN_INTERVAL] = int(user_input[CONF_SCAN_INTERVAL])
        validated[CONF_FORECAST_HOURS] = int(user_input[CONF_FORECAST_HOURS])
        validated[CONF_ALBEDO] = float(user_input[CONF_ALBEDO])
        validated[CONF_LEARNING_DAYS] = int(user_input[CONF_LEARNING_DAYS])
        validated[CONF_AC_KW] = _optional_float(user_input.get(CONF_AC_KW))
        validated[CONF_PERFORMANCE_RATIO] = _optional_float(user_input.get(CONF_PERFORMANCE_RATIO))
        validated[CONF_LOSSES] = _optional_float(user_input.get(CONF_LOSSES))
        validated[CONF_AZIMUTH] = _optional_float(user_input.get(CONF_AZIMUTH))
        validated[CONF_TILT] = _optional_float(user_input.get(CONF_TILT))
        validated[CONF_PRODUCTION_SENSOR_ENTITY_ID] = str(user_input.get(CONF_PRODUCTION_SENSOR_ENTITY_ID, "")).strip()
        validated[CONF_LEARNING_ENABLED] = bool(user_input.get(CONF_LEARNING_ENABLED, DEFAULT_LEARNING_ENABLED))
    except (TypeError, ValueError) as err:
        raise ValueError("invalid_numeric") from err

    if validated[CONF_GEOMETRY_MODE] == "explicit" and (
        validated.get(CONF_AZIMUTH) is None or validated.get(CONF_TILT) is None
    ):
        raise ValueError("explicit_geometry_required")

    return validated


def _user_defaults(flow: config_entries.ConfigFlow | config_entries.OptionsFlow, source: dict[str, Any] | None = None) -> dict[str, Any]:
    data = source or {}
    return {
        CONF_NAME: data.get(CONF_NAME, DEFAULT_NAME),
        CONF_USE_HOMEASSISTANT_LOCATION: data.get(CONF_USE_HOMEASSISTANT_LOCATION, True),
        CONF_LATITUDE: data.get(CONF_LATITUDE, getattr(flow.hass.config, "latitude", "")),
        CONF_LONGITUDE: data.get(CONF_LONGITUDE, getattr(flow.hass.config, "longitude", "")),
        CONF_TIMEZONE: data.get(CONF_TIMEZONE, getattr(flow.hass.config, "time_zone", "")),
        CONF_ALTITUDE: data.get(CONF_ALTITUDE, getattr(flow.hass.config, "elevation", 0)),
        CONF_DC_KWP: data.get(CONF_DC_KWP, ""),
        CONF_PRODUCTION_SENSOR_ENTITY_ID: data.get(CONF_PRODUCTION_SENSOR_ENTITY_ID),
        CONF_LEARNING_ENABLED: data.get(CONF_LEARNING_ENABLED, DEFAULT_LEARNING_ENABLED),
        CONF_LEARNING_DAYS: data.get(CONF_LEARNING_DAYS, DEFAULT_LEARNING_DAYS),
    }


def _options_defaults(source: dict[str, Any] | None = None) -> dict[str, Any]:
    data = source or {}
    return {
        CONF_AC_KW: data.get(CONF_AC_KW),
        CONF_PERFORMANCE_RATIO: data.get(CONF_PERFORMANCE_RATIO),
        CONF_LOSSES: data.get(CONF_LOSSES),
        CONF_DEGRADATION: data.get(CONF_DEGRADATION, 0.0),
        CONF_TEMPERATURE_COEFFICIENT: data.get(CONF_TEMPERATURE_COEFFICIENT, DEFAULT_TEMPERATURE_COEFFICIENT),
        CONF_GEOMETRY_MODE: data.get(CONF_GEOMETRY_MODE, DEFAULT_GEOMETRY_MODE),
        CONF_AZIMUTH: data.get(CONF_AZIMUTH),
        CONF_TILT: data.get(CONF_TILT),
        CONF_FORECAST_INTERVAL: data.get(CONF_FORECAST_INTERVAL, DEFAULT_FORECAST_INTERVAL),
        CONF_SCAN_INTERVAL: data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
        CONF_FORECAST_HOURS: data.get(CONF_FORECAST_HOURS, DEFAULT_FORECAST_HOURS),
        CONF_ALBEDO: data.get(CONF_ALBEDO, DEFAULT_ALBEDO),
        CONF_TASK: data.get(CONF_TASK, DEFAULT_TASK),
        CONF_WEATHER_PROVIDER: data.get(CONF_WEATHER_PROVIDER, DEFAULT_WEATHER_PROVIDER),
        CONF_PRODUCTION_SENSOR_ENTITY_ID: data.get(CONF_PRODUCTION_SENSOR_ENTITY_ID),
        CONF_LEARNING_ENABLED: data.get(CONF_LEARNING_ENABLED, DEFAULT_LEARNING_ENABLED),
        CONF_LEARNING_DAYS: data.get(CONF_LEARNING_DAYS, DEFAULT_LEARNING_DAYS),
    }


def _user_schema(defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_NAME, default=defaults[CONF_NAME]): selector.TextSelector(),
            vol.Required(
                CONF_USE_HOMEASSISTANT_LOCATION,
                default=defaults[CONF_USE_HOMEASSISTANT_LOCATION],
            ): selector.BooleanSelector(),
            vol.Required(CONF_LATITUDE, default=defaults[CONF_LATITUDE]): selector.NumberSelector(
                selector.NumberSelectorConfig(min=-90, max=90, step="any", mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Required(CONF_LONGITUDE, default=defaults[CONF_LONGITUDE]): selector.NumberSelector(
                selector.NumberSelectorConfig(min=-180, max=180, step="any", mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Required(CONF_TIMEZONE, default=defaults[CONF_TIMEZONE]): selector.TextSelector(),
            vol.Required(CONF_ALTITUDE, default=defaults[CONF_ALTITUDE]): selector.NumberSelector(
                selector.NumberSelectorConfig(step="any", mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Required(CONF_DC_KWP, default=defaults[CONF_DC_KWP]): selector.NumberSelector(
                selector.NumberSelectorConfig(min=0, step="any", mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Optional(
                CONF_PRODUCTION_SENSOR_ENTITY_ID,
                default=defaults[CONF_PRODUCTION_SENSOR_ENTITY_ID],
            ): selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor")),
            vol.Required(
                CONF_LEARNING_ENABLED,
                default=defaults[CONF_LEARNING_ENABLED],
            ): selector.BooleanSelector(),
            vol.Required(CONF_LEARNING_DAYS, default=defaults[CONF_LEARNING_DAYS]): selector.NumberSelector(
                selector.NumberSelectorConfig(min=3, max=90, step=1, mode=selector.NumberSelectorMode.BOX)
            ),
        }
    )


def _options_schema(defaults: dict[str, Any]) -> vol.Schema:
    schema: dict[Any, Any] = {
        vol.Optional(CONF_AC_KW, default=defaults[CONF_AC_KW]): selector.NumberSelector(
            selector.NumberSelectorConfig(min=0, step="any", mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Optional(CONF_PERFORMANCE_RATIO, default=defaults[CONF_PERFORMANCE_RATIO]): selector.NumberSelector(
            selector.NumberSelectorConfig(min=0, max=1.2, step="any", mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Optional(CONF_LOSSES, default=defaults[CONF_LOSSES]): selector.NumberSelector(
            selector.NumberSelectorConfig(min=0, max=1.0, step="any", mode=selector.NumberSelectorMode.BOX)
        ),
            vol.Required(CONF_DEGRADATION, default=defaults[CONF_DEGRADATION]): selector.NumberSelector(
                selector.NumberSelectorConfig(min=0, max=1.0, step="any", mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Required(
                CONF_TEMPERATURE_COEFFICIENT,
                default=defaults[CONF_TEMPERATURE_COEFFICIENT],
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(step="any", mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Required(CONF_GEOMETRY_MODE, default=defaults[CONF_GEOMETRY_MODE]): selector.SelectSelector(
                selector.SelectSelectorConfig(options=GEOMETRY_MODES, mode=selector.SelectSelectorMode.DROPDOWN)
            ),
        vol.Optional(CONF_AZIMUTH, default=defaults[CONF_AZIMUTH]): selector.NumberSelector(
            selector.NumberSelectorConfig(min=0, max=360, step="any", mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Optional(CONF_TILT, default=defaults[CONF_TILT]): selector.NumberSelector(
            selector.NumberSelectorConfig(min=0, max=90, step="any", mode=selector.NumberSelectorMode.BOX)
        ),
            vol.Required(CONF_FORECAST_INTERVAL, default=defaults[CONF_FORECAST_INTERVAL]): selector.NumberSelector(
                selector.NumberSelectorConfig(min=5, max=360, step=1, mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Required(CONF_SCAN_INTERVAL, default=defaults[CONF_SCAN_INTERVAL]): selector.NumberSelector(
                selector.NumberSelectorConfig(min=1, max=360, step=1, mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Required(CONF_FORECAST_HOURS, default=defaults[CONF_FORECAST_HOURS]): selector.NumberSelector(
                selector.NumberSelectorConfig(min=1, max=168, step=1, mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Required(CONF_ALBEDO, default=defaults[CONF_ALBEDO]): selector.NumberSelector(
                selector.NumberSelectorConfig(min=0, max=1.0, step="any", mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Required(CONF_TASK, default=defaults[CONF_TASK]): selector.SelectSelector(
                selector.SelectSelectorConfig(options=TASK_MODES, mode=selector.SelectSelectorMode.DROPDOWN)
            ),
            vol.Required(CONF_WEATHER_PROVIDER, default=defaults[CONF_WEATHER_PROVIDER]): selector.SelectSelector(
                selector.SelectSelectorConfig(options=WEATHER_PROVIDERS, mode=selector.SelectSelectorMode.DROPDOWN)
            ),
        vol.Optional(
            CONF_PRODUCTION_SENSOR_ENTITY_ID,
            default=defaults[CONF_PRODUCTION_SENSOR_ENTITY_ID],
        ): selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor")),
            vol.Required(
                CONF_LEARNING_ENABLED,
                default=defaults[CONF_LEARNING_ENABLED],
            ): selector.BooleanSelector(),
            vol.Required(CONF_LEARNING_DAYS, default=defaults[CONF_LEARNING_DAYS]): selector.NumberSelector(
                selector.NumberSelectorConfig(min=3, max=90, step=1, mode=selector.NumberSelectorMode.BOX)
            ),
    }
    return vol.Schema(schema)


class PVHACSConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                validated = _validate_user_step(user_input)
            except ValueError as err:
                errors["base"] = str(err)
            else:
                await self.async_set_unique_id(f"{validated[CONF_NAME]}_{validated[CONF_DC_KWP]}")
                self._abort_if_unique_id_configured()
                data = {**_options_defaults(), **validated}
                return self.async_create_entry(title=validated[CONF_NAME], data=data)

        return self.async_show_form(
            step_id="user",
            data_schema=_user_schema(_user_defaults(self)),
            errors=errors,
        )

    @staticmethod
    def async_get_options_flow(config_entry):
        return PVHACSOptionsFlow(config_entry)


class PVHACSOptionsFlow(config_entries.OptionsFlow):
    def __init__(self, config_entry) -> None:
        self.config_entry = config_entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                validated = _validate_options_step(user_input)
            except ValueError as err:
                errors["base"] = str(err)
            else:
                return self.async_create_entry(title="", data=validated)

        source = {**self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(
            step_id="init",
            data_schema=_options_schema(_options_defaults(source)),
            errors=errors,
        )
