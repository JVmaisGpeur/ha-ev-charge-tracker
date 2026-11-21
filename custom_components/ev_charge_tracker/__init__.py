"""Suivi de recharge VE : sessions, répartition des sources, coût et économie."""

from __future__ import annotations

from datetime import timedelta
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
    CARD_FILENAME,
    DOMAIN,
    SERVICE_CANCEL_END_TIME,
    SERVICE_SET_END_TIME,
    STATIC_URL,
    VERSION,
)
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


def _tracker_for(hass: HomeAssistant, entity_id: str) -> ChargeTracker:
    """Retrouve le véhicule à partir de l'une de ses entités."""
    entry_id = None
    if (reg_entry := er.async_get(hass).async_get(entity_id)) is not None:
        entry_id = reg_entry.config_entry_id
    entry = hass.config_entries.async_get_entry(entry_id) if entry_id else None
    if entry is None or entry.domain != DOMAIN or not hasattr(entry, "runtime_data"):
        raise ServiceValidationError(f"{entity_id} n'appartient pas à un véhicule « Suivi de recharge VE » chargé")
    tracker: ChargeTracker = entry.runtime_data
    if not tracker.has_switch:
        raise ServiceValidationError(
            f"Aucun interrupteur de prise n'est configuré pour {tracker.display_name}"
        )
    return tracker


def _async_register_services(hass: HomeAssistant) -> None:
    async def _set_end_time(call: ServiceCall) -> None:
        tracker = _tracker_for(hass, call.data[ATTR_ENTITY_ID])
        when = call.data[ATTR_END_TIME]
        now = dt_util.now()
        target = now.replace(hour=when.hour, minute=when.minute, second=when.second, microsecond=0)
        if target <= now:
            target += timedelta(days=1)
        tracker.set_stop(target)

    async def _cancel_end_time(call: ServiceCall) -> None:
        _tracker_for(hass, call.data[ATTR_ENTITY_ID]).cancel_stop()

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

    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}").async_remove()


async def _async_reload(hass: HomeAssistant, entry: EvChargeConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
