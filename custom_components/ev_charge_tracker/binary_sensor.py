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
from .const import CONF_AWAY_LEVEL, CONF_AWAY_MODE, CONF_PLUG_ENERGY, CONF_PLUG_POWER, CONF_PLUG_SWITCH
from .entity import EvChargeEntity
from .tracker import ChargeTracker


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EvChargeConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    tracker = entry.runtime_data
    entities: list[BinarySensorEntity] = [EvChargingBinarySensor(tracker), EvPluggedBinarySensor(tracker)]
    if tracker.has_soc:
        entities.append(EvFullChargeBinarySensor(tracker))
    async_add_entities(entities)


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
            "target_soc": self.tracker.target_soc,
            "default_target": self.tracker.default_target,
            "has_soc": self.tracker.has_soc,
            "plugged": self.tracker.plugged,
            "scheduled_start": self.tracker.scheduled_start,
            "next_offpeak": offpeak.isoformat() if (offpeak := self.tracker.next_offpeak) else None,
            "offpeak_source": self.tracker.offpeak_source,
            # Arrêt en douceur : raison de l'arrêt en cours, et comment s'est passé le dernier
            "car_stop": self.tracker.has_car_stop,
            "stopping": (self.tracker.stopping or {}).get("reason"),
            "last_stop": self.tracker.last_stop,
            # Puissances en watts à la prise ; vide si la voiture ne sait pas la régler
            "charge_powers": self.tracker.charge_powers,
            "power_limit": self.tracker.power_wish,
            "power_followed": self.tracker.power_followed,
            # Arrêt gardé par la voiture, hors de la maison
            "away_level_entity": cfg.get(CONF_AWAY_LEVEL),
            "away_mode_entity": cfg.get(CONF_AWAY_MODE),
        }


class EvPluggedBinarySensor(EvChargeEntity, BinarySensorEntity):
    """Voiture branchée : confirmée par l'utilisateur ou par une charge, oubliée si elle roule."""

    _attr_device_class = BinarySensorDeviceClass.PLUG

    def __init__(self, tracker: ChargeTracker) -> None:
        super().__init__(tracker, "binary_sensor", "branchee")

    @property
    def is_on(self) -> bool:
        return self.tracker.plugged


class EvFullChargeBinarySensor(EvChargeEntity, BinarySensorEntity):
    """Une charge à 100 % est conseillée."""

    def __init__(self, tracker: ChargeTracker) -> None:
        super().__init__(tracker, "binary_sensor", "charge_complete_conseillee")

    @property
    def is_on(self) -> bool:
        return bool(self.tracker.full_reasons)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"reasons": self.tracker.full_reasons}
