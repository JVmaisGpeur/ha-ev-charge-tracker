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


async def test_batterie_12_v(hass):
    """La date reste celle du relevé : ni le retour du boîtier ni un redémarrage ne la rajeunissent."""
    aux = ["sensor.auto_12v_trajet", "sensor.auto_12v_charge"]
    tracker = await setup(hass, {**OLD, **CAR, "vehicle_aux_battery": aux})
    level = "sensor.exemple_niveau_batterie"
    read = lambda: hass.states.get(level).attributes["aux_battery"]  # noqa: E731
    assert read() == [{"entity": e, "v": None, "t": None} for e in aux]
    await put(hass, aux[0], 0, "V")  # valeur de remplissage au réveil
    assert read()[0]["v"] is None
    await put(hass, aux[0], 12.5, "V")
    first = read()[0]
    assert first["v"] == 12.5 and first["t"] and read()[1]["v"] is None
    # Le boîtier disparaît puis renvoie la même valeur : même relevé
    for gone in ("unavailable", "unknown"):
        await put(hass, aux[0], gone)
        await put(hass, aux[0], 12.5, "V")
        assert read()[0] == first
    # Nouveau relevé identique, sans disparition entre les deux : la date avance
    await put(hass, aux[0], 12500, "mV")
    second = read()[0]
    assert second["v"] == 12.5 and second["t"] > first["t"]
    # Redémarrage : même valeur, même date ; puis une autre valeur
    saved = tracker._data()
    entry = tracker.entry
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    tracker = entry.runtime_data
    tracker._load(saved)
    tracker._aux_seen.clear()
    tracker._sample()
    assert tracker.detail("aux_battery")[0] == second
    await put(hass, aux[0], 12.4, "V")
    assert read()[0]["v"] == 12.4 and read()[0]["t"] > second["t"]
    # Réglage retiré : le relevé est effacé
    hass.config_entries.async_update_entry(entry, data={k: v for k, v in entry.data.items() if k != "vehicle_aux_battery"})
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    tracker = entry.runtime_data
    tracker._load(saved)
    assert not tracker.details and read() == []


async def test_mise_a_jour_depuis_1_8(hass):
    """Mémoire de la 1.8 : pas de batterie 12 V, donc pas de ligne sur la carte ; le reste est gardé."""
    tracker = await setup(hass, {**OLD, **CAR, "vehicle_cells": CELLS[:1]})
    await put(hass, CELLS[0], 3.7, "V")
    tracker._load(tracker._data())
    attrs = hass.states.get("sensor.exemple_niveau_batterie").attributes
    assert attrs["aux_battery"] == [] and attrs["cells"][0]["v"] == 3.7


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


# ----------------------------------------------------------------------
# Arrêt en douceur et puissance (1.7.0)
# ----------------------------------------------------------------------
STOP, LIMIT, SAYS = "button.auto_arret", "number.auto_puissance", "binary_sensor.auto_charge"
SOFT = {**OLD, **CAR, "vehicle_stop": STOP, "vehicle_charging": SAYS}
POWER = {**OLD, **CAR, "vehicle_limit": LIMIT}


async def put_limit(hass, value, **attrs):
    hass.states.async_set(
        LIMIT, str(value), {"min": 500, "max": 2000, "step": 500, "unit_of_measurement": "W", **attrs}, force_update=True)
    await hass.async_block_till_done()


async def soft(hass, data=None):
    """Voiture en charge, avec un bouton d'arrêt."""
    hass.states.async_set(STOP, "unknown")
    hass.states.async_set(SAYS, "on")
    tracker = await setup(hass, data or SOFT)
    await begin(hass, tracker)
    return tracker, async_mock_service(hass, "button", "press"), async_mock_service(hass, "switch", "turn_off")


def main(hass):
    return hass.states.get(MAIN).attributes


async def test_arret_en_douceur_au_niveau(hass):
    """La voiture s'arrête d'abord ; la prise n'est coupée qu'une fois la fin confirmée."""
    tracker, press, off = await soft(hass)
    reached = async_capture_events(hass, "ev_charge_tracker_target_reached")
    await call(hass, "set_target_soc", target_soc=80)
    await put(hass, SOC, 80.2, "%")
    assert len(press) == 1 and press[0].data["entity_id"] == STOP
    assert not off and main(hass)["stopping"] == "target"
    await put(hass, P, 15, "W")
    await later(hass, seconds=6)
    assert not off  # la voiture se dit encore en charge
    await put(hass, SAYS, "off")
    await put(hass, P, 1900, "W")  # reprise avant la fin du délai : on attend encore
    await put(hass, P, "unavailable")
    await later(hass, seconds=6)
    assert not off  # une prise muette ne prouve rien
    await put(hass, P, 15, "W")
    await later(hass, seconds=6)
    assert len(off) == 1 and len(press) == 1
    assert reached[0].data["target"] == 80 and reached[0].data["car_stopped"] is True
    assert main(hass)["stopping"] is None and main(hass)["last_stop"]["result"] == "car"


