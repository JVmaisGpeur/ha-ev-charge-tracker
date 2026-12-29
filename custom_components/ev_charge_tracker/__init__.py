"""Suivi de recharge VE : sessions, répartition des sources, coût et économie."""

from __future__ import annotations

import contextlib
from datetime import datetime, time, timedelta
from pathlib import Path

import voluptuous as vol

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, entity_registry as er
from homeassistant.helpers.typing import ConfigType
from homeassistant.util import dt as dt_util

from .const import (
    ATTR_END_TIME,
    ATTR_PLUGGED,
    ATTR_POWER,
    ATTR_REQUIRE_PLUGGED,
    ATTR_START_TIME,
    ATTR_TARGET,
    CARD_FILENAME,
    CONF_PLUG_SWITCH,
    DOMAIN,
    SERVICE_CANCEL_END_TIME,
    SERVICE_CANCEL_START,
    SERVICE_CANCEL_TARGET,
    SERVICE_SET_PLUGGED,
    SERVICE_SET_POWER,
    SERVICE_SET_TARGET,
    SERVICE_START_CHARGE,
    SERVICE_STOP_CHARGE,
    SERVICE_SET_END_TIME,
    STATIC_URL,
    VERSION,
)
from . import schedule
from .tracker import ChargeTracker

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type EvChargeConfigEntry = ConfigEntry[ChargeTracker]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Sert la carte et l'image, et charge la carte dans tous les tableaux de bord."""
    www = Path(__file__).parent / "www"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(STATIC_URL, str(www), cache_headers=False)]
    )
    add_extra_js_url(hass, f"{STATIC_URL}/{CARD_FILENAME}?v={VERSION}")
    _async_register_services(hass)
    return True


def _tracker_for(hass: HomeAssistant, entity_id: str, need_switch: bool = True) -> ChargeTracker:
    """Retrouve le véhicule à partir de l'une de ses entités."""
    entry_id = None
    if (reg_entry := er.async_get(hass).async_get(entity_id)) is not None:
        entry_id = reg_entry.config_entry_id
    entry = hass.config_entries.async_get_entry(entry_id) if entry_id else None
    if entry is None or entry.domain != DOMAIN or not hasattr(entry, "runtime_data"):
        raise ServiceValidationError(f"{entity_id} n'appartient pas à un véhicule « Suivi de recharge VE » chargé")
    tracker: ChargeTracker = entry.runtime_data
    if need_switch and not tracker.has_switch:
        raise ServiceValidationError(
            f"Aucun interrupteur de prise n'est configuré pour {tracker.display_name}"
        )
    return tracker


def _next(when: time) -> datetime:
    """Prochaine occurrence de l'heure (aujourd'hui, sinon demain)."""
    now = dt_util.now()
    target = now.replace(hour=when.hour, minute=when.minute, second=when.second, microsecond=0)
    return target if target > now else target + timedelta(days=1)


def _check_target(tracker: ChargeTracker, target: float) -> None:
    if target >= 100:
        return
    if not tracker.has_soc:
        raise ServiceValidationError(
            f"Aucun capteur de niveau de batterie n'est configuré pour {tracker.display_name}"
        )
    if tracker.soc is not None and tracker.soc >= target:
        raise ServiceValidationError(
            f"{tracker.display_name} est déjà à {tracker.soc:.0f} % (niveau voulu : {target:.0f} %)"
        )


def _check_power(tracker: ChargeTracker, power: float | None) -> None:
    if power is None:
        return
    if not tracker.has_limit:
        raise ServiceValidationError(
            f"Aucune limite de puissance n'est configurée pour {tracker.display_name}"
        )
    if tracker.power_too_low(power):
        raise ServiceValidationError(
            f"{tracker.display_name} ne peut pas charger à moins de {tracker.charge_powers[0]} W à la prise"
        )


