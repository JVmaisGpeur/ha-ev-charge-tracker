"""Capteurs du Suivi de recharge VE."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, UnitOfEnergy, UnitOfPower, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import EvChargeConfigEntry
from .const import CONF_VEHICLE_AUX_CHARGING, DOMAIN, VEHICLE_DETAILS, VEHICLE_SENSORS
from .entity import EvChargeEntity
from .tracker import ChargeTracker

EURO = "€"
CAPACITY_KEY = "capacite_mesuree"


@dataclass(frozen=True, kw_only=True)
class EvSensorDescription(SensorEntityDescription):
    value_fn: Callable[[ChargeTracker], Any]


def _ts(value: str | None) -> datetime | None:
    return dt_util.parse_datetime(value) if value else None


def _power(key: str, source: str, attr: str) -> EvSensorDescription:
    return EvSensorDescription(
        key=key,
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        suggested_display_precision=0,
        value_fn=lambda t: round(getattr(t, attr)[source], 1),
    )


def _total_energy(key: str, short: str) -> EvSensorDescription:
    return EvSensorDescription(
        key=key,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        suggested_display_precision=2,
        value_fn=lambda t: round(t.totals[short], 4),
    )


def _total_money(key: str, short: str) -> EvSensorDescription:
    return EvSensorDescription(
        key=key,
        device_class=SensorDeviceClass.MONETARY,
        state_class=SensorStateClass.TOTAL,
        native_unit_of_measurement=EURO,
        suggested_display_precision=2,
        value_fn=lambda t: round(t.totals[short], 4),
    )


def _session_energy(key: str, field: str) -> EvSensorDescription:
    return EvSensorDescription(
        key=key,
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        suggested_display_precision=2,
        value_fn=lambda t: t.session()[field],
    )


def _session_money(key: str, field: str) -> EvSensorDescription:
    return EvSensorDescription(
        key=key,
        device_class=SensorDeviceClass.MONETARY,
        native_unit_of_measurement=EURO,
        suggested_display_precision=2,
        value_fn=lambda t: t.session()[field],
    )


SENSORS: tuple[EvSensorDescription, ...] = (
    _power("source_reseau", "reseau", "sources"),
    _power("source_solaire", "solaire", "sources"),
    _power("source_batterie", "batterie", "sources"),
    _power("p_reseau", "reseau", "split"),
    _power("p_solaire", "solaire", "split"),
    _power("p_batterie", "batterie", "split"),
    _total_energy("kwh_reseau", "g"),
    _total_energy("kwh_solaire", "s"),
    _total_energy("kwh_batterie", "b"),
    _total_money("cout_reseau", "c"),
    _total_money("economie", "x"),
    EvSensorDescription(
        key="session_debut",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda t: _ts(t.session()["start"]),
    ),
    EvSensorDescription(
        key="session_fin",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda t: _ts(t.session()["end"]),
    ),
    EvSensorDescription(
        key="session_duree",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        suggested_display_precision=0,
        value_fn=lambda t: t.session()["duration"],
    ),
    _session_energy("session_energie", "energy"),
    _session_energy("session_reseau", "reseau"),
    _session_energy("session_solaire", "solaire"),
    _session_energy("session_batterie", "batterie"),
    _session_money("session_cout", "cout"),
    _session_money("session_economie", "economie"),
    EvSensorDescription(
        key="arret_programme",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda t: t.stop_at,
    ),
)


def _percent(key: str, value_fn: Callable[[ChargeTracker], Any], digits: int = 0) -> EvSensorDescription:
    return EvSensorDescription(
        key=key,
        native_unit_of_measurement=PERCENTAGE,
        suggested_display_precision=digits,
        value_fn=value_fn,
    )


# Créés seulement si le niveau de batterie du véhicule est configuré
VEHICLE: tuple[EvSensorDescription, ...] = (
    _percent("session_niveau_debut", lambda t: t.session()["soc_start"]),
    _percent("session_niveau_fin", lambda t: t.session()["soc_end"]),
    _percent("rendement_chargeur", lambda t: t.session()["efficiency"], 1),
    _percent("niveau_vise", lambda t: t.target_soc),
    EvSensorDescription(
        key="charges_partielles",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda t: t.partial,
    ),
    EvSensorDescription(
        key="charges_partielles_total",
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda t: t.partial_total,
    ),
    EvSensorDescription(
        key="charges_completes",
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda t: t.full_total,
    ),
    EvSensorDescription(
        key="derniere_charge_complete",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda t: _ts(t.last_full),
    ),
    EvSensorDescription(
        key="session_energie_batterie",
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        suggested_display_precision=2,
        value_fn=lambda t: t.session()["battery_energy"],
    ),
    EvSensorDescription(
        key="energie_restante",
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        suggested_display_precision=2,
        value_fn=lambda t: t.energy_needed,
    ),
    EvSensorDescription(
        key="duree_restante",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        suggested_display_precision=0,
        value_fn=lambda t: t.minutes_needed,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EvChargeConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    tracker = entry.runtime_data
    entities: list[SensorEntity] = [EvChargeSensor(tracker, d) for d in SENSORS]
    entities.append(EvPlanSensor(tracker))
    if tracker.has_soc:
        entities += [EvChargeSensor(tracker, d) for d in VEHICLE]
        entities.append(EvBatterySensor(tracker))
    if tracker.has_capacity:
        entities.append(EvCapacitySensor(tracker))
    else:  # capteurs retirés des réglages : l'entité ne sert plus
        registry = er.async_get(hass)
        if old := registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_{CAPACITY_KEY}"):
            registry.async_remove(old)
    async_add_entities(entities)


class EvChargeSensor(EvChargeEntity, SensorEntity):
    entity_description: EvSensorDescription

    def __init__(self, tracker: ChargeTracker, description: EvSensorDescription) -> None:
        super().__init__(tracker, "sensor", description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        return self.entity_description.value_fn(self.tracker)

    @property
    def native_unit_of_measurement(self) -> str | None:
        """Les montants suivent la monnaie de Home Assistant (« € » pour l'euro)."""
        if self.entity_description.device_class == SensorDeviceClass.MONETARY:
            currency = self.hass.config.currency if self.hass else "EUR"
            return EURO if currency == "EUR" else currency
        return self.entity_description.native_unit_of_measurement


class EvPlanSensor(EvChargeEntity, SensorEntity):
    """Charge programmée : heure de début, vide sans programmation."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, tracker: ChargeTracker) -> None:
        super().__init__(tracker, "sensor", "depart_programme")

    @property
    def native_value(self) -> datetime | None:
        return self.tracker.plan_start

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        tracker = self.tracker
        plan = tracker.scheduled_start or {}
        return {
            **{key: plan.get(key) for key in ("target_soc", "end_time", "require_plugged", "power")},
            # Pour un pilote d'énergie : estimations, None si inconnues
            "energy_kwh": tracker.plan_energy,
            "duration_min": tracker.plan_minutes,
            "power_w": tracker.plan_power,
        }


class EvBatterySensor(EvChargeEntity, SensorEntity):
    """Dernier niveau connu : reste lisible quand le boîtier de la voiture dort."""

    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_suggested_display_precision = 0
    _unrecorded_attributes = frozenset(
        {"readings", "entities", "measured_at", "estimated", *VEHICLE_DETAILS}
    )

    def __init__(self, tracker: ChargeTracker) -> None:
        super().__init__(tracker, "sensor", "niveau_batterie")

    @property
    def native_value(self) -> float | None:
        return self.tracker.soc

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        tracker = self.tracker
        when = tracker.reading_time("soc")
        return {
            "measured_at": when.isoformat() if when else None,
            "estimated": tracker.soc_estimated,
            "readings": {key: tracker.reading(key) for key in VEHICLE_SENSORS},
            "entities": {key: tracker.cfg.get(conf) for key, conf in VEHICLE_SENSORS.items()},
            **{group: tracker.detail(group) for group in VEHICLE_DETAILS},
            "aux_charging": bool(tracker.cfg.get(CONF_VEHICLE_AUX_CHARGING)),
        }


class EvCapacitySensor(EvChargeEntity, SensorEntity):
    """Capacité mesurée pendant les charges complètes, vide tant qu'aucune n'a convenu."""

    _attr_device_class = SensorDeviceClass.ENERGY_STORAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_suggested_display_precision = 1

    def __init__(self, tracker: ChargeTracker) -> None:
        super().__init__(tracker, "sensor", CAPACITY_KEY)

    @property
    def native_value(self) -> float | None:
        return self.tracker.meter.value

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self.tracker.capacity_details
