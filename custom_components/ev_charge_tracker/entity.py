"""Entité de base du Suivi de recharge VE."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, VERSION
from .tracker import ChargeTracker


class EvChargeEntity(Entity):
    """Entité liée au tracker, mise à jour à chaque calcul."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, tracker: ChargeTracker, domain: str, key: str) -> None:
        self.tracker = tracker
        self._attr_translation_key = key
        self._attr_unique_id = f"{tracker.entry.entry_id}_{key}"
        # Identifiants stables et lisibles (<nom>_<clé>), identiques à ceux de
        # l'ancien package YAML pour conserver historique et statistiques.
        self.entity_id = f"{domain}.{tracker.slug}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, tracker.entry.entry_id)},
            name=tracker.display_name,
            manufacturer="Suivi de recharge VE",
            model="Recharge sur prise connectée",
            sw_version=VERSION,
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.tracker.async_add_listener(self.async_write_ha_state))
