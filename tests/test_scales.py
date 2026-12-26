"""Scales followed: any weight sensor, and Terraillon BLE."""

from datetime import timedelta

import pytest
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    async_capture_events,
    async_fire_time_changed,
)

from custom_components.people_weight_tracker.const import DOMAIN, EVENT_WEIGHING

from .test_history import ALICE, add_terraillon, owners, setup, weigh

SENSOR = "sensor.other"


def report(hass, value, unit="kg", entity_id=SENSOR):
    hass.states.async_set(
        entity_id, value, {"device_class": "weight", "unit_of_measurement": unit}
    )


async def settle(hass):
    await hass.async_block_till_done()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=11))
    await hass.async_block_till_done()


def weights(hass):
    return [w.weight for w in hass.data[DOMAIN].weighings]


async def test_any_weight_sensor(hass):
    report(hass, "59")
    entry = await setup(hass, scales=[SENSOR])
    events = async_capture_events(hass, EVENT_WEIGHING)
    await settle(hass)
    assert weights(hass) == []  # what it said before being chosen

    # Only the last value counts while the scale hesitates.
    for value in ("20", "58", "61.2", "61"):
        report(hass, value)
    changed = hass.states.get(SENSOR).last_changed
    await settle(hass)
    assert owners(hass.data[DOMAIN]) == [(61, "Alice")]
    weighing = hass.data[DOMAIN].latest
    assert weighing.timestamp == changed
    assert events[0].data == {
        "weighing_id": weighing.id,
        "weight": 61,
        "timestamp": changed.isoformat(),
        "scale": "other",
        "person": "Alice",
        "latest": True,
    }

    # Deleted, then repeated: after a loss of connection, a reload, a restart.
    hass.data[DOMAIN].async_delete([weighing.id])
    for value in ("unavailable", "61", "unknown", "61"):
        report(hass, value)
        await settle(hass)
    await hass.config_entries.async_reload(entry.entry_id)
    await settle(hass)
    hass.states.async_remove(SENSOR)
    report(hass, "61")
    await settle(hass)
    assert weights(hass) == []

    # New after a loss of connection, or while the integration was off.
    report(hass, "unavailable")
    report(hass, "62")
    await settle(hass)
    assert weights(hass) == [62]
    await hass.config_entries.async_unload(entry.entry_id)
    report(hass, "63")
    await hass.config_entries.async_setup(entry.entry_id)
    await settle(hass)
    assert weights(hass) == [62, 63]


async def test_scale_going_back_to_zero(hass):
    report(hass, "0")
    await setup(hass, scales=[SENSOR])
    for _ in range(2):  # the same weight twice is two weighings
        report(hass, "61")
        await hass.async_block_till_done()
        report(hass, "0")
        await settle(hass)
    assert weights(hass) == [61, 61]


async def test_reloaded_before_the_weight_settled(hass):
    report(hass, "0")
    entry = await setup(hass, scales=[SENSOR])
    report(hass, "61")
    await hass.async_block_till_done()
    await hass.config_entries.async_reload(entry.entry_id)
    await settle(hass)
    assert weights(hass) == [61]


async def test_first_weighing_ever(hass):
    report(hass, "unknown")
    await setup(hass, scales=[SENSOR])
    report(hass, "61")
    await settle(hass)
    assert weights(hass) == [61]


@pytest.mark.parametrize(("value", "unit"), [("134.5", "lb"), ("61000", "g"), ("9.606", "st")])
async def test_units(hass, value, unit):
    report(hass, "unknown", unit)
    await setup(hass, scales=[SENSOR])
    report(hass, value, unit)
    await settle(hass)
    assert weights(hass) == [pytest.approx(61, abs=0.02)]


async def test_several_scales_share_the_people(hass, hass_ws_client):
    first = add_terraillon(hass)
    second = add_terraillon(hass, "Guest scale", "11:22:33:44:55:66")
    report(hass, "unknown")
    await setup(hass, scales=[first, second, SENSOR])
    weigh(hass, 61)
    # Recognized from the other scale, even with an identical frame.
    history = weigh(hass, 61, 63.5, address="11:22:33:44:55:66")
    weigh(hass, 61, address="not followed")
    report(hass, "66")
    await settle(hass)
    assert owners(history) == [(61, "Alice"), (61, "Alice"), (63.5, "Alice"), (66, "Alice")]
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": f"{DOMAIN}/subscribe"})
    await client.receive_json()
    data = (await client.receive_json())["event"]
    assert data["scales"] == ["Scale", "Guest scale", "other"]


async def test_terraillon_sensor_is_not_counted_twice(hass):
    scale = add_terraillon(hass)
    await setup(hass, scales=[scale])
    weigh(hass, 61)
    report(hass, "61", entity_id=scale)
    await settle(hass)
    assert weights(hass) == [61]


async def test_renamed_scale(hass):
    registry = er.async_get(hass)
    entity = registry.async_get_or_create("sensor", "demo", "x", suggested_object_id="other")
    report(hass, "0")
    entry = await setup(hass, scales=[SENSOR])
    registry.async_update_entity(entity.entity_id, new_entity_id="sensor.renamed")
    await hass.async_block_till_done()
    assert entry.options["scales"] == ["sensor.renamed"]
    report(hass, "61", entity_id="sensor.renamed")
    await settle(hass)
    assert weights(hass) == [61]


async def test_no_longer_followed(hass):
    report(hass, "0")
    entry = await setup(hass, scales=[SENSOR])
    report(hass, "61")
    await settle(hass)
    hass.config_entries.async_update_entry(entry, options={"scales": []})
    await hass.async_block_till_done()
    report(hass, "62")
    await settle(hass)
    # Followed again: what it said meanwhile doesn't count, and the name is known.
    hass.config_entries.async_update_entry(entry, options={"scales": [SENSOR]})
    await settle(hass)
    history = hass.data[DOMAIN]
    assert weights(hass) == [61]
    assert history.scale_name(history.latest) == "other"


async def test_config_flow(hass):
    scale = add_terraillon(hass)
    report(hass, "5", entity_id="sensor.parcel")
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    (key, selector), = result["data_schema"].schema.items()
    assert key.default() == [scale]  # the other one may be anything
    assert selector.config["include_entities"] == ["sensor.parcel", scale]
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"scales": [scale]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"] == {"scales": [scale]}
    await hass.async_block_till_done()
    assert owners(weigh(hass, 61)) == [(61, None)]
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["reason"] == "single_instance_allowed"


async def test_own_sensors_are_not_scales(hass, hass_ws_client):
    entry = await setup(hass, [ALICE], scales=[])
    weigh(hass, 61)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "settings"}
    )
    selector = next(iter(result["data_schema"].schema.values()))
    assert selector.config["include_entities"] == []
