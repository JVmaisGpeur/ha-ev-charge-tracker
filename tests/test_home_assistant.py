"""Scénarios réels dans Home Assistant (lancés par le CI, job home-assistant)."""

from __future__ import annotations

from datetime import timedelta
import pathlib

import pytest

pytest.importorskip("pytest_homeassistant_custom_component")

import voluptuous_serialize  # noqa: E402
from homeassistant import config_entries  # noqa: E402
from homeassistant.data_entry_flow import FlowResultType  # noqa: E402
from homeassistant.exceptions import ServiceValidationError  # noqa: E402
from homeassistant.helpers import config_validation as cv  # noqa: E402
from homeassistant.setup import async_setup_component  # noqa: E402
from homeassistant.util import dt as dt_util  # noqa: E402
from pytest_homeassistant_custom_component.common import (  # noqa: E402
    MockConfigEntry, async_capture_events, async_fire_time_changed, async_mock_service,
)

DOMAIN = "ev_charge_tracker"
MAIN = "binary_sensor.exemple_en_charge"
SW, P, E = "switch.prise", "sensor.prise_puissance", "sensor.prise_energie"
SOC, ODO, AMP, VOLT = "sensor.auto_soc", "sensor.auto_km", "sensor.auto_a", "sensor.auto_v"
COMPONENTS = str(pathlib.Path(__file__).resolve().parent.parent / "custom_components")

# Données telles que la version 1.3 les enregistrait
OLD = {
    "name": "Exemple", "display_name": "Exemple", "plug_power": P, "plug_energy": E, "plug_switch": SW,
    "grid_power": "sensor.reseau", "grid_invert": False, "solar_invert": False, "battery_invert": False,
    "price_entity": "sensor.prix", "threshold": 50, "delay_on": 30, "delay_off": 300,
}
CAR = {"vehicle_soc": SOC, "vehicle_odometer": ODO, "vehicle_current": AMP, "vehicle_voltage": VOLT, "capacity": 8.8}


@pytest.fixture(autouse=True)
def auto_enable(enable_custom_integrations, hass):
    import custom_components
    from homeassistant import loader

    if COMPONENTS not in list(custom_components.__path__):
        custom_components.__path__.append(COMPONENTS)
    hass.data.pop(loader.DATA_CUSTOM_COMPONENTS, None)
    yield


async def put(hass, entity, value, unit=None):
    hass.states.async_set(entity, str(value), {"unit_of_measurement": unit} if unit else {}, force_update=True)
    await hass.async_block_till_done()


async def setup(hass, data):
    assert await async_setup_component(hass, "homeassistant", {})
    assert await async_setup_component(hass, "http", {})
    for e, v, u in ((SW, "off", None), (P, 0, "W"), (E, 10, "kWh"), ("sensor.reseau", 500, "W"),
                    ("sensor.prix", 0.2, None), (SOC, 40, "%"), (ODO, 1000, "km"), (AMP, 0, "A"), (VOLT, 54, "V")):
        await put(hass, e, v, u)
    entry = MockConfigEntry(domain=DOMAIN, data=data)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id), entry.reason
    await hass.async_block_till_done()
    return entry.runtime_data


async def begin(hass, tracker):
    await put(hass, SW, "on")
    await put(hass, P, 2000, "W")
    tracker._cancel_pending()
    tracker._confirm_on(dt_util.utcnow())
    await hass.async_block_till_done()
    assert tracker.charging


async def finish(hass, tracker):
    await put(hass, SW, "off")
    await put(hass, P, 0, "W")
    tracker._cancel_pending()
    tracker._confirm_off(dt_util.utcnow())
    await hass.async_block_till_done()


def call(hass, service, **data):
    return hass.services.async_call(DOMAIN, service, {"entity_id": MAIN, **data}, blocking=True)


