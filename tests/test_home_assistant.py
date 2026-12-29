"""Scénarios réels dans Home Assistant (lancés par le CI, job home-assistant)."""

from __future__ import annotations

from datetime import timedelta
import pathlib

import pytest

pytest.importorskip("pytest_homeassistant_custom_component")

import voluptuous_serialize  # noqa: E402
from homeassistant import config_entries  # noqa: E402
from homeassistant.data_entry_flow import FlowResultType  # noqa: E402
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError  # noqa: E402
from homeassistant.helpers import config_validation as cv  # noqa: E402
from homeassistant.core import SupportsResponse  # noqa: E402
from homeassistant.helpers import entity_registry as er  # noqa: E402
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

CELLS = ["sensor.auto_cellule_1", "sensor.auto_cellule_2", "sensor.auto_cellule_3"]
TEMPS = ["sensor.auto_module_1", "sensor.auto_module_2"]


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
        r["flow_id"], {**flat, "vehicle": {"vehicle_soc": SOC, "vehicle_cells": CELLS}, "notifications": {}, "advanced": adv})
    assert r["type"] is FlowResultType.CREATE_ENTRY, r
    await hass.async_block_till_done()
    entry = r["result"]
    assert entry.data["vehicle_soc"] == SOC and entry.data["threshold"] == 50
    assert entry.data["vehicle_cells"] == CELLS
    assert entry.data["notify_targets"] == ["notify.persistent_notification"]
    assert "vehicle" not in entry.data and "advanced" not in entry.data
    r = await hass.config_entries.options.async_init(entry.entry_id)
    voluptuous_serialize.convert(r["data_schema"], custom_serializer=cv.custom_serializer)
    opts = {**flat, "vehicle": {}, "notifications": {"notify_targets": []},
            "advanced": {**adv, "default_target": 70, "offpeak_start": "23:00:00", "offpeak_end": "06:00:00"}}
    opts.pop("name")
    r = await hass.config_entries.options.async_configure(r["flow_id"], opts)
    assert r["type"] is FlowResultType.CREATE_ENTRY, r
    await hass.async_block_till_done()
    assert entry.options["default_target"] == 70 and not entry.runtime_data.has_soc
    assert entry.options["offpeak_start"] == "23:00:00" and entry.runtime_data.next_offpeak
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


async def test_details_batterie(hass):
    """Cellules et modules : ordre, unités, valeurs de réveil, dernier relevé gardé puis nettoyé."""
    tracker = await setup(hass, {**OLD, **CAR, "vehicle_cells": CELLS, "vehicle_module_temps": TEMPS})
    level = "sensor.exemple_niveau_batterie"
    assert hass.states.get(level).attributes["cells"] == [{"entity": e, "v": None, "t": None} for e in CELLS]
    await put(hass, CELLS[0], 3.7, "V")
    await put(hass, CELLS[1], 3650, "mV")
    await put(hass, CELLS[2], 0, "V")  # valeur de remplissage au réveil
    await put(hass, TEMPS[0], 50, "°F")
    await put(hass, TEMPS[1], 215, "°C")
    await put(hass, CELLS[0], "unavailable")  # la voiture dort
    attrs = hass.states.get(level).attributes
    assert [c["v"] for c in attrs["cells"]] == [3.7, 3.65, None]
    assert attrs["cells"][0]["t"] and [m["v"] for m in attrs["module_temps"]] == [10, None]
    # Mémoire : relevés gardés au redémarrage, sauf ceux d'un capteur retiré des réglages
    saved = tracker._data()
    entry = tracker.entry
    hass.config_entries.async_update_entry(entry, data={**entry.data, "vehicle_cells": CELLS[:1]})
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    tracker = entry.runtime_data
    tracker._load(saved)
    assert set(tracker.details) == {CELLS[0], TEMPS[0]}


async def test_mise_a_jour_depuis_1_5(hass):
    """Réglages et mémoire de la 1.5 : aucun détail, donc pas de bouton sur la carte."""
    tracker = await setup(hass, {**OLD, **CAR})
    saved = tracker._data()
    saved["vehicle"].pop("details")
    tracker._load(saved)
    attrs = hass.states.get("sensor.exemple_niveau_batterie").attributes
    assert tracker.reading("soc") == 40 and attrs["cells"] == [] and attrs["module_temps"] == []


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


# ----------------------------------------------------------------------
# Charge programmée (1.5.0)
# ----------------------------------------------------------------------
PLAN = "sensor.exemple_depart_programme"


async def later(hass, **delta):
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(**delta))
    await hass.async_block_till_done()


def in_two_hours():
    return (dt_util.now() + timedelta(hours=2)).replace(second=0, microsecond=0)


