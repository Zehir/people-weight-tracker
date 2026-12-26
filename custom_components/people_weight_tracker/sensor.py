"""Sensors: weight of each person, weighings to assign."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfMass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import slugify

from .const import DOMAIN, PANEL_PATH, SIGNAL_HISTORY
from .history import WeighingHistory

PEOPLE_DEVICE = DeviceInfo(
    identifiers={(DOMAIN, "people")},
    configuration_url=f"homeassistant://{PANEL_PATH}",
    entry_type=DeviceEntryType.SERVICE,
    translation_key="people",
)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    history: WeighingHistory = hass.data[DOMAIN]
    if history.people:
        async_add_entities(
            [
                UnassignedSensor(history),
                *(PersonWeightSensor(history, pid, name) for pid, name in history.people.items()),
            ]
        )


class _HistorySensor(SensorEntity):
    """Computed from the stored history, so it follows corrections."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_device_info = PEOPLE_DEVICE

    def __init__(self, history: WeighingHistory) -> None:
        self._history = history

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(self.hass, SIGNAL_HISTORY, self.async_write_ha_state)
        )


class UnassignedSensor(_HistorySensor):
    _attr_translation_key = "unassigned"
    _attr_unique_id = "unassigned"

    def __init__(self, history: WeighingHistory) -> None:
        super().__init__(history)
        # Entity IDs are in English whatever the language, here and below.
        self.entity_id = "sensor.weighings_to_assign"

    @property
    def native_value(self) -> int:
        return len(self._history.unassigned)


class PersonWeightSensor(_HistorySensor):
    # No state class: Home Assistant would compute statistics that keep the
    # weighings assigned by mistake. history.py writes them instead.
    _attr_translation_key = "person_weight"
    _attr_device_class = SensorDeviceClass.WEIGHT
    _attr_native_unit_of_measurement = UnitOfMass.KILOGRAMS
    _attr_suggested_display_precision = 1

    def __init__(self, history: WeighingHistory, person_id: str, name: str) -> None:
        super().__init__(history)
        self._person_id = person_id
        self._attr_unique_id = f"person_{person_id}_weight"
        self._attr_translation_placeholders = {"person": name}
        self.entity_id = f"sensor.weighings_weight_{slugify(name)}"

    @property
    def native_value(self) -> float | None:
        latest = self._history.latest_of(self._person_id)
        return latest.weight if latest else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if (latest := self._history.latest_of(self._person_id)) is None:
            return None
        return {"weighing_id": latest.id, "weighed_at": latest.timestamp.isoformat()}