async def test_assistant(hass, caplog):
    assert await async_setup_component(hass, "http", {})
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert r["type"] is FlowResultType.FORM, r
    voluptuous_serialize.convert(r["data_schema"], custom_serializer=cv.custom_serializer)
    flat = {k: v for k, v in OLD.items() if k != "display_name"}
    adv = {k: flat.pop(k) for k in ("threshold", "delay_on", "delay_off")}
    r = await hass.config_entries.flow.async_configure(
        r["flow_id"], {**flat, "vehicle": {"vehicle_soc": SOC}, "notifications": {}, "advanced": adv})
    assert r["type"] is FlowResultType.CREATE_ENTRY, r
    await hass.async_block_till_done()
    entry = r["result"]
    assert entry.data["vehicle_soc"] == SOC and entry.data["threshold"] == 50
    assert entry.data["notify_targets"] == ["notify.persistent_notification"]
    assert "vehicle" not in entry.data and "advanced" not in entry.data
    r = await hass.config_entries.options.async_init(entry.entry_id)
    voluptuous_serialize.convert(r["data_schema"], custom_serializer=cv.custom_serializer)
    opts = {**flat, "vehicle": {}, "notifications": {"notify_targets": []}, "advanced": {**adv, "default_target": 70}}
    opts.pop("name")
    r = await hass.config_entries.options.async_configure(r["flow_id"], opts)
    assert r["type"] is FlowResultType.CREATE_ENTRY, r
    await hass.async_block_till_done()
    assert entry.options["default_target"] == 70 and not entry.runtime_data.has_soc
    assert not [x.getMessage() for x in caplog.records if x.levelname == "ERROR"]


async def test_mise_a_jour_depuis_1_3(hass):
    """Sans voiture connectée, rien de nouveau n'apparaît, sauf « branchée »."""
    tracker = await setup(hass, OLD)
    assert not tracker.has_soc and hass.states.get("sensor.exemple_niveau_batterie") is None
    with pytest.raises(ServiceValidationError):
        await call(hass, "set_target_soc", target_soc=80)
    on = async_mock_service(hass, "switch", "turn_on")
    await call(hass, "start_charge")
    assert len(on) == 1


async def test_arret_au_niveau(hass):
    tracker = await setup(hass, {**OLD, **CAR})
    off = async_mock_service(hass, "switch", "turn_off")
    reached = async_capture_events(hass, "ev_charge_tracker_target_reached")
    await call(hass, "set_target_soc", target_soc=80)
    # un attribut qui change, prise coupée, n'efface pas la programmation
    hass.states.async_set(SW, "off", {"x": 1})
    await hass.async_block_till_done()
    assert tracker.target_soc == 80
    await begin(hass, tracker)
    await put(hass, SOC, 79.8, "%")
    assert not off
    await put(hass, SOC, 80.1, "%")
    assert off and reached[0].data["target"] == 80 and reached[0].data["estimated"] is False
    await finish(hass, tracker)
    assert tracker.target_soc is None and tracker.partial == 1
    assert tracker.session()["soc_start"] == 40 and tracker.session()["soc_end"] == 80.1


async def test_niveau_deja_atteint(hass):
    await setup(hass, {**OLD, **CAR})
    on = async_mock_service(hass, "switch", "turn_on")
    with pytest.raises(ServiceValidationError):
        await call(hass, "start_charge", target_soc=40)
    assert not on


async def test_voiture_muette(hass):
    """Le boîtier dort ou perd le Wi-Fi : niveau gardé, puis estimé, et la charge s'arrête quand même."""
    tracker = await setup(hass, {**OLD, **CAR})
    off = async_mock_service(hass, "switch", "turn_off")
    await put(hass, SOC, "unavailable")
    assert tracker.soc == 40
    await begin(hass, tracker)
    await call(hass, "set_target_soc", target_soc=80)
    tracker.readings["soc"]["t"] = (dt_util.utcnow() - timedelta(minutes=10)).isoformat()
    await put(hass, E, 13, "kWh")  # +3 kWh à 0,1 kWh/% = 70 %
    assert tracker.soc == 70 and tracker.soc_estimated and not off
    await put(hass, E, 14.1, "kWh")
    assert off