async def test_charge_programmee(hass):
    """La prise est coupée, attend l'heure, puis démarre avec le niveau et l'heure de fin."""
    tracker = await setup(hass, {**OLD, **CAR})
    await put(hass, SW, "on")
    off = async_mock_service(hass, "switch", "turn_off")
    on = async_mock_service(hass, "switch", "turn_on")
    events = async_capture_events(hass, "ev_charge_tracker_scheduled_start")
    start = in_two_hours()
    end = start + timedelta(hours=3)
    await call(hass, "start_charge", target_soc=80, start_time=start.isoformat(), end_time=end.strftime("%H:%M"))
    await hass.async_block_till_done()
    assert len(off) == 1 and not on  # prise coupée en attendant
    await put(hass, SW, "off")
    state = hass.states.get(PLAN)
    assert dt_util.parse_datetime(state.state) == start
    assert state.attributes["target_soc"] == 80 and dt_util.parse_datetime(state.attributes["end_time"]) == end
    assert hass.states.get(MAIN).attributes["scheduled_start"]["target_soc"] == 80
    # estimations pour un pilote : énergie de 40 à 80 %, durée inconnue tant que la puissance ne l'est pas
    assert state.attributes["energy_kwh"] > 0 and state.attributes["duration_min"] is None
    tracker.charge_power = 2000
    tracker._notify()
    state = hass.states.get(PLAN)
    assert state.attributes["power_w"] == 2000
    assert state.attributes["duration_min"] == round(state.attributes["energy_kwh"] * 30)
    assert tracker.target_soc is None and tracker.stop_at is None  # rien n'est appliqué avant l'heure
    await later(hass, hours=1)
    assert not on
    await later(hass, hours=2, seconds=5)
    assert len(on) == 1
    assert tracker.target_soc == 80 and tracker.stop_at == dt_util.as_utc(end)
    assert events[-1].data["started"] is True and events[-1].data["reason"] is None
    assert hass.states.get(PLAN).state == "unknown" and tracker.plan is None


async def test_fin_le_lendemain(hass):
    """Fin à une heure « avant » le début : c'est le lendemain."""
    tracker = await setup(hass, {**OLD, **CAR})
    start = in_two_hours()
    end = start - timedelta(minutes=30)
    await call(hass, "start_charge", start_time=start.isoformat(), end_time=end.strftime("%H:%M"))
    assert tracker.plan_end == dt_util.as_utc(end + timedelta(days=1))
    assert tracker.plan["target"] is None  # 100 % : la voiture finit d'elle-même


async def test_programmation_annulee(hass):
    tracker = await setup(hass, {**OLD, **CAR})
    on = async_mock_service(hass, "switch", "turn_on")
    await call(hass, "start_charge", target_soc=80, start_time=in_two_hours().isoformat())
    assert tracker.plan
    await call(hass, "cancel_scheduled_start")
    await later(hass, hours=3)
    assert not on and tracker.plan is None and hass.states.get(PLAN).state == "unknown"


async def test_demarrage_immediat_remplace(hass):
    tracker = await setup(hass, {**OLD, **CAR})
    on = async_mock_service(hass, "switch", "turn_on")
    await call(hass, "start_charge", target_soc=80, start_time=in_two_hours().isoformat())
    await call(hass, "start_charge", target_soc=70)
    assert len(on) == 1 and tracker.plan is None and tracker.target_soc == 70
    await later(hass, hours=3)
    assert len(on) == 1


async def test_programmation_refusee(hass):
    """Mêmes contrôles qu'un démarrage immédiat ; rien n'est programmé."""
    tracker = await setup(hass, {**OLD, **CAR})
    start = in_two_hours().isoformat()
    with pytest.raises(ServiceValidationError):
        await call(hass, "start_charge", target_soc=30, start_time=start)
    with pytest.raises(ServiceValidationError):
        await call(hass, "start_charge", start_time=start, require_plugged=True)
    with pytest.raises(ServiceValidationError):
        await call(hass, "start_charge", start_time=(dt_util.now() + timedelta(days=9)).isoformat())
    assert tracker.plan is None


async def test_programmation_apres_redemarrage(hass):
    tracker = await setup(hass, {**OLD, **CAR})
    on = async_mock_service(hass, "switch", "turn_on")
    start = in_two_hours()
    await call(hass, "start_charge", target_soc=80, start_time=start.isoformat(), end_time="23:59")
    entry_id = tracker.entry.entry_id
    assert await hass.config_entries.async_reload(entry_id)
    await hass.async_block_till_done()
    tracker = hass.config_entries.async_get_entry(entry_id).runtime_data
    assert tracker.plan_start == dt_util.as_utc(start) and tracker.plan["target"] == 80
    assert dt_util.parse_datetime(hass.states.get(PLAN).state) == start
    await later(hass, hours=2, seconds=5)
    assert len(on) == 1 and tracker.target_soc == 80