async def test_voiture_qui_n_obeit_pas(hass, caplog):
    tracker, press, off = await soft(hass)
    await call(hass, "stop_charge")
    await later(hass, seconds=20)
    assert press and not off
    await later(hass, seconds=31)
    assert len(off) == 1 and tracker.last_stop["result"] == "timeout"
    assert "n'a pas confirmé" in caplog.text


async def test_second_appui_coupe_tout_de_suite(hass):
    tracker, press, off = await soft(hass)
    await call(hass, "stop_charge")
    with pytest.raises(ServiceValidationError):
        await call(hass, "start_charge")
    assert not off
    await call(hass, "stop_charge")
    assert len(off) == 1 and len(press) == 1 and tracker.last_stop["result"] == "forced"


async def test_arret_sans_reponse_du_bouton(hass):
    """Sans bouton, boîtier endormi ou bouton en erreur : la prise est coupée comme avant."""
    tracker, press, off = await soft(hass)
    hass.states.async_set(STOP, "unavailable")
    await call(hass, "stop_charge")
    assert len(off) == 1 and not press and tracker.last_stop["result"] == "direct"
    hass.states.async_set(STOP, "unknown")

    async def refuse(_call):
        raise HomeAssistantError("refus")

    hass.services.async_register("button", "press", refuse)
    await call(hass, "stop_charge")
    assert len(off) == 2 and tracker.last_stop["result"] == "refused"


async def test_prise_qui_ne_se_coupe_pas(hass):
    """La coupure est réessayée jusqu'à ce que la prise obéisse."""
    tracker, _press, _off = await soft(hass)
    tries = []

    async def refuse(call_):
        tries.append(call_)
        if len(tries) == 1:
            raise HomeAssistantError("refus")

    hass.services.async_register("switch", "turn_off", refuse)
    await call(hass, "stop_charge")
    await later(hass, seconds=31)
    assert len(tries) == 1 and tracker.stopping
    await later(hass, seconds=62)
    assert len(tries) == 2 and tracker.stopping is None


async def test_coupee_a_la_main_pendant_l_attente(hass):
    tracker, _press, off = await soft(hass)
    await call(hass, "stop_charge")
    await put(hass, SW, "off")
    assert tracker.stopping is None and tracker.last_stop["result"] == "manual"
    await later(hass, seconds=40)
    assert not off


async def test_heure_de_fin_en_douceur(hass):
    tracker, press, off = await soft(hass)
    ended = async_capture_events(hass, "ev_charge_tracker_end_time_reached")
    tracker.set_stop(dt_util.utcnow() + timedelta(seconds=10))
    await later(hass, seconds=11)
    assert press and not off and not ended
    await put(hass, SAYS, "off")
    await put(hass, P, 0, "W")
    await later(hass, seconds=17)
    assert len(off) == 1 and ended[0].data["end_time"] and ended[0].data["car_stopped"] is True


async def test_programmation_pendant_une_charge(hass):
    """La charge en cours s'arrête en douceur, et le départ attend que la prise soit coupée."""
    tracker, press, off = await soft(hass)
    on = async_mock_service(hass, "switch", "turn_on")
    await call(hass, "start_charge", target_soc=80, start_time=in_two_hours().isoformat())
    await hass.async_block_till_done()
    assert press and not off and tracker.plan
    await tracker._async_run_plan()  # l'heure arrive avant la fin de l'arrêt
    assert tracker.plan and not on
    await put(hass, SAYS, "off")
    await put(hass, P, 0, "W")
    await later(hass, seconds=6)
    assert len(off) == 1


async def test_arret_repris_apres_redemarrage(hass):
    tracker, _press, off = await soft(hass)
    await call(hass, "stop_charge")
    entry = tracker.entry
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    tracker = entry.runtime_data
    assert tracker.stopping["reason"] == "user" and not off
    await later(hass, seconds=31)
    assert len(off) == 1
    # Un arrêt oublié depuis longtemps ne coupe pas la charge suivante
    tracker.stopping = {"reason": "user", "since": (dt_util.utcnow() - timedelta(hours=5)).isoformat()}
    tracker._control_start()
    assert tracker.stopping is None