async def test_charge_complete_remet_a_zero(hass):
    tracker = await setup(hass, {**OLD, **CAR})
    tracker.partial = 10
    tracker._notify()
    advice = "binary_sensor.exemple_charge_complete_conseillee"
    assert hass.states.get(advice).state == "on"
    await begin(hass, tracker)
    await put(hass, SOC, 100, "%")
    ended = async_capture_events(hass, "ev_charge_tracker_session_ended")
    await finish(hass, tracker)
    assert tracker.partial == 0 and tracker.full_total == 1 and tracker.last_full
    assert ended[0].data["charge_type"] == "full"
    assert hass.states.get(advice).state == "off"


async def test_valeurs_de_reveil_ignorees(hass):
    tracker = await setup(hass, {**OLD, **CAR})
    for bad in (163.5, -5, "nan", "unknown"):
        await put(hass, SOC, bad, "%")
        assert tracker.soc == 40


async def test_branchement(hass):
    tracker = await setup(hass, {**OLD, **CAR})
    on = async_mock_service(hass, "switch", "turn_on")
    with pytest.raises(ServiceValidationError):
        await call(hass, "start_charge", require_plugged=True)
    await call(hass, "set_plugged", plugged=True)
    assert hass.states.get("binary_sensor.exemple_branchee").state == "on"
    await call(hass, "start_charge", require_plugged=True, target_soc=80, end_time="06:30")
    assert on and tracker.target_soc == 80 and tracker.stop_at
    await put(hass, ODO, 1005, "km")
    assert not tracker.plugged
    # prise allumée mais rien ne charge
    events = async_capture_events(hass, "ev_charge_tracker_not_charging")
    await call(hass, "set_plugged", plugged=True)
    await put(hass, SW, "on")
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=200))
    await hass.async_block_till_done()
    assert events and not tracker.plugged


async def test_rendement_et_memoire(hass):
    tracker = await setup(hass, {**OLD, **CAR})
    await begin(hass, tracker)
    await put(hass, AMP, 32, "A")
    await put(hass, VOLT, 55, "V")
    tracker._integrate_vehicle(3600)
    await put(hass, E, 12, "kWh")
    await put(hass, SOC, 60, "%")
    await finish(hass, tracker)
    assert tracker.session()["efficiency"] == pytest.approx(88, abs=0.5)
    assert tracker.learned == pytest.approx(0.1, abs=0.001)
    saved = tracker._data()
    tracker._init_vehicle()
    tracker._load(saved)
    assert tracker.partial == 1 and tracker.reading("soc") == 60 and tracker.plugged


async def test_notifications(hass, caplog):
    """Panneau, service et entité sans titre (SMS) ; une destination absente ne bloque pas les autres."""
    targets = ["notify.absent", "notify.persistent_notification", "notify.sms"]
    tracker = await setup(hass, {**OLD, **CAR, "notify_targets": targets})
    panel = async_mock_service(hass, "notify", "persistent_notification")
    sms = async_mock_service(hass, "notify", "send_message")
    hass.states.async_set("notify.sms", "unknown", {"supported_features": 0})
    await begin(hass, tracker)
    assert len(panel) == 1 and "40 %" in panel[0].data["message"]
    assert "title" not in sms[0].data and sms[0].data["message"].startswith("Exemple")
    await put(hass, SOC, 70, "%")
    await finish(hass, tracker)
    assert len(panel) == 2 and "40 → 70 %" in panel[1].data["message"]
    tracker.partial = 10
    tracker._update(dt_util.utcnow())
    tracker._update(dt_util.utcnow())
    await hass.async_block_till_done()
    assert len(panel) == 3  # conseil envoyé une seule fois
    assert "notify.absent" in caplog.text


async def test_sans_notification(hass):
    tracker = await setup(hass, {**OLD, **CAR})
    panel = async_mock_service(hass, "notify", "persistent_notification")
    await begin(hass, tracker)
    await finish(hass, tracker)
    assert not panel