async def test_depart_manque(hass):
    """Home Assistant arrêté à l'heure du début : démarrage au retour, sauf si la fin est passée."""
    tracker = await setup(hass, {**OLD, **CAR})
    on = async_mock_service(hass, "switch", "turn_on")
    events = async_capture_events(hass, "ev_charge_tracker_scheduled_start")
    now = dt_util.utcnow()
    tracker.plan = {"start": (now - timedelta(minutes=40)).isoformat(), "target": 80,
                    "end": (now + timedelta(hours=4)).isoformat(), "require_plugged": False}
    tracker._arm_plan()
    await hass.async_block_till_done()
    assert len(on) == 1 and tracker.target_soc == 80 and events[-1].data["started"]
    tracker.plan = {"start": (now - timedelta(hours=8)).isoformat(), "target": 80,
                    "end": (now - timedelta(hours=1)).isoformat(), "require_plugged": False}
    tracker._arm_plan()
    await hass.async_block_till_done()
    assert len(on) == 1 and tracker.plan is None
    assert events[-1].data == {**events[-1].data, "started": False, "reason": "end_passed"}


async def test_voiture_partie_avant_le_debut(hass):
    """Branchement exigé : la voiture a roulé, la charge ne part pas et on est prévenu."""
    tracker = await setup(hass, {**OLD, **CAR, "notify_targets": ["notify.persistent_notification"]})
    panel = async_mock_service(hass, "notify", "persistent_notification")
    on = async_mock_service(hass, "switch", "turn_on")
    events = async_capture_events(hass, "ev_charge_tracker_scheduled_start")
    await call(hass, "set_plugged", plugged=True)
    await call(hass, "start_charge", target_soc=80, start_time=in_two_hours().isoformat(), require_plugged=True)
    await put(hass, ODO, 1012, "km")
    assert not tracker.plugged
    await later(hass, hours=2, seconds=5)
    assert not on and tracker.plan is None
    assert events[-1].data["reason"] == "not_plugged"
    assert "no longer confirmed" in panel[-1].data["message"]


async def test_prise_allumee_a_la_main(hass):
    """Pendant l'attente, allumer la prise démarre la charge programmée plus tôt, avec ses limites."""
    tracker = await setup(hass, {**OLD, **CAR})
    on = async_mock_service(hass, "switch", "turn_on")
    async_mock_service(hass, "switch", "turn_off")
    start = in_two_hours()
    await call(hass, "start_charge", target_soc=80, start_time=start.isoformat(),
               end_time=(start + timedelta(hours=1)).strftime("%H:%M"))
    await put(hass, SW, "on")
    assert tracker.plan is None and tracker.target_soc == 80 and tracker.stop_at
    await later(hass, hours=2, seconds=5)
    assert not on


async def test_prise_indisponible_au_depart(hass):
    """La prise ne répond pas : nouvel essai chaque minute."""
    tracker = await setup(hass, {**OLD, **CAR})
    on = async_mock_service(hass, "switch", "turn_on")
    events = async_capture_events(hass, "ev_charge_tracker_scheduled_start")
    await call(hass, "start_charge", target_soc=80, start_time=in_two_hours().isoformat())
    await put(hass, SW, "unavailable")
    await later(hass, hours=2, seconds=5)
    assert not on and tracker.plan and not events
    await put(hass, SW, "off")
    await later(hass, hours=2, seconds=70)
    assert len(on) == 1 and tracker.plan is None and events[-1].data["started"]


async def test_prise_en_erreur_au_depart(hass):
    """La prise répond par une erreur : nouvel essai chaque minute, puis la charge démarre."""
    tracker = await setup(hass, {**OLD, **CAR})
    calls = []

    async def turn_on(call):
        calls.append(call)
        if len(calls) < 3:
            raise HomeAssistantError("prise injoignable")

    hass.services.async_register("switch", "turn_on", turn_on)
    start = in_two_hours()
    await call(hass, "start_charge", target_soc=80, start_time=start.isoformat())
    await later(hass, hours=2, seconds=5)
    assert len(calls) == 1 and tracker.plan and tracker.target_soc is None
    assert hass.states.get(PLAN).state != "unknown"  # toujours programmée
    for n in (2, 3):
        await later(hass, hours=2, minutes=2 * n)
        assert len(calls) == n
    assert tracker.plan is None and tracker.target_soc == 80


async def test_prise_toujours_en_erreur(hass):
    """Au bout de 30 minutes, la programmation est abandonnée et le dit."""
    tracker = await setup(hass, {**OLD, **CAR})

    async def turn_on(call):
        raise HomeAssistantError("prise injoignable")

    hass.services.async_register("switch", "turn_on", turn_on)
    events = async_capture_events(hass, "ev_charge_tracker_scheduled_start")
    await call(hass, "start_charge", target_soc=80, start_time=in_two_hours().isoformat())
    await later(hass, hours=2, seconds=5)
    assert tracker.plan and not events
    until = tracker._plan_retry_until
    await later(hass, hours=2, minutes=4)
    assert tracker._plan_retry_until == until  # la limite n'est pas repoussée à chaque essai
    tracker._plan_retry_until = dt_util.utcnow()
    await later(hass, hours=2, minutes=8)
    assert tracker.plan is None and events[-1].data["reason"] == "switch_error"