async def test_fin_naturelle(hass):
    """Finie d'elle-même : coupée si un niveau était voulu, laissée allumée après une charge complète."""
    tracker = await setup(hass, {**OLD, **CAR})
    off = async_mock_service(hass, "switch", "turn_off")
    for target, cut in ((80, 1), (100, 0)):
        off.clear()
        await begin(hass, tracker)
        await call(hass, "set_target_soc", target_soc=target)
        await put(hass, P, 5, "W")
        tracker._cancel_pending()
        tracker._confirm_off(dt_util.utcnow())
        await hass.async_block_till_done()
        assert len(off) == cut, target


async def test_choix_de_la_puissance():
    from custom_components.ev_charge_tracker import control

    limits = [0, 2000, 500]
    assert control.settings(limits) == [500, 1000, 1500, 2000]
    assert len(control.settings([1, 7400, 1])) <= 102
    learned = {"1000": 1100.0}
    assert control.plug_watts(1000, learned) == 1100 and control.plug_watts(2000, learned) == 2200
    assert control.choose(1650, limits, learned) == 1500
    assert control.choose(1600, limits, learned) == 1000
    assert control.choose(300, limits, learned) is None
    assert control.choose(9000, limits, {}) == 2000


async def test_puissance_a_la_prise(hass):
    """Réglée au départ, apprise pendant la charge, remise comme avant à la fin."""
    await put_limit(hass, 2000)
    tracker = await setup(hass, POWER)
    assert main(hass)["charge_powers"] == [500, 1000, 1500, 2000]
    on = async_mock_service(hass, "switch", "turn_on")
    sets = async_mock_service(hass, "number", "set_value")
    with pytest.raises(ServiceValidationError):
        await call(hass, "start_charge", power=300)
    assert not on
    await call(hass, "start_charge", target_soc=80, power=1200)
    assert on and not sets  # rien avant que la prise soit allumée
    await begin(hass, tracker)
    assert sets[-1].data == {"entity_id": LIMIT, "value": 1000} and main(hass)["power_limit"] == 1200
    await put_limit(hass, 1000)
    # Une fois stable, la prise mesure 1 100 W pour un réglage de 1 000 W
    tracker._limit_at = dt_util.utcnow() - timedelta(seconds=60)
    await put(hass, P, 1100, "W")
    assert tracker.limit_map == {"1000": 1100} and main(hass)["power_followed"] is True
    assert main(hass)["charge_powers"] == [550, 1100, 1650, 2200]
    # La voiture ne suit pas : signalé, et rien n'est appris de faux
    tracker._limit_learned = None
    await put(hass, P, 2050, "W")
    assert main(hass)["power_followed"] is False and tracker.limit_map == {"1000": 1100}
    await finish(hass, tracker)
    assert sets[-1].data["value"] == 2000 and tracker.power_wish is None
    await put_limit(hass, 2000)
    assert tracker.limit_before is None


async def test_puissance_en_cours_de_charge(hass):
    """En kW, boîtier endormi au début, puis limite retirée."""
    await put_limit(hass, "unavailable", min=0.5, max=2, step=0.5, unit_of_measurement="kW")
    tracker = await setup(hass, POWER)
    await begin(hass, tracker)
    sets = async_mock_service(hass, "number", "set_value")
    await call(hass, "set_charge_power", power=1600)
    assert not sets and tracker.power_wish == 1600
    await put_limit(hass, 2, min=0.5, max=2, step=0.5, unit_of_measurement="kW")
    assert sets[-1].data["value"] == 1.5
    await put_limit(hass, 1.5, min=0.5, max=2, step=0.5, unit_of_measurement="kW")
    tracker._limit_tried = None
    await call(hass, "set_charge_power")
    assert sets[-1].data["value"] == 2 and tracker.power_wish is None


async def test_reglage_garde_par_la_voiture(hass):
    """La voiture garde un plafond plus bas : quelques essais, puis on n'insiste pas."""
    await put_limit(hass, 1000)
    tracker = await setup(hass, POWER)
    await begin(hass, tracker)
    sets = async_mock_service(hass, "number", "set_value")
    await call(hass, "set_charge_power", power=2000)
    for _ in range(6):
        tracker._limit_tried = None
        await put_limit(hass, 1000)
    assert len(sets) == 3
    await finish(hass, tracker)
    assert tracker.limit_before is None


