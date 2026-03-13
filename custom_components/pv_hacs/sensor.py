from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Any, Callable
from zoneinfo import ZoneInfo

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorEntityDescription, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfEnergy, UnitOfPower
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo, EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import COORDINATOR, DOMAIN
from .coordinator import PVHACSCoordinator


def _local_date(result: dict[str, Any], offset: int = 0) -> str:
    timezone_name = result["used_inputs"]["site"]["timezone"]
    local_tz = ZoneInfo(timezone_name)
    current_date = dt_util.now().astimezone(local_tz).date() + timedelta(days=offset)
    return current_date.isoformat()


def _daily_value(result: dict[str, Any], day: str, key: str) -> float | None:
    for row in result.get("forecast", {}).get("daily_totals", []):
        if row["date"] == day:
            return row.get(key)
    return None


def _current_power(result: dict[str, Any]) -> float | None:
    series = result.get("forecast", {}).get("time_series", [])
    if not series:
        return None
    for row in series:
        value = row.get("ac_kw")
        if value is not None:
            return value
    return None


def _next_hour_energy(result: dict[str, Any]) -> float | None:
    series = result.get("forecast", {}).get("time_series", [])
    if len(series) < 2:
        return None
    return series[1].get("energy_kwh")


def _parameter_source(result: dict[str, Any], key: str) -> str | None:
    return result.get("parameters", {}).get(key, {}).get("source")


@dataclass(frozen=True, kw_only=True)
class PVHACSSensorDescription(SensorEntityDescription):
    value_fn: Callable[[dict[str, Any]], Any]
    attributes_fn: Callable[[dict[str, Any], PVHACSCoordinator], dict[str, Any]] | None = None


def _common_attributes(result: dict[str, Any], coordinator: PVHACSCoordinator) -> dict[str, Any]:
    attributes = {
        "assumptions": result.get("assumptions", []),
        "uncertainty": result.get("uncertainty", {}),
        "summary": result.get("summary", {}),
        "parameters": result.get("parameters", {}),
        "yield_estimates": result.get("yield_estimates", {}),
        "learning_updates": result.get("learning_updates", {}),
        "diagnostic_notes": result.get("diagnostic_notes", []),
    }
    if coordinator.last_service_result is not None:
        attributes["last_service_summary"] = coordinator.last_service_result.get("summary", {})
    return attributes


SENSORS: tuple[PVHACSSensorDescription, ...] = (
    PVHACSSensorDescription(
        key="current_power",
        name="Solar Forecast Current Power",
        native_unit_of_measurement=UnitOfPower.KILO_WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_current_power,
        attributes_fn=_common_attributes,
    ),
    PVHACSSensorDescription(
        key="next_hour_energy",
        name="Solar Forecast Next Hour Energy",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_next_hour_energy,
        attributes_fn=_common_attributes,
    ),
    PVHACSSensorDescription(
        key="today_energy",
        name="Solar Forecast Today Energy",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda result: _daily_value(result, _local_date(result, 0), "energy_kwh"),
        attributes_fn=_common_attributes,
    ),
    PVHACSSensorDescription(
        key="tomorrow_energy",
        name="Solar Forecast Tomorrow Energy",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda result: _daily_value(result, _local_date(result, 1), "energy_kwh"),
        attributes_fn=_common_attributes,
    ),
    PVHACSSensorDescription(
        key="annual_specific_yield",
        name="Solar Forecast Annual Specific Yield",
        native_unit_of_measurement="kWh/kWp",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda result: result.get("summary", {}).get("annual_specific_yield_kwh_per_kwp"),
        attributes_fn=_common_attributes,
    ),
    PVHACSSensorDescription(
        key="optimized_azimuth",
        name="Solar Forecast Optimized Azimuth",
        native_unit_of_measurement="deg",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda result: result.get("summary", {}).get("effective_azimuth_deg"),
        attributes_fn=lambda result, coordinator: {
            **_common_attributes(result, coordinator),
            "parameter_source": _parameter_source(result, "azimuth_deg"),
        },
    ),
    PVHACSSensorDescription(
        key="optimized_tilt",
        name="Solar Forecast Optimized Tilt",
        native_unit_of_measurement="deg",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda result: result.get("summary", {}).get("effective_tilt_deg"),
        attributes_fn=lambda result, coordinator: {
            **_common_attributes(result, coordinator),
            "parameter_source": _parameter_source(result, "tilt_deg"),
        },
    ),
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: PVHACSCoordinator = hass.data[DOMAIN][COORDINATOR][entry.entry_id]
    async_add_entities(PVHACSSensor(coordinator, entry, description) for description in SENSORS)


class PVHACSSensor(CoordinatorEntity[PVHACSCoordinator], SensorEntity):
    entity_description: PVHACSSensorDescription
    _attr_has_entity_name = False

    def __init__(self, coordinator: PVHACSCoordinator, entry: ConfigEntry, description: PVHACSSensorDescription) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_name = description.name
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Solar Forecast Optimizer",
            model="Photovoltaic Forecast Integration",
        )

    @property
    def native_value(self) -> Any:
        if not self.coordinator.data:
            return None
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if not self.coordinator.data or self.entity_description.attributes_fn is None:
            return None
        return self.entity_description.attributes_fn(self.coordinator.data, self.coordinator)