def _async_register_services(hass: HomeAssistant) -> None:
    async def _set_end_time(call: ServiceCall) -> None:
        tracker = _tracker_for(hass, call.data[ATTR_ENTITY_ID])
        tracker.set_stop(_next(call.data[ATTR_END_TIME]))

    async def _cancel_end_time(call: ServiceCall) -> None:
        _tracker_for(hass, call.data[ATTR_ENTITY_ID]).cancel_stop()

    async def _set_target(call: ServiceCall) -> None:
        tracker = _tracker_for(hass, call.data[ATTR_ENTITY_ID])
        _check_target(tracker, call.data[ATTR_TARGET])
        tracker.set_target(call.data[ATTR_TARGET])

    async def _cancel_target(call: ServiceCall) -> None:
        _tracker_for(hass, call.data[ATTR_ENTITY_ID]).clear_target()

    async def _cancel_start(call: ServiceCall) -> None:
        _tracker_for(hass, call.data[ATTR_ENTITY_ID]).cancel_start()

    async def _set_plugged(call: ServiceCall) -> None:
        _tracker_for(hass, call.data[ATTR_ENTITY_ID], False).set_plugged(call.data[ATTR_PLUGGED])

    async def _stop_charge(call: ServiceCall) -> None:
        await _tracker_for(hass, call.data[ATTR_ENTITY_ID]).async_stop_charge("user")

    async def _set_power(call: ServiceCall) -> None:
        """Sans puissance : la limite est retirée."""
        tracker = _tracker_for(hass, call.data[ATTR_ENTITY_ID])
        power = call.data.get(ATTR_POWER)
        _check_power(tracker, power)
        tracker.set_power(power)

    async def _start_charge(call: ServiceCall) -> None:
        """Démarre (ou programme) une charge ; tout est vérifié avant de toucher à la prise."""
        tracker = _tracker_for(hass, call.data[ATTR_ENTITY_ID])
        if call.data[ATTR_REQUIRE_PLUGGED] and not tracker.plugged:
            raise ServiceValidationError(f"{tracker.display_name} n'est pas confirmée branchée")
        target = call.data.get(ATTR_TARGET, 100)
        _check_target(tracker, target)
        power = call.data.get(ATTR_POWER)
        _check_power(tracker, power)
        now = dt_util.now()
        try:
            start = schedule.resolve_start(now, call.data.get(ATTR_START_TIME))
        except ValueError as err:
            raise ServiceValidationError(
                "L'heure de début doit être dans les 7 prochains jours"
            ) from err
        if start is not None:
            end = schedule.resolve_end(now, start, call.data.get(ATTR_END_TIME))
            tracker.schedule_start(start, target, end, call.data[ATTR_REQUIRE_PLUGGED], power)
            return
        if tracker.stopping is not None:
            raise ServiceValidationError(
                f"La charge de {tracker.display_name} est en train de s'arrêter, réessayez dans quelques secondes"
            )
        # Démarrage immédiat : remplace une éventuelle programmation
        tracker.cancel_start()
        # Sans niveau ni heure : charge complète, sans reste d'une programmation précédente
        tracker.set_target(target)
        tracker.set_power(power)
        if (when := call.data.get(ATTR_END_TIME)) is not None:
            tracker.set_stop(_next(when))
        else:
            tracker.cancel_stop()
        await hass.services.async_call(
            "switch",
            "turn_on",
            {ATTR_ENTITY_ID: tracker.cfg[CONF_PLUG_SWITCH]},
            blocking=True,
            context=call.context,
        )

    entity = {vol.Required(ATTR_ENTITY_ID): cv.entity_id}
    watts = vol.All(vol.Coerce(float), vol.Range(min=1, max=100000))
    level = vol.All(vol.Coerce(float), vol.Range(min=1, max=100))
    for name, handler, fields in (
        (SERVICE_SET_TARGET, _set_target, {vol.Required(ATTR_TARGET): level}),
        (SERVICE_CANCEL_TARGET, _cancel_target, {}),
        (SERVICE_SET_PLUGGED, _set_plugged, {vol.Required(ATTR_PLUGGED): cv.boolean}),
        (SERVICE_CANCEL_START, _cancel_start, {}),
        (SERVICE_STOP_CHARGE, _stop_charge, {}),
        (SERVICE_SET_POWER, _set_power, {vol.Optional(ATTR_POWER): watts}),
        (
            SERVICE_START_CHARGE,
            _start_charge,
            {
                vol.Optional(ATTR_TARGET): level,
                vol.Optional(ATTR_POWER): watts,
                vol.Optional(ATTR_END_TIME): cv.time,
                # « 23:00 » (prochaine occurrence) ou une date complète
                vol.Optional(ATTR_START_TIME): vol.Any(cv.time, cv.datetime),
                vol.Optional(ATTR_REQUIRE_PLUGGED, default=False): cv.boolean,
            },
        ),
    ):
        hass.services.async_register(DOMAIN, name, handler, schema=vol.Schema({**entity, **fields}))

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_END_TIME,
        _set_end_time,
        schema=vol.Schema(
            {vol.Required(ATTR_ENTITY_ID): cv.entity_id, vol.Required(ATTR_END_TIME): cv.time}
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_CANCEL_END_TIME,
        _cancel_end_time,
        schema=vol.Schema({vol.Required(ATTR_ENTITY_ID): cv.entity_id}),
    )


async def async_setup_entry(hass: HomeAssistant, entry: EvChargeConfigEntry) -> bool:
    tracker = ChargeTracker(hass, entry)
    await tracker.async_start()
    entry.runtime_data = tracker
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: EvChargeConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_stop()
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Supprime les données mémorisées quand l'intégration est retirée."""
    from homeassistant.helpers.storage import Store  # noqa: PLC0415

    store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
    control = ((await store.async_load()) or {}).get("control") or {}
    before, limit = control.get("limit_before"), control.get("limit_entity")
    state = hass.states.get(limit) if limit else None
    if before is not None and state is not None:
        # Supprimée pendant une charge limitée : le réglage de la voiture est remis comme avant
        factor = 1000 if state.attributes.get("unit_of_measurement") == "kW" else 1
        with contextlib.suppress(Exception):
            await hass.services.async_call(
                "number", "set_value", {ATTR_ENTITY_ID: limit, "value": before / factor}, blocking=True
            )
    await store.async_remove()


async def _async_reload(hass: HomeAssistant, entry: EvChargeConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
