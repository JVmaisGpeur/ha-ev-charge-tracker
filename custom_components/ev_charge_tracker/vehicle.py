"""Batterie du véhicule : niveau, objectif, charges complètes, branchement.

Complète le moteur (tracker.py). Tout est facultatif, et la voiture peut disparaître :
les entités deviennent indisponibles quand son boîtier dort, on garde le dernier relevé.
"""

from __future__ import annotations

from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.const import UnitOfElectricCurrent, UnitOfElectricPotential, UnitOfTemperature
from homeassistant.core import callback
from homeassistant.helpers.event import async_call_later
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import TemperatureConverter

from . import battery
from .capacity import CapacityMeter
from .const import (
    CONF_CAPACITY,
    CONF_DEFAULT_TARGET,
    CONF_FULL_LEVEL,
    CONF_MAX_DAYS,
    CONF_MAX_GAP,
    CONF_MAX_PARTIAL,
    CONF_THRESHOLD,
    CONF_VEHICLE_CHARGING,
    CONF_VEHICLE_INVERT,
    CONF_VEHICLE_LIMIT,
    DEFAULT_CAPACITY,
    DEFAULT_FULL_LEVEL,
    DEFAULT_MAX_DAYS,
    DEFAULT_MAX_GAP,
    DEFAULT_MAX_PARTIAL,
    DEFAULT_TARGET,
    DEFAULT_THRESHOLD,
    EVENT_NOT_CHARGING,
    VEHICLE_DETAILS,
    VEHICLE_SENSORS,
)

_LOGGER = logging.getLogger(__name__)

# Sans relevé depuis ce délai, le niveau est estimé avec l'énergie de la prise
STALE_S = 180
# Prise allumée sans puissance après ce délai : la voiture n'est pas branchée
NOT_CHARGING_S = 180
# Courant (A) sous lequel l'écart entre modules est représentatif (batterie au repos)
REST_CURRENT = 3.0

# Bornes de plausibilité : un boîtier qui se réveille envoie souvent des valeurs de remplissage
_BOUNDS = {
    "soc": (0, 100),
    "soh": (1, 100),
    "voltage": (0, 1000),
    "temp_min": (-40, 100),
    "temp_max": (-40, 100),
    "temp_charger": (-40, 150),
    "cell_gap": (0, 2000),
    "cells": (0.5, 100),
    "module_temps": (-40, 100),
    "aux_battery": (3, 20),
}


def _parse(value: Any) -> datetime | None:
    return dt_util.parse_datetime(value) if isinstance(value, str) else None


