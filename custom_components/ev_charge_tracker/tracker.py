"""Moteur de calcul du Suivi de recharge VE.

Reprend la logique du package YAML d'origine :
- sources réseau / solaire / batterie ramenées à des valeurs >= 0 ;
- puissance de la prise répartie au prorata des sources ;
- intégration (méthode « left », pas maximal de 60 s) en kWh, coût réseau et économie ;
- détection de charge avec temporisation (début après delay_on, fin après delay_off) ;
- relevés de début et de fin de session pour les capteurs « session ».
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
import json
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    EVENT_HOMEASSISTANT_STOP,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    UnitOfEnergy,
    UnitOfPower,
)
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers.event import (
    async_call_later,
    async_track_point_in_time,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util, slugify

from .const import (
    CONF_BATTERY_INVERT,
    CONF_BATTERY_POWER,
    CONF_DELAY_OFF,
    CONF_DELAY_ON,
    CONF_DISPLAY_NAME,
    CONF_GRID_INVERT,
    CONF_GRID_POWER,
    CONF_IMAGE,
    CONF_NAME,
    CONF_PLUG_ENERGY,
    CONF_PLUG_POWER,
    CONF_PLUG_SWITCH,
    CONF_PRICE,
    CONF_SOLAR_INVERT,
    CONF_SOLAR_POWER,
    CONF_THRESHOLD,
    DEFAULT_DELAY_OFF,
    DEFAULT_DELAY_ON,
    DEFAULT_IMAGE,
    DEFAULT_THRESHOLD,
    DOMAIN,
    STATIC_URL,
    EVENT_SESSION_ENDED,
    EVENT_SESSION_STARTED,
    TOTAL_KEYS,
    UPDATE_INTERVAL_S,
)

from .control import ControlMixin
from .notifications import NotifyMixin
from .planning import PlanMixin
from .vehicle import VehicleMixin

_LOGGER = logging.getLogger(__name__)

STORAGE_VERSION = 1
SAVE_DELAY = 30
# Au-delà de cet écart (HA arrêté, horloge…), on n'intègre pas le trou.
MAX_GAP_S = 600

_POWER_FACTORS = {
    UnitOfPower.WATT: 1.0,
    UnitOfPower.KILO_WATT: 1000.0,
    UnitOfPower.MEGA_WATT: 1_000_000.0,
}
_ENERGY_FACTORS = {
    UnitOfEnergy.WATT_HOUR: 0.001,
    UnitOfEnergy.KILO_WATT_HOUR: 1.0,
    UnitOfEnergy.MEGA_WATT_HOUR: 1000.0,
}


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    return dt_util.parse_datetime(value)


class ChargeTracker(VehicleMixin, ControlMixin, PlanMixin, NotifyMixin):
    """Calcule les sources, l'énergie, les coûts et les sessions de recharge."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.name: str = entry.data[CONF_NAME]
        self.slug: str = slugify(self.name)
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )

        # Cumuls (kWh et €) : g=réseau, s=solaire, b=batterie, c=coût, x=économie
        self.totals: dict[str, float] = dict.fromkeys("gsbcx", 0.0)
        self.start: dict[str, Any] | None = None
        self.end: dict[str, Any] | None = None
        self.charging = False
        # Heure d'arrêt programmée (UTC) : la prise est coupée à cette heure
        self.stop_at: datetime | None = None
        self._stop_unsub: CALLBACK_TYPE | None = None

        # Valeurs instantanées
        self.plug_power = 0.0
        self.plug_energy: float | None = None
        self.sources: dict[str, float] = {"reseau": 0.0, "solaire": 0.0, "batterie": 0.0}
        self.split: dict[str, float] = {"reseau": 0.0, "solaire": 0.0, "batterie": 0.0}
        self.price = 0.0

        self._last_calc: datetime | None = None
        self._listeners: list[Callable[[], None]] = []
        self._pending: CALLBACK_TYPE | None = None
        self._pending_dir: str | None = None
        self._active_since: datetime | None = None
        self._unsubs: list[CALLBACK_TYPE] = []
        self._init_vehicle()
        self._init_control()
        self._init_plan()

    # ------------------------------------------------------------------
    # Configuration effective (les options remplacent entièrement les données)
    # ------------------------------------------------------------------
    @property
    def cfg(self) -> dict[str, Any]:
        if self.entry.options:
            return {**self.entry.options, CONF_NAME: self.name}
        return dict(self.entry.data)

    @property
    def display_name(self) -> str:
        return (self.cfg.get(CONF_DISPLAY_NAME) or "").strip() or self.name

    @property
    def image_media_id(self) -> str | None:
        """Identifiant média de la photo choisie (sélecteur de média)."""
        value = self.cfg.get(CONF_IMAGE)
        if isinstance(value, dict):
            value = value.get("media_content_id")
        return value or None

    @property
    def image_url(self) -> str:
        """URL directe de la photo : image envoyée, URL saisie ou image par défaut."""
        media_id = self.image_media_id
        if media_id:
            if media_id.startswith("media-source://image_upload/"):
                image_id = media_id.removeprefix("media-source://image_upload/").split("/")[0]
                return f"/api/image/serve/{image_id}/original"
            if media_id.startswith(("/", "http://", "https://")):
                return media_id
        return f"{STATIC_URL}/{DEFAULT_IMAGE}"

    @property
    def delay_on(self) -> float:
        return float(self.cfg.get(CONF_DELAY_ON, DEFAULT_DELAY_ON))

    @property
    def delay_off(self) -> float:
        return float(self.cfg.get(CONF_DELAY_OFF, DEFAULT_DELAY_OFF))

    # ------------------------------------------------------------------
    # Cycle de vie
    # ------------------------------------------------------------------
    async def async_start(self) -> None:
        data = await self._store.async_load()
        if data:
            self._load(data)
        else:
            await self._import_legacy()

        tracked = [
            e
            for e in (
                self.cfg.get(CONF_PLUG_POWER),
                self.cfg.get(CONF_PLUG_ENERGY),
                self.cfg.get(CONF_GRID_POWER),
                self.cfg.get(CONF_SOLAR_POWER),
                self.cfg.get(CONF_BATTERY_POWER),
                self.cfg.get(CONF_PRICE),
                self.cfg.get(CONF_PLUG_SWITCH),
                *self._vehicle_entities(),
            )
            if e
        ]
        self._control_start()
        self._sample()
        self._last_calc = dt_util.utcnow()
        self._unsubs.append(
            async_track_state_change_event(self.hass, tracked, self._handle_state_event)
        )
        self._unsubs.append(
            async_track_time_interval(
                self.hass, self._handle_tick, timedelta(seconds=UPDATE_INTERVAL_S)
            )
        )
        self._unsubs.append(
            self.hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, self._handle_stop)
        )
        self._check_charging()
        self._arm_stop()
        self._arm_plan()
        self._refresh_offpeak()

    async def async_stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        self._cancel_pending()
        self._cancel_no_power()
        self._control_unload()
        if self._stop_unsub:
            self._stop_unsub()
            self._stop_unsub = None
        if self._plan_unsub:
            self._plan_unsub()
            self._plan_unsub = None
        self._integrate(dt_util.utcnow())
        await self._store.async_save(self._data())

    async def _handle_stop(self, _event: Event) -> None:
        self._integrate(dt_util.utcnow())
        await self._store.async_save(self._data())

    # ------------------------------------------------------------------
    # Persistance
    # ------------------------------------------------------------------
    def _data(self) -> dict[str, Any]:
        return {
            "totals": self.totals,
            "start": self.start,
            "end": self.end,
            "charging": self.charging,
            "stop_at": self.stop_at.isoformat() if self.stop_at else None,
            "vehicle": self._vehicle_data(),
            "control": self._control_data(),
            "plan": self.plan,
        }

    def _load(self, data: dict[str, Any]) -> None:
        for key in self.totals:
            self.totals[key] = float(data.get("totals", {}).get(key, 0.0))
        self.start = data.get("start")
        self.end = data.get("end")
        self.charging = bool(data.get("charging", False))
        self._vehicle_load(data.get("vehicle") or {})
        self._control_load(data.get("control") or {})
        stop_at = _parse_dt(data.get("stop_at"))
        self.stop_at = dt_util.as_utc(stop_at) if stop_at else None
        plan = data.get("plan")
        self.plan = plan if isinstance(plan, dict) and plan.get("start") else None

    def _schedule_save(self) -> None:
        self._store.async_delay_save(self._data, SAVE_DELAY)

    async def _recorder_values(self, entity_ids: list[str]) -> dict[str, list[str]]:
        """Derniers états enregistrés (du plus récent au plus ancien) dans l'historique."""
        if "recorder" not in self.hass.config.components:
            return {}
        try:
            from homeassistant.components.recorder import get_instance, history  # noqa: PLC0415

            result: dict[str, list[str]] = {}
            for entity_id in entity_ids:
                changes = await get_instance(self.hass).async_add_executor_job(
                    history.get_last_state_changes, self.hass, 25, entity_id
                )
                states = changes.get(entity_id) or changes.get(entity_id.lower()) or []
                result[entity_id] = [s.state for s in reversed(states)]
            return result
        except Exception:  # noqa: BLE001
            _LOGGER.debug("Lecture de l'historique impossible", exc_info=True)
            return {}

    async def _import_legacy(self) -> None:
        """Première installation : reprend les cumuls et la dernière session du
        package YAML d'origine (mêmes noms d'entités) depuis l'état actuel,
        le cache de restauration ou, à défaut, l'historique."""
        last_states: dict[str, Any] = {}
        try:
            from homeassistant.helpers import restore_state  # noqa: PLC0415

            last_states = restore_state.async_get(self.hass).last_states
        except Exception:  # noqa: BLE001
            _LOGGER.debug("Données de restauration indisponibles", exc_info=True)

        total_ids = {f"sensor.{self.slug}_{key}": short for key, short in TOTAL_KEYS.items()}
        text_ids = {f"input_text.{self.slug}_{which}": attr for attr, which in (("start", "debut"), ("end", "fin"))}
        history_values = await self._recorder_values([*total_ids, *text_ids])

        def _candidates(entity_id: str) -> list[str]:
            values: list[str] = []
            state = self.hass.states.get(entity_id)
            if state is not None:
                values.append(state.state)
            if (stored := last_states.get(entity_id)) is not None:
                values.append(stored.state.state)
            values.extend(history_values.get(entity_id, []))
            return [v for v in values if v not in (None, "", STATE_UNAVAILABLE, STATE_UNKNOWN)]

        imported = []
        for entity_id, short in total_ids.items():
            for raw in _candidates(entity_id):
                try:
                    value = float(raw)
                except (TypeError, ValueError):
                    continue
                if value > 0:
                    self.totals[short] = value
                    imported.append(entity_id)
                    break

        for entity_id, attr in text_ids.items():
            for raw in _candidates(entity_id):
                try:
                    snap = json.loads(raw)
                except ValueError:
                    continue
                if isinstance(snap, dict) and snap.get("t"):
                    setattr(self, attr, snap)
                    imported.append(entity_id)
                    break

        if self.start and self.end and self.end.get("t", "") < self.start.get("t", ""):
            self.end = None
        if imported:
            _LOGGER.info("%s : reprise des données existantes (%s)", self.name, ", ".join(imported))
        self._schedule_save()

    # ------------------------------------------------------------------
    # Écoute
    # ------------------------------------------------------------------
    @callback
    def async_add_listener(self, update_callback: Callable[[], None]) -> CALLBACK_TYPE:
        self._listeners.append(update_callback)

        @callback
        def _remove() -> None:
            self._listeners.remove(update_callback)

        return _remove

    @callback
    def _notify(self) -> None:
        for update_callback in list(self._listeners):
            update_callback()

    @callback
    def _handle_state_event(self, event: Event) -> None:
        switch = self.cfg.get(CONF_PLUG_SWITCH)
        if switch and event.data.get("entity_id") == switch:
            new_state, old_state = event.data.get("new_state"), event.data.get("old_state")
            new = new_state.state if new_state else None
            old = old_state.state if old_state else None
            # Un simple changement d'attribut, prise coupée, ne doit pas effacer ce qui
            # vient d'être programmé avant le démarrage.
            if new == "off" and old != "off":
                self._cancel_no_power()
                self._clear_stop()
                self.target_soc = None
                self._release_limit()
                if self.stopping is not None and not self._cutting:
                    self._stop_finished()
            elif new == "on" and old == "off":
                self._switched_on()
                self._plan_switched_on()
        elif event.data.get("entity_id") == self.cfg.get(CONF_PRICE):
            new_state, old_state = event.data.get("new_state"), event.data.get("old_state")
            if new_state and (old_state is None or new_state.state != old_state.state):
                self._refresh_offpeak(force=True)  # changement de période ou d'offre
        self._update(dt_util.utcnow())

    @callback
    def _handle_tick(self, now: datetime) -> None:
        self._update(now)
        self._refresh_offpeak()

    @callback
    def _update(self, now: datetime) -> None:
        self._integrate(now)
        self._sample()
        self._check_charging()
        self._check_stopping()
        self._check_target()
        self._check_limit(now)
        self._check_advice()
        self._notify()
        self._schedule_save()

    # ------------------------------------------------------------------
    # Lectures
    # ------------------------------------------------------------------
    def _raw(self, entity_id: str | None) -> tuple[float, str | None] | None:
        if not entity_id:
            return None
        state = self.hass.states.get(entity_id)
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN, ""):
            return None
        try:
            return float(state.state), state.attributes.get("unit_of_measurement")
        except ValueError:
            return None

    def _power(self, entity_id: str | None, invert: bool = False) -> float:
        raw = self._raw(entity_id)
        if raw is None:
            return 0.0
        value, unit = raw
        value *= _POWER_FACTORS.get(unit, 1.0)
        return -value if invert else value

    def _energy_kwh(self, entity_id: str | None) -> float | None:
        raw = self._raw(entity_id)
        if raw is None:
            return None
        value, unit = raw
        return value * _ENERGY_FACTORS.get(unit, 1.0)

    @callback
    def _sample(self) -> None:
        cfg = self.cfg
        self.plug_power = max(self._power(cfg.get(CONF_PLUG_POWER)), 0.0)
        energy = self._energy_kwh(cfg.get(CONF_PLUG_ENERGY))
        if energy is not None:
            self.plug_energy = energy
        self.sources = {
            "reseau": max(self._power(cfg.get(CONF_GRID_POWER), cfg.get(CONF_GRID_INVERT, False)), 0.0),
            "solaire": max(self._power(cfg.get(CONF_SOLAR_POWER), cfg.get(CONF_SOLAR_INVERT, False)), 0.0),
            "batterie": max(self._power(cfg.get(CONF_BATTERY_POWER), cfg.get(CONF_BATTERY_INVERT, False)), 0.0),
        }
        price = self._raw(cfg.get(CONF_PRICE))
        self.price = price[0] if price else 0.0

        self._sample_vehicle()

        p = self.plug_power
        total = sum(self.sources.values())
        if p <= 0:
            self.split = dict.fromkeys(self.sources, 0.0)
        elif total <= 0:
            self.split = {"reseau": p, "solaire": 0.0, "batterie": 0.0}
        else:
            self.split = {k: round(p * v / total, 1) for k, v in self.sources.items()}

    @callback
    def _integrate(self, now: datetime) -> None:
        """Méthode « left » : on cumule la puissance précédente sur l'intervalle écoulé."""
        last, self._last_calc = self._last_calc, now
        # Avant tout le reste : la mesure de capacité compte aussi les trous
        self.meter.step(now, self.plug_power > self._threshold, self._dc_power)
        if last is None:
            return
        dt_s = (now - last).total_seconds()
        if dt_s <= 0 or dt_s > MAX_GAP_S:
            return
        self._integrate_vehicle(dt_s)
        hours = dt_s / 3600
        kwh_g = self.split["reseau"] / 1000 * hours
        kwh_s = self.split["solaire"] / 1000 * hours
        kwh_b = self.split["batterie"] / 1000 * hours
        self.totals["g"] += kwh_g
        self.totals["s"] += kwh_s
        self.totals["b"] += kwh_b
        self.totals["c"] += kwh_g * self.price
        self.totals["x"] += (kwh_s + kwh_b) * self.price

    # ------------------------------------------------------------------
    # Sessions
    # ------------------------------------------------------------------
    def _snapshot(self, when: datetime) -> dict[str, Any]:
        return {
            "t": dt_util.as_local(when).isoformat(),
            **{k: round(v, 4) for k, v in self.totals.items()},
            "e": round(self.plug_energy, 3) if self.plug_energy is not None else None,
        }

    def _cancel_pending(self) -> None:
        if self._pending:
            self._pending()
        self._pending = None
        self._pending_dir = None

    @callback
    def _check_charging(self) -> None:
        threshold = float(self.cfg.get(CONF_THRESHOLD, DEFAULT_THRESHOLD))
        active = self.plug_power > threshold
        if active and not self.charging:
            if self._pending_dir != "on":
                self._cancel_pending()
                self._pending_dir = "on"
                self._active_since = dt_util.utcnow()
                self._pending = async_call_later(self.hass, self.delay_on, self._confirm_on)
            elif self.vehicle_says_charging:
                # La voiture confirme : inutile d'attendre la fin du délai
                self._cancel_pending()
                self._confirm_on(dt_util.utcnow())
        elif not active and self.charging:
            if self._pending_dir != "off":
                self._cancel_pending()
                self._pending_dir = "off"
                self._pending = async_call_later(self.hass, self.delay_off, self._confirm_off)
        elif self._pending:
            self._cancel_pending()

    @callback
    def _confirm_on(self, _now: datetime) -> None:
        self._pending = None
        self._pending_dir = None
        now = dt_util.utcnow()
        self._integrate(now)
        self._sample()
        self.charging = True
        began = self._active_since or now - timedelta(seconds=self.delay_on)
        self._vehicle_session_start(began)
        self.start = self._snapshot(began)
        self.end = None
        self.hass.bus.async_fire(
            EVENT_SESSION_STARTED,
            {
                "entry_id": self.entry.entry_id,
                "name": self.name,
                "start": self.start["t"],
                "power": round(self.plug_power),
                "sources": {k: round(v) for k, v in self.sources.items()},
            },
        )
        self.send("start")
        self._notify()
        self._schedule_save()

    @callback
    def _confirm_off(self, _now: datetime) -> None:
        self._pending = None
        self._pending_dir = None
        now = dt_util.utcnow()
        self._integrate(now)
        self._sample()
        self.charging = False
        self.end = self._snapshot(now - timedelta(seconds=self.delay_off))
        self._clear_stop()
        aimed = self.target_soc is not None
        self._release_limit()
        self._vehicle_session_end(self.session()["energy"])
        self.hass.bus.async_fire(
            EVENT_SESSION_ENDED, {"entry_id": self.entry.entry_id, "name": self.name, **self.session()}
        )
        self.send("end")
        if aimed and self._raw(self.cfg.get(CONF_PLUG_POWER)) is not None:
            # Un niveau était voulu et la charge s'est finie d'elle-même : la prise ne sert plus.
            # Charge complète : elle reste allumée, la voiture peut encore équilibrer ses cellules.
            self.hass.async_create_task(self.async_stop_charge("ended"))
        self._check_advice()
        self._notify()
        self._schedule_save()

    # ------------------------------------------------------------------
    # Heure de fin programmée
    # ------------------------------------------------------------------
    @property
    def has_switch(self) -> bool:
        return bool(self.cfg.get(CONF_PLUG_SWITCH))

    @callback
    def set_stop(self, when: datetime) -> None:
        """Programme la coupure de la prise à l'heure donnée."""
        self.stop_at = dt_util.as_utc(when)
        self._arm_stop()
        self._notify()
        self._schedule_save()

    @callback
    def cancel_stop(self) -> None:
        self._clear_stop()
        self._notify()
        self._schedule_save()

    @callback
    def _clear_stop(self) -> None:
        self.stop_at = None
        if self._stop_unsub:
            self._stop_unsub()
            self._stop_unsub = None

    @callback
    def _arm_stop(self) -> None:
        if self._stop_unsub:
            self._stop_unsub()
            self._stop_unsub = None
        if self.stop_at is None:
            return
        if self.stop_at <= dt_util.utcnow():
            # Heure dépassée (Home Assistant arrêté à ce moment-là) : on coupe maintenant.
            self.hass.async_create_task(self._async_stop_now())
            return
        self._stop_unsub = async_track_point_in_time(self.hass, self._handle_stop_time, self.stop_at)

    @callback
    def _handle_stop_time(self, _now: datetime) -> None:
        self._stop_unsub = None
        self.hass.async_create_task(self._async_stop_now())

    async def _async_stop_now(self) -> None:
        planned = self.stop_at
        self._clear_stop()
        _LOGGER.info("%s : heure de fin atteinte, arrêt de la charge", self.display_name)
        await self.async_stop_charge(
            "end_time", end_time=dt_util.as_local(planned).isoformat() if planned else None
        )
        self._notify()
        self._schedule_save()

    def session(self) -> dict[str, Any]:
        """Valeurs de la session en cours (live) ou de la dernière session."""
        start = self.start
        if not start:
            return {
                "start": None, "end": None, "duration": 0, "energy": 0.0,
                "reseau": 0.0, "solaire": 0.0, "batterie": 0.0, "cout": 0.0, "economie": 0.0,
                **self.vehicle_session(0.0),
            }
        ref = self._snapshot(dt_util.utcnow()) if self.charging else (self.end or start)

        def _diff(key: str, digits: int) -> float:
            a, b = ref.get(key), start.get(key)
            if a is None or b is None:
                return 0.0
            return round(max(float(a) - float(b), 0.0), digits)

        t0 = _parse_dt(start.get("t"))
        t1 = dt_util.now() if self.charging else _parse_dt((self.end or {}).get("t"))
        duration = round((t1 - t0).total_seconds() / 60) if t0 and t1 else 0
        return {
            "start": start.get("t"),
            "end": None if self.charging else (self.end or {}).get("t"),
            "duration": max(duration, 0),
            "energy": _diff("e", 2),
            "reseau": _diff("g", 3),
            "solaire": _diff("s", 3),
            "batterie": _diff("b", 3),
            "cout": _diff("c", 2),
            "economie": _diff("x", 2),
            **self.vehicle_session(_diff("e", 3)),
        }
