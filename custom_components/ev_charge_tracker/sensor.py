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
from homeassistant.const import UnitOfEnergy, UnitOfPower, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import EvChargeConfigEntry
from .entity import EvChargeEntity
from .tracker import ChargeTracker

EURO = "€"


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


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EvChargeConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    tracker = entry.runtime_data
    async_add_entities(EvChargeSensor(tracker, description) for description in SENSORS)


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
