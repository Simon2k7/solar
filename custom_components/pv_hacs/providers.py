from __future__ import annotations

from typing import Any, Protocol

from homeassistant.core import HomeAssistant

from .const import DEFAULT_WEATHER_PROVIDER


class WeatherProvider(Protocol):
    async def async_get_weather_payload(
        self, hass: HomeAssistant, runtime_config: dict[str, Any]
    ) -> list[dict[str, Any]]:
        """Return weather payload entries compatible with the PV model."""


class ClearSkyWeatherProvider:
    async def async_get_weather_payload(
        self, hass: HomeAssistant, runtime_config: dict[str, Any]
    ) -> list[dict[str, Any]]:
        # The model's clear-sky branch is the current MVP weather backend.
        return []


def get_weather_provider(provider_name: str = DEFAULT_WEATHER_PROVIDER) -> WeatherProvider:
    if provider_name == DEFAULT_WEATHER_PROVIDER:
        return ClearSkyWeatherProvider()
    return ClearSkyWeatherProvider()
