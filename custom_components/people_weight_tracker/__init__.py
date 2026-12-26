"""Weight history of each person, from any scale."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    config_validation as cv,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN, SIGNAL_HISTORY
from .frontend import async_setup_frontend
from .history import WeighingHistory
from .scales import async_follow_scales
from .services import async_setup_services

PLATFORMS = [Platform.SELECT, Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    history = WeighingHistory(hass)
    await history.async_load()
    hass.data[DOMAIN] = history
    async_setup_services(hass)
    await async_setup_frontend(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    history: WeighingHistory = hass.data[DOMAIN]
    _remove_stale_entities(hass, entry, history)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    async_follow_scales(hass, entry, history)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    async_dispatcher_send(hass, SIGNAL_HISTORY)  # the scales may have changed
    return True


async def _async_reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    # The history stays, even when the integration is removed: it is found
    # again when it is added back.
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


def _remove_stale_entities(
    hass: HomeAssistant, entry: ConfigEntry, history: WeighingHistory
) -> None:
    """Remove the entities of the people who were removed."""
    keep = {f"person_{person_id}_weight" for person_id in history.people}
    if history.people:
        keep |= {"unassigned", "last_person"}
    registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if entity.unique_id not in keep:
            registry.async_remove(entity.entity_id)
    devices = dr.async_get(hass)
    if not history.people and (device := devices.async_get_device({(DOMAIN, "people")})):
        devices.async_remove_device(device.id)