async def test_puissance_refusee_sans_reglage(hass):
    tracker = await setup(hass, {**OLD, **CAR})
    assert main(hass)["charge_powers"] == [] and main(hass)["car_stop"] is False
    with pytest.raises(ServiceValidationError):
        await call(hass, "set_charge_power", power=1000)
    await call(hass, "set_charge_power")
    assert tracker.power_wish is None


async def test_puissance_programmee(hass):
    """La durée estimée suit la puissance choisie ; elle est appliquée au départ."""
    await put_limit(hass, 2000)
    tracker = await setup(hass, POWER)
    tracker.charge_power = 2000
    on = async_mock_service(hass, "switch", "turn_on")
    await call(hass, "start_charge", target_soc=80, power=1000, start_time=in_two_hours().isoformat())
    plan = hass.states.get(PLAN).attributes
    assert plan["power_w"] == 1000 and plan["duration_min"] == round(plan["energy_kwh"] * 60)
    assert main(hass)["scheduled_start"]["power"] == 1000 and tracker.power_wish is None
    await later(hass, hours=2, seconds=5)
    assert on and tracker.power_wish == 1000


async def test_nettoyage_puissance(hass, hass_storage):
    """Réglage retiré : l'écart appris est oublié. Intégration supprimée : la voiture retrouve son réglage."""
    await put_limit(hass, 1000)
    tracker = await setup(hass, POWER)
    entry = tracker.entry
    tracker.limit_map, tracker.limit_before = {"1000": 1100}, 2000
    tracker.power_wish, tracker.limit_setting = 1200, 1000
    await put(hass, SW, "on")
    sets = async_mock_service(hass, "number", "set_value")
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.runtime_data.limit_map == {"1000": 1100}
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert sets[-1].data["value"] == 2000
    assert f"ev_charge_tracker.{entry.entry_id}" not in hass_storage


async def test_reglage_de_puissance_retire(hass):
    await put_limit(hass, 2000)
    tracker = await setup(hass, POWER)
    entry = tracker.entry
    tracker.limit_map = {"1000": 1100}
    hass.config_entries.async_update_entry(entry, data={**OLD, **CAR})
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.runtime_data.limit_map == {} and main(hass)["charge_powers"] == []


async def test_mise_a_jour_depuis_1_6(hass):
    """Mémoire de la 1.6, sans les nouveaux réglages : la prise est coupée comme avant."""
    tracker = await setup(hass, {**OLD, **CAR})
    saved = tracker._data()
    saved.pop("control")
    tracker._load(saved)
    off = async_mock_service(hass, "switch", "turn_off")
    await begin(hass, tracker)
    await call(hass, "stop_charge")
    assert len(off) == 1 and tracker.stopping is None


async def test_arret_hors_de_la_maison(hass):
    """Réglages gardés par la voiture : donnés à la carte, jamais modifiés par une charge à la maison."""
    away = {"vehicle_away_level": "number.auto_arret", "vehicle_away_mode": "select.auto_arret_auto"}
    hass.states.async_set("number.auto_arret", "80", {"min": 50, "max": 100, "step": 1})
    hass.states.async_set("select.auto_arret_auto", "Ailleurs")
    sets = async_mock_service(hass, "number", "set_value")
    async_mock_service(hass, "switch", "turn_on")
    async_mock_service(hass, "switch", "turn_off")
    tracker = await setup(hass, {**OLD, **CAR, **away})
    assert main(hass)["away_level_entity"] == "number.auto_arret"
    assert main(hass)["away_mode_entity"] == "select.auto_arret_auto"
    await call(hass, "start_charge", target_soc=90)
    await begin(hass, tracker)
    await call(hass, "set_target_soc", target_soc=70)
    await finish(hass, tracker)
    assert not sets and tracker.target_soc is None


