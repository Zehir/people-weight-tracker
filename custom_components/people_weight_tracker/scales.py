"""Scales followed: turn what they report into weighings.

Any weight sensor can be followed. Terraillon BLE also fires an event for each
weighing, which is better than its sensor: it has the exact time, and the
weighings made while Home Assistant was out of reach.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_DEVICE_CLASS,
    ATTR_UNIT_OF_MEASUREMENT,
    CONF_ADDRESS,
    UnitOfMass,
)
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, State, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.event import (
    async_call_later,
    async_track_entity_registry_updated_event,
    async_track_state_change_event,
)
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import MassConverter

from .const import CONF_SCALES, DOMAIN
from .history import WeighingHistory

TERRAILLON = "terraillon_ble"
TERRAILLON_EVENT = "terraillon_ble_measurement"
TERRAILLON_SUFFIX = "_weight"

# Some scales report the weight while it settles: the last value counts.
SETTLE_DELAY = 10  # s
MIN_WEIGHT = 1.0  # kg, below it the scale is empty


@callback
def available_scales(hass: HomeAssistant) -> list[str]:
    """Weight sensors that can be followed: all but the ones of this integration."""
    registry = er.async_get(hass)
    found = []
    for state in hass.states.async_all("sensor"):
        if state.attributes.get(ATTR_DEVICE_CLASS) != SensorDeviceClass.WEIGHT:
            continue
        entity = registry.async_get(state.entity_id)
        if entity is None or entity.platform != DOMAIN:
            found.append(state.entity_id)
    return sorted(found)


@callback
def terraillon_scales(hass: HomeAssistant) -> list[str]:
    """Bathroom scales for sure, unlike the other weight sensors."""
    registry = er.async_get(hass)
    return [
        entity_id
        for entity_id in available_scales(hass)
        if (entity := registry.async_get(entity_id)) and entity.platform == TERRAILLON
    ]


@callback
def scale_name(hass: HomeAssistant, entity_id: str) -> str:
    """Name of the device, else of the sensor."""
    entity = er.async_get(hass).async_get(entity_id)
    if entity and entity.device_id and (device := dr.async_get(hass).async_get(entity.device_id)):
        if name := device.name_by_user or device.name:
            return name
    state = hass.states.get(entity_id)
    return state.name if state else entity_id


def _kilograms(state: State | None) -> float | None:
    """None when it is not a weight."""
    if state is None:
        return None
    unit = state.attributes.get(ATTR_UNIT_OF_MEASUREMENT)
    if unit not in MassConverter.VALID_UNITS:
        return None
    try:
        weight = MassConverter.convert(float(state.state), unit, UnitOfMass.KILOGRAMS)
    except ValueError:  # unknown, unavailable
        return None
    return round(weight, 2) if 0 <= weight < 1000 else None


@callback
def async_follow_scales(hass: HomeAssistant, entry: ConfigEntry, history: WeighingHistory) -> None:
    """Follow the scales chosen in the options, until the entry is unloaded."""
    entity_ids: list[str] = entry.options.get(CONF_SCALES, [])
    registry = er.async_get(hass)
    names: dict[str, str] = {}
    sensors: dict[str, str] = {}  # key of the scale in the history, by entity
    addresses: set[str] = set()
    for entity_id in entity_ids:
        entity = registry.async_get(entity_id)
        if entity and entity.platform == TERRAILLON:
            key = entity.unique_id.removesuffix(TERRAILLON_SUFFIX)
            addresses.add(key)
        else:
            key = sensors[entity_id] = entity.id if entity else entity_id
        names[key] = scale_name(hass, entity_id)
    history.async_set_scales(names, set(sensors.values()))

    if addresses:

        @callback
        def on_event(event: Event) -> None:
            data = event.data
            if data[CONF_ADDRESS] in addresses:
                timestamp = data["timestamp"] and dt_util.parse_datetime(data["timestamp"])
                history.async_add(data[CONF_ADDRESS], data["weight"], timestamp, data["raw"])

        entry.async_on_unload(hass.bus.async_listen(TERRAILLON_EVENT, on_event))

    if sensors:
        followers = {entity_id: _Sensor(hass, history, key) for entity_id, key in sensors.items()}

        @callback
        def on_state(event: Event[EventStateChangedData]) -> None:
            followers[event.data["entity_id"]].async_changed(
                event.data["old_state"], event.data["new_state"]
            )

        entry.async_on_unload(async_track_state_change_event(hass, list(sensors), on_state))
        for entity_id, follower in followers.items():
            entry.async_on_unload(follower.async_stop)
            # What it says now may have come while it was not followed.
            follower.async_changed(None, hass.states.get(entity_id))

    @callback
    def on_registry(event: Event[er.EventEntityRegistryUpdatedData]) -> None:
        data = event.data
        if data["action"] == "update":
            if (old := data.get("old_entity_id")) is None:
                return
            renamed = [data["entity_id"] if e == old else e for e in entity_ids]
            hass.config_entries.async_update_entry(  # reloads
                entry, options={**entry.options, CONF_SCALES: renamed}
            )
        else:  # may be another scale from now on
            hass.config_entries.async_schedule_reload(entry.entry_id)

    if entity_ids:
        entry.async_on_unload(
            async_track_entity_registry_updated_event(hass, entity_ids, on_registry)
        )


class _Sensor:
    """A weight sensor: tell new weighings from values it only repeats."""

    def __init__(self, hass: HomeAssistant, history: WeighingHistory, key: str) -> None:
        self._hass = hass
        self._history = history
        self._key = key
        self._pending: tuple[float, datetime] | None = None
        self._cancel: Callable[[], None] | None = None

    @callback
    def async_changed(self, old: State | None, new: State | None) -> None:
        weight = _kilograms(new)
        previous = _kilograms(old)
        if weight is None or weight == previous:
            return
        if previous is None:
            # Back after a restart or a loss of connection, usually with the
            # value it had before.
            seen = self._history.last_values.get(self._key)
            if weight == seen:
                return
            if seen is None and old is None:  # just chosen: only the next ones count
                self._history.async_seen(self._key, weight)
                return
        if weight < MIN_WEIGHT:  # stepped off
            self._record()
            self._history.async_seen(self._key, weight)
            return
        self.async_stop()
        self._pending = (weight, new.last_changed)
        self._cancel = async_call_later(self._hass, SETTLE_DELAY, self._settled)

    @callback
    def async_stop(self) -> None:
        # What was pending is seen again when the sensor is followed again.
        if self._cancel:
            self._cancel()
        self._cancel = self._pending = None

    @callback
    def _settled(self, _now: datetime) -> None:
        self._cancel = None
        self._record()

    def _record(self) -> None:
        if self._pending is None:
            return
        weight, when = self._pending
        self.async_stop()
        self._history.async_seen(self._key, weight)
        self._history.async_add(self._key, weight, when)
