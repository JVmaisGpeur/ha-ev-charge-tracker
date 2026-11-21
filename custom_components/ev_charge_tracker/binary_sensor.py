"""Capteur binaire « en charge » du Suivi de recharge VE."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import EvChargeConfigEntry
from .const import CONF_PLUG_ENERGY, CONF_PLUG_POWER, CONF_PLUG_SWITCH
from .entity import EvChargeEntity
from .tracker import ChargeTracker


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EvChargeConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([EvChargingBinarySensor(entry.runtime_data)])


class EvChargingBinarySensor(EvChargeEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.BATTERY_CHARGING

    def __init__(self, tracker: ChargeTracker) -> None:
        super().__init__(tracker, "binary_sensor", "en_charge")

    @property
    def is_on(self) -> bool:
        return self.tracker.charging

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Informations utilisées par la carte."""
        cfg = self.tracker.cfg
        return {
            "plug_power_entity": cfg.get(CONF_PLUG_POWER),
            "plug_energy_entity": cfg.get(CONF_PLUG_ENERGY),
            "plug_switch_entity": cfg.get(CONF_PLUG_SWITCH),
            "entity_prefix": self.tracker.slug,
            "display_name": self.tracker.display_name,
            "image": self.tracker.image_url,
            "image_media_id": self.tracker.image_media_id,
            "end_time": self.tracker.stop_at.isoformat() if self.tracker.stop_at else None,
        }