async def test_mise_a_jour_depuis_1_7(hass):
    """Sans les nouveaux réglages, rien n'apparaît ; on peut les choisir, puis les retirer."""
    tracker = await setup(hass, {**OLD, **CAR})
    entry = tracker.entry
    assert main(hass)["away_level_entity"] is None and main(hass)["away_mode_entity"] is None
    flat = {k: v for k, v in OLD.items() if k not in ("name", "threshold", "delay_on", "delay_off")}
    adv = {k: OLD[k] for k in ("threshold", "delay_on", "delay_off")}
    for vehicle, wanted in (
        ({"vehicle_soc": SOC, "vehicle_away_level": "number.auto_arret", "vehicle_away_mode": "switch.auto_arret"},
         "number.auto_arret"),
        ({"vehicle_soc": SOC}, None),
    ):
        r = await hass.config_entries.options.async_init(entry.entry_id)
        voluptuous_serialize.convert(r["data_schema"], custom_serializer=cv.custom_serializer)
        r = await hass.config_entries.options.async_configure(
            r["flow_id"], {**flat, "vehicle": vehicle, "notifications": {}, "advanced": adv})
        assert r["type"] is FlowResultType.CREATE_ENTRY, r
        await hass.async_block_till_done()
        assert main(hass)["away_level_entity"] == wanted


CAPA = "sensor.exemple_capacite_mesuree"


async def full_charge(hass, tracker, freezer, until=100):
    """2 kW dans la batterie, par pas d'une minute ; batterie d'exemple de 8,8 kWh."""
    await put(hass, VOLT, 50, "V")
    await begin(hass, tracker)
    await put(hass, AMP, 40, "A")
    level = float(hass.states.get(SOC).state)
    while level < until:
        freezer.tick(60)
        level = min(level + 2000 / 60 / 8800 * 100, until)
        await put(hass, SOC, round(level, 3), "%")
    await put(hass, AMP, 0, "A")
    await finish(hass, tracker)


async def test_capacite_mesuree(hass, freezer):
    tracker = await setup(hass, {**OLD, **CAR})
    assert hass.states.get(CAPA).state == "unknown"
    freezer.tick(60)  # horloge figée : sans cela, ce relevé aurait la même heure que le premier
    await put(hass, SOC, 30, "%")
    await full_charge(hass, tracker, freezer)
    state = hass.states.get(CAPA)
    assert float(state.state) == pytest.approx(8.8, rel=0.01)
    assert state.attributes["measures"] == 1 and state.attributes["first_estimate"]
    assert state.attributes["percent_of_new"] == pytest.approx(100, abs=1)
    assert state.attributes["device_class"] == "energy_storage"


async def test_capacite_en_deux_fois_avec_redemarrage(hass, freezer):
    tracker = await setup(hass, {**OLD, **CAR})
    entry = tracker.entry
    freezer.tick(60)  # horloge figée : sans cela, ce relevé aurait la même heure que le premier
    await put(hass, SOC, 30, "%")
    await full_charge(hass, tracker, freezer, 60)
    assert hass.states.get(CAPA).attributes["running_from"] == 30
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    freezer.tick(3600)
    await full_charge(hass, entry.runtime_data, freezer)
    assert float(hass.states.get(CAPA).state) == pytest.approx(8.8, rel=0.02)


async def test_capacite_nettoyee(hass, freezer, hass_storage):
    """Capteur de courant retiré : le capteur et ses mesures partent. Intégration supprimée : tout part."""
    tracker = await setup(hass, {**OLD, **CAR})
    entry = tracker.entry
    freezer.tick(60)  # horloge figée : sans cela, ce relevé aurait la même heure que le premier
    await put(hass, SOC, 30, "%")
    await full_charge(hass, tracker, freezer)
    data = {k: v for k, v in entry.data.items() if k != "vehicle_current"}
    hass.config_entries.async_update_entry(entry, data=data)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(CAPA) is None and er.async_get(hass).async_get(CAPA) is None
    assert not entry.runtime_data._data()["vehicle"]["capacity"]["list"]
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert f"ev_charge_tracker.{entry.entry_id}" not in hass_storage


async def test_mise_a_jour_depuis_1_9(hass):
    """Mémoire de la 1.9 : rien n'est perdu, et la 12 V garde son nom tant que la case n'est pas cochée."""
    tracker = await setup(hass, {**OLD, **CAR, "vehicle_aux_battery": ["sensor.auto_12v"]})
    entry = tracker.entry
    await put(hass, "sensor.auto_12v", 14.4, "V")
    tracker.full_total = 4
    saved = tracker._data()
    saved["vehicle"].pop("capacity")
    tracker._load(saved)
    assert tracker.full_total == 4 and tracker.meter.value is None
    level = "sensor.exemple_niveau_batterie"
    assert hass.states.get(level).attributes["aux_charging"] is False
    hass.config_entries.async_update_entry(entry, data={**entry.data, "vehicle_aux_charging": True})
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    attrs = hass.states.get(level).attributes
    assert attrs["aux_charging"] is True and attrs["aux_battery"][0]["v"] == 14.4