async def test_heures_creuses_reglees(hass):
    await setup(hass, {**OLD, "offpeak_start": "23:00:00", "offpeak_end": "06:00:00", "offpeak_weekend": True})
    nxt = dt_util.parse_datetime(hass.states.get(MAIN).attributes["next_offpeak"])
    assert nxt is not None and nxt - dt_util.now() <= timedelta(days=1)
    assert hass.states.get(MAIN).attributes["scheduled_start"] is None


def fake_tariff(hass, hours, calls, broken=None):
    """Faux service de prévisions : une plage creuse de 8 h qui commence dans « hours » heures."""
    async def previsions(call):
        calls.append(dict(call.data))
        if broken and broken[0]:
            raise HomeAssistantError("contrat en cours de chargement")
        now = dt_util.now()
        start = (now + timedelta(hours=hours[0])).replace(minute=0, second=0, microsecond=0)
        cut = [(now, start, False), (start, start + timedelta(hours=8), True)] if start > now else [
            (now, start + timedelta(hours=8), True)]
        if hours[0] == 99:
            cut = [(now, now + timedelta(hours=72), False)]
        return {"segments": [{"debut": a.isoformat(), "fin": b.isoformat(), "heures_creuses": c} for a, b, c in cut]}

    hass.services.async_register("tarifs_electricite", "previsions", previsions, supports_response=SupportsResponse.ONLY)


async def test_heures_creuses_lues_dans_tarifs(hass):
    """Sans aucun réglage : les heures viennent du contrat du capteur de prix choisi."""
    calls, hours = [], [3]
    fake_tariff(hass, hours, calls)
    contract = MockConfigEntry(domain="tarifs_electricite")
    contract.add_to_hass(hass)
    price = er.async_get(hass).async_get_or_create(
        "sensor", "tarifs_electricite", "prix", suggested_object_id="tarif_prix", config_entry=contract)
    tracker = await setup(hass, {**OLD, "price_entity": price.entity_id})
    attrs = hass.states.get(MAIN).attributes
    expected = (dt_util.now() + timedelta(hours=3)).replace(minute=0, second=0, microsecond=0)
    assert dt_util.parse_datetime(attrs["next_offpeak"]) == expected and attrs["offpeak_source"] == "tariff"
    assert calls[0] == {"heures": 72, "config_entry_id": contract.entry_id}
    # pas de relecture à chaque mesure, mais une au changement de prix
    n = len(calls)
    await put(hass, P, 1, "W")
    assert len(calls) == n
    hours[0] = 5
    await put(hass, price.entity_id, 0.3)
    assert len(calls) == n + 1
    assert tracker.next_offpeak == expected + timedelta(hours=2)
    # plage en cours : la valeur ne bouge pas d'une lecture à l'autre
    hours[0] = -1
    await put(hass, price.entity_id, 0.1)
    first = tracker.next_offpeak
    await put(hass, price.entity_id, 0.2)
    assert tracker.next_offpeak == first <= dt_util.now()


async def test_tarifs_passe_avant_les_reglages(hass):
    calls, hours, broken = [], [3], [False]
    fake_tariff(hass, hours, calls, broken)
    manual = {"offpeak_start": "23:00:00", "offpeak_end": "06:00:00"}
    tracker = await setup(hass, {**OLD, **manual})
    assert tracker.offpeak_source == "tariff" and calls[0] == {"heures": 72}
    known = tracker.next_offpeak
    # Tarifs ne répond plus : les plages déjà lues restent valables
    broken[0] = True
    await put(hass, "sensor.prix", 0.3)
    assert tracker.next_offpeak == known and tracker.offpeak_source == "tariff"
    # contrat sans heures creuses : les réglages saisis servent
    broken[0], hours[0] = False, 99
    await put(hass, "sensor.prix", 0.4)
    assert tracker.offpeak_source == "settings" and tracker.next_offpeak


async def test_tarifs_charge_apres_le_suivi(hass):
    """Au démarrage de Home Assistant, Tarifs peut arriver après : lu à la mesure suivante."""
    tracker = await setup(hass, OLD)
    assert tracker.next_offpeak is None and tracker.offpeak_source is None
    calls = []
    fake_tariff(hass, [3], calls)
    await later(hass, seconds=65)
    assert calls and hass.states.get(MAIN).attributes["offpeak_source"] == "tariff"