class VehicleMixin:
    """Partie « véhicule » du ChargeTracker."""

    _PERSISTED = (
        "readings", "target_soc", "plugged", "partial", "partial_total", "full_total",
        "last_full", "since", "learned", "charge_power", "gap_rest", "soc_energy", "vs",
        "advised", "details",
    )

    def _init_vehicle(self) -> None:
        # clé -> {"v": valeur, "t": date ISO du relevé}
        self.readings: dict[str, dict[str, Any]] = {}
        # Cellules et modules : capteur -> {"v": valeur, "t": date ISO du relevé}
        self.details: dict[str, dict[str, Any]] = {}
        # Batterie 12 V : capteur -> date du dernier état vu, oubliée quand il disparaît
        self._aux_seen: dict[str, datetime] = {}
        self.target_soc: float | None = None
        self.plugged = False
        self.partial = 0
        self.partial_total = 0
        self.full_total = 0
        self.last_full: str | None = None
        self.since: str | None = None
        self.learned: float | None = None
        self.charge_power: float | None = None
        self.gap_rest: float | None = None
        self.soc_energy: float | None = None
        # Session : niveau de départ et d'arrivée, énergie entrée dans la batterie
        self.vs: dict[str, Any] = {}
        self._dc_power: float | None = None
        self.advised = False
        self.meter = CapacityMeter()
        self._no_power_unsub = None

    def _vehicle_data(self) -> dict[str, Any]:
        return {**{key: getattr(self, key) for key in self._PERSISTED}, "capacity": self.meter.data}

    def _vehicle_load(self, data: dict[str, Any]) -> None:
        for key in self._PERSISTED:
            if key in data:
                setattr(self, key, data[key])
        # Capteurs retirés des réglages : leurs relevés et la capacité mesurée ne servent plus
        self.meter = CapacityMeter(data.get("capacity") if self.has_capacity else None)
        kept = {e for group in VEHICLE_DETAILS for e in self._detail_ids(group)}
        self.details = {e: read for e, read in (self.details or {}).items() if e in kept}

    # -- Réglages -------------------------------------------------------
    @property
    def has_soc(self) -> bool:
        return bool(self.cfg.get(VEHICLE_SENSORS["soc"]))

    @property
    def has_capacity(self) -> bool:
        """La capacité se mesure avec le niveau et la puissance donnés par la voiture."""
        has = lambda *keys: all(self.cfg.get(VEHICLE_SENSORS[key]) for key in keys)  # noqa: E731
        return has("soc") and (has("power") or has("voltage", "current"))

    @property
    def capacity_details(self) -> dict[str, Any]:
        return self.meter.details(dt_util.utcnow(), self._new_capacity, self.reading("odometer"))

    @property
    def _new_capacity(self) -> float:
        return float(self.cfg.get(CONF_CAPACITY, DEFAULT_CAPACITY))

    @property
    def default_target(self) -> float:
        return float(self.cfg.get(CONF_DEFAULT_TARGET, DEFAULT_TARGET))

    @property
    def _full_level(self) -> float:
        return float(self.cfg.get(CONF_FULL_LEVEL, DEFAULT_FULL_LEVEL))

    @property
    def _threshold(self) -> float:
        return float(self.cfg.get(CONF_THRESHOLD, DEFAULT_THRESHOLD))

    @property
    def _per_percent(self) -> float | None:
        return battery.kwh_per_percent(self.learned, self._new_capacity)

    def _vehicle_entities(self) -> list[str]:
        ids = [self.cfg.get(conf) for conf in VEHICLE_SENSORS.values()]
        details = [e for group in VEHICLE_DETAILS for e in self._detail_ids(group)]
        return [
            e for e in (*ids, self.cfg.get(CONF_VEHICLE_CHARGING), self.cfg.get(CONF_VEHICLE_LIMIT), *details) if e
        ]

    def _detail_ids(self, group: str) -> list[str]:
        return list(self.cfg.get(VEHICLE_DETAILS[group]) or [])

    # -- Relevés --------------------------------------------------------
    def reading(self, key: str) -> float | None:
        if not self.cfg.get(VEHICLE_SENSORS[key]):
            return None
        return (self.readings.get(key) or {}).get("v")

    def reading_time(self, key: str) -> datetime | None:
        return _parse((self.readings.get(key) or {}).get("t"))

    def _read_one(self, key: str) -> tuple[float, datetime] | None:
        entity_id = self.cfg.get(VEHICLE_SENSORS[key])
        raw = self._raw(entity_id)
        if raw is None:
            return None
        value, unit = raw
        if key == "power":
            value = self._power(entity_id)
        elif key == "current" and unit == UnitOfElectricCurrent.MILLIAMPERE:
            value /= 1000
        elif key == "voltage" and unit == UnitOfElectricPotential.MILLIVOLT:
            value /= 1000
        elif key == "cell_gap" and unit == UnitOfElectricPotential.VOLT:
            value *= 1000
        elif key.startswith("temp") and unit == UnitOfTemperature.FAHRENHEIT:
            value = TemperatureConverter.convert(value, unit, UnitOfTemperature.CELSIUS)
        if key in ("power", "current") and self.cfg.get(CONF_VEHICLE_INVERT):
            value = -value
        low, high = _BOUNDS.get(key, (-1e9, 1e9))
        if not low <= value <= high:  # rejette aussi NaN
            return None
        return round(value, 3), self.hass.states.get(entity_id).last_updated

    @callback
    def _sample_details(self) -> None:
        """Cellules et modules : dernier relevé plausible de chaque capteur."""
        for group in VEHICLE_DETAILS:
            low, high = _BOUNDS[group]
            for entity_id in self._detail_ids(group):
                if (raw := self._raw(entity_id)) is None:
                    self._aux_seen.pop(entity_id, None)
                    continue
                value, unit = raw
                if unit == UnitOfElectricPotential.MILLIVOLT:
                    value /= 1000
                elif unit == UnitOfTemperature.FAHRENHEIT:
                    value = TemperatureConverter.convert(value, unit, UnitOfTemperature.CELSIUS)
                if not low <= value <= high:
                    self._aux_seen.pop(entity_id, None)
                    continue
                value = round(value, 3)
                if group == "aux_battery":
                    self._sample_aux(entity_id, value)
                    continue
                # last_reported : une cellule stable renvoie la même valeur, elle est bien relue
                when = self.hass.states.get(entity_id).last_reported
                self.details[entity_id] = {"v": value, "t": when.isoformat()}

    @callback
    def _sample_aux(self, entity_id: str, value: float) -> None:
        """Batterie 12 V, relevée rarement : la date doit rester celle du relevé.

        Un boîtier qui se reconnecte renvoie sa dernière valeur : la même valeur au retour
        d'un capteur disparu (ou au démarrage) n'est donc pas un nouveau relevé.
        """
        when = self.hass.states.get(entity_id).last_changed
        seen = self._aux_seen.get(entity_id)
        self._aux_seen[entity_id] = when
        same = (self.details.get(entity_id) or {}).get("v") == value
        if same and seen in (None, when):
            return
        self.details[entity_id] = {"v": value, "t": when.isoformat()}

    def detail(self, group: str) -> list[dict[str, Any]]:
        """Relevés d'un groupe dans l'ordre des réglages, valeur vide si jamais reçue."""
        return [{"entity": e, **self.details.get(e, {"v": None, "t": None})} for e in self._detail_ids(group)]

    @callback
    def _sample_vehicle(self) -> None:
        self._sample_details()
        live: dict[str, float] = {}
        for key in VEHICLE_SENSORS:
            if (read := self._read_one(key)) is None:
                continue
            value, when = read
            live[key] = value
            old = self.readings.get(key) or {}
            old_t = _parse(old.get("t"))
            if old_t is not None and when <= old_t:
                continue
            if key == "odometer" and old.get("v") is not None and value > old["v"]:
                self.plugged = False  # la voiture a roulé
            self.readings[key] = {"v": value, "t": when.isoformat()}
            if key == "soc":
                self.soc_energy = self.plug_energy
                if self.charging:
                    if self.vs.get("start") is None:
                        self.vs["start"] = value
                    self.vs["end"] = value
                    self.meter.level(dt_util.utcnow(), value, self._battery_temp)
        if self.charging:
            self.meter.moved(self.reading("odometer"))
        if "power" in live:
            self._dc_power = live["power"]
        elif "voltage" in live and "current" in live:
            self._dc_power = live["voltage"] * live["current"]
        else:
            self._dc_power = None
        if "cell_gap" in live and "current" in live and abs(live["current"]) < REST_CURRENT:
            self.gap_rest = live["cell_gap"]
        if self.has_soc and self.since is None:
            self.since = dt_util.utcnow().isoformat()

    @property
    def _battery_temp(self) -> float | None:
        low = self.reading("temp_min")
        return low if low is not None else self.reading("temp_max")

    @callback
    def _integrate_vehicle(self, seconds: float) -> None:
        """Énergie entrée dans la batterie, seulement pendant que la prise alimente."""
        if not self.charging or self.plug_power <= self._threshold:
            return
        self.vs["active"] = self.vs.get("active", 0.0) + seconds
        if self._dc_power is not None and self._dc_power > 0:
            self.vs["covered"] = self.vs.get("covered", 0.0) + seconds
            self.vs["dc"] = self.vs.get("dc", 0.0) + self._dc_power * seconds / 3.6e6

    # -- Niveau ---------------------------------------------------------
    def _estimated(self) -> float | None:
        return battery.estimate(self.reading("soc"), self.soc_energy, self.plug_energy, self._per_percent)

    @property
    def soc_estimated(self) -> bool:
        """Vrai quand le niveau affiché est estimé (charge en cours, boîtier muet)."""
        when = self.reading_time("soc")
        stale = when is None or (dt_util.utcnow() - when).total_seconds() > STALE_S
        return self.charging and stale and self._estimated() is not None

    @property
    def soc(self) -> float | None:
        value = self._estimated() if self.soc_estimated else self.reading("soc")
        return round(value, 1) if value is not None else None

    @property
    def energy_needed(self) -> float | None:
        if self.target_soc is not None:
            goal = self.target_soc
        else:  # charge en cours sans objectif : elle ira jusqu'au bout
            goal = 100.0 if self.charging else self.default_target
        value = battery.needed(self.soc, goal, self._per_percent)
        return round(value, 2) if value is not None else None

    @property
    def minutes_needed(self) -> int | None:
        watts = self.plug_power if self.charging and self.plug_power > 0 else self.charge_power
        return battery.minutes(self.energy_needed, watts)

    @property
    def full_reasons(self) -> list[str]:
        if not self.has_soc:
            return []
        cfg = self.cfg
        return battery.full_charge_reasons(
            self.partial,
            _parse(self.last_full),
            _parse(self.since),
            self.gap_rest if cfg.get(VEHICLE_SENSORS["cell_gap"]) else None,
            dt_util.utcnow(),
            int(cfg.get(CONF_MAX_PARTIAL, DEFAULT_MAX_PARTIAL)),
            int(cfg.get(CONF_MAX_DAYS, DEFAULT_MAX_DAYS)),
            float(cfg.get(CONF_MAX_GAP, DEFAULT_MAX_GAP)),
        )

    @callback
    def _check_advice(self) -> None:
        """Prévient une seule fois, quand le conseil apparaît."""
        advised = bool(self.full_reasons)
        if advised and not self.advised:
            self.send("full_advised")
        self.advised = advised

    # -- Objectif -------------------------------------------------------
    @callback
    def set_target(self, target: float) -> None:
        # 100 % = charge complète : on laisse la voiture finir d'elle-même
        self.target_soc = None if target >= 100 else float(target)
        self._changed()

    @callback
    def clear_target(self) -> None:
        self.target_soc = None
        self._changed()

    @callback
    def set_plugged(self, plugged: bool) -> None:
        self.plugged = plugged
        self._changed()

    @callback
    def _changed(self) -> None:
        self._check_target()
        self._notify()
        self._schedule_save()

    @callback
    def _check_target(self) -> None:
        """Arrête la charge quand le niveau voulu est atteint ; réessaie tant que la prise est allumée."""
        level = self.soc
        if self.target_soc is None or level is None or level < self.target_soc:
            return
        if self.stopping is not None or self._cutting or self._plug_state() != "on":
            return
        self.hass.async_create_task(
            self.async_stop_charge(
                "target", target=self.target_soc, level=level, estimated=self.soc_estimated
            )
        )

    # -- Branchement ----------------------------------------------------
    @callback
    def _cancel_no_power(self) -> None:
        if self._no_power_unsub:
            self._no_power_unsub()
            self._no_power_unsub = None

    @callback
    def _switched_on(self) -> None:
        self._cancel_no_power()
        self._no_power_unsub = async_call_later(
            self.hass, max(NOT_CHARGING_S, self.delay_on + 60), self._handle_no_power
        )

    @callback
    def _handle_no_power(self, _now: datetime) -> None:
        self._no_power_unsub = None
        level = self.reading("soc")
        full = level is not None and level >= self._full_level
        if self.charging or full or self.plug_power > self._threshold:
            return
        self.plugged = False
        self.hass.bus.async_fire(
            EVENT_NOT_CHARGING, {"entry_id": self.entry.entry_id, "name": self.display_name}
        )
        self.send("not_charging")
        self._notify()
        self._schedule_save()

    @property
    def vehicle_says_charging(self) -> bool:
        entity_id = self.cfg.get(CONF_VEHICLE_CHARGING)
        state = self.hass.states.get(entity_id) if entity_id else None
        return state is not None and state.state == "on"

    # -- Sessions -------------------------------------------------------
    @callback
    def _vehicle_session_start(self, began: datetime) -> None:
        self._cancel_no_power()
        self.plugged = True
        level, when = self.reading("soc"), self.reading_time("soc")
        # Relevé ancien : la voiture a pu rouler depuis, on attend le premier relevé de la charge.
        fresh = when is not None and when >= began - timedelta(minutes=10)
        self.vs = {
            "start": level if fresh else None,
            "end": level if when is not None and when >= began else None,
            "dc": 0.0,
            "covered": 0.0,
            "active": 0.0,
        }
        if self.has_capacity:
            self.meter.begin(dt_util.utcnow(), self.vs["start"], self.reading("odometer"), self._battery_temp)

    @callback
    def _vehicle_session_end(self, wall_kwh: float) -> None:
        self.target_soc = None
        start, end = self.vs.get("start"), self.vs.get("end")
        kind = battery.classify(start, end, self._full_level)
        if kind == "full":
            self.full_total += 1
            self.partial = 0
            self.last_full = dt_util.utcnow().isoformat()
            self.gap_rest = None  # à remesurer : le conseil ne doit pas survivre à la charge
        elif kind == "partial":
            self.partial += 1
            self.partial_total += 1
            # Une charge complète finit au ralenti : elle fausserait l'énergie par %.
            self.learned = battery.learn(self.learned, start, end, wall_kwh)
        self.vs["kind"] = kind
        counted = start is not None and end is not None and end - start >= battery.MIN_COUNT_GAIN
        self.meter.end(dt_util.utcnow(), self._full_level, self._new_capacity, self.reading("odometer"), counted)
        active = self.vs.get("active", 0.0)
        # Une charge limitée ne dit rien de la puissance habituelle
        if kind and active >= 600 and wall_kwh > 0 and not self.vs.get("limited"):
            self.charge_power = round(wall_kwh * 3.6e6 / active)

    def vehicle_session(self, wall_kwh: float) -> dict[str, Any]:
        vs = self.vs
        return {
            "soc_start": vs.get("start"),
            "soc_end": vs.get("end"),
            "battery_energy": round(vs.get("dc", 0.0), 3) if vs.get("covered") else None,
            "efficiency": battery.efficiency(
                vs.get("dc", 0.0), wall_kwh, vs.get("covered", 0.0), vs.get("active", 0.0)
            ),
            "charge_type": vs.get("kind"),
        }
