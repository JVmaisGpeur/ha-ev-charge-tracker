"""Arrêt en douceur et puissance de charge, pour les voitures qui savent le faire.

- Arrêt : la voiture arrête d'abord la charge, puis la prise est coupée. Si elle n'obéit pas,
  la prise est coupée quand même au bout de STOP_TIMEOUT_S.
- Puissance : tout est exprimé en watts à la prise. Le réglage de la voiture n'y correspond pas
  forcément (pertes du chargeur) : l'écart est appris pour chaque valeur du réglage.

Les deux sont facultatifs : sans ces réglages, la prise est simplement coupée.
"""

from __future__ import annotations

from datetime import datetime
import logging
import math
from typing import Any

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import callback
from homeassistant.helpers.event import async_call_later
from homeassistant.util import dt as dt_util

from .const import (
    CONF_PLUG_POWER,
    CONF_PLUG_SWITCH,
    CONF_VEHICLE_LIMIT,
    CONF_VEHICLE_STOP,
    EVENT_END_TIME_REACHED,
    EVENT_TARGET_REACHED,
)

_LOGGER = logging.getLogger(__name__)

# Fin de charge vue sans interruption pendant ce délai : la prise peut être coupée
STOP_CONFIRM_S = 5
# La voiture n'a pas obéi : la prise est coupée quand même
STOP_TIMEOUT_S = 30
STOP_RETRY_S = 30
# Un arrêt interrompu par une longue panne de Home Assistant n'a plus de sens
STOP_FORGET_S = 3600

# Une puissance est stable ce délai après un changement de réglage
LIMIT_SETTLE_S = 30
LIMIT_RETRY_S = 15
# La voiture garde un autre réglage (plafond choisi à la main, par exemple) : on n'insiste pas
LIMIT_TRIES = 3
LEARN_EVERY_S = 60
# Écart plausible entre la prise et le réglage : au-delà, la voiture ne suit pas ou finit sa charge
LEARN_RATIO = (0.7, 1.6)
# Près de la fin, la voiture ralentit d'elle-même : rien à apprendre
LEARN_MAX_SOC = 90
MAX_CHOICES = 8


def settings(limits: list[float] | None) -> list[float]:
    """Valeurs possibles du réglage (W), 100 au plus."""
    if not limits:
        return []
    low, high, step = limits
    count = int((high - low) / step + 1e-6)
    skip = max(1, math.ceil(count / 100))
    values = [low + i * step for i in range(0, count + 1, skip)]
    if values[-1] < high:
        values.append(high)
    return [round(v, 1) for v in values if v > 0]


def plug_watts(setting: float, learned: dict[str, float]) -> float:
    """Puissance à la prise pour un réglage : apprise, sinon déduite du réglage appris le plus proche."""
    if (exact := learned.get(f"{setting:g}")) is not None:
        return exact
    if not learned:
        return setting
    near = min(learned, key=lambda k: abs(float(k) - setting))
    return setting * learned[near] / float(near)


def choose(power: float, limits: list[float] | None, learned: dict[str, float]) -> float | None:
    """Réglage le plus haut qui ne dépasse pas la puissance demandée à la prise ; None si aucun."""
    fits = [s for s in settings(limits) if plug_watts(s, learned) <= power * 1.02]
    return max(fits) if fits else None


class ControlMixin:
    """Partie « commande de la voiture » du ChargeTracker."""

    _CONTROL = (
        "stopping", "last_stop", "power_wish", "limit_setting", "limit_before", "limit_map",
        "limit_entity", "limit_range",
    )

    def _init_control(self) -> None:
        # Arrêt en cours : {"reason": "user|target|end_time|schedule|ended", "since": ISO, ...}
        self.stopping: dict[str, Any] | None = None
        self.last_stop: dict[str, Any] | None = None
        self._cutting = False
        self._stop_confirm_unsub = None
        self._stop_timeout_unsub = None
        # Puissance voulue à la prise (W) et réglage correspondant de la voiture (W)
        self.power_wish: float | None = None
        self.limit_setting: float | None = None
        # Réglage trouvé avant d'y toucher : remis à la fin de la charge
        self.limit_before: float | None = None
        # Réglage -> puissance mesurée à la prise, valable pour cette entité seulement
        self.limit_map: dict[str, float] = {}
        self.limit_entity: str | None = None
        self.limit_range: list[float] | None = None
        self.power_followed: bool | None = None
        self._limit_value: float | None = None
        self._limit_factor = 1.0
        self._limit_at: datetime | None = None
        self._limit_tried: datetime | None = None
        self._limit_tries = 0
        self._limit_learned: datetime | None = None

    def _control_data(self) -> dict[str, Any]:
        return {key: getattr(self, key) for key in self._CONTROL}

    def _control_load(self, data: dict[str, Any]) -> None:
        for key in self._CONTROL:
            if key in data:
                setattr(self, key, data[key])

    @callback
    def _control_start(self) -> None:
        """Au démarrage : oublie ce qui venait d'un autre réglage, reprend un arrêt interrompu."""
        entity_id = self.cfg.get(CONF_VEHICLE_LIMIT)
        if self.limit_entity != entity_id:
            self.limit_entity = entity_id
            self.limit_map = {}
            self.limit_range = self.power_wish = self.limit_setting = self.limit_before = None
        self._read_limit()  # puissances possibles connues dès le démarrage
        if self.stopping is None:
            return
        since = dt_util.parse_datetime(str(self.stopping.get("since")))
        if since is None or (dt_util.utcnow() - since).total_seconds() > STOP_FORGET_S:
            self.stopping = None
        else:
            self._arm_stop_timeout(STOP_TIMEOUT_S)

    @callback
    def _control_unload(self) -> None:
        self._cancel_stop_timers()

    # -- Prise -----------------------------------------------------------
    def _plug_state(self) -> str | None:
        """« on », « off », ou None si la prise est absente ou ne répond pas."""
        switch = self.cfg.get(CONF_PLUG_SWITCH)
        state = self.hass.states.get(switch) if switch else None
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return None
        return state.state

    # -- Arrêt en douceur ------------------------------------------------
    @property
    def has_car_stop(self) -> bool:
        return bool(self.cfg.get(CONF_VEHICLE_STOP))

    def _car_can_stop(self) -> bool:
        # Un bouton jamais utilisé est « unknown » : il répond quand même
        state = self.hass.states.get(self.cfg.get(CONF_VEHICLE_STOP) or "")
        return state is not None and state.state != STATE_UNAVAILABLE

    async def async_stop_charge(self, reason: str, **info: Any) -> None:
        """Arrête la voiture, puis coupe la prise. Un second appel de l'utilisateur coupe tout de suite."""
        if self._plug_state() != "on":
            return
        if self.stopping is not None:
            if reason == "user":
                await self._async_cut("forced")
            return
        self.stopping = {"reason": reason, "since": dt_util.utcnow().isoformat(), **info}
        if self.plug_power <= self._threshold or not self._car_can_stop():
            await self._async_cut("direct")
            return
        self._arm_stop_timeout(STOP_TIMEOUT_S)
        self._notify()
        self._schedule_save()
        try:
            await self.hass.services.async_call(
                "button", "press", {"entity_id": self.cfg[CONF_VEHICLE_STOP]}, blocking=True
            )
        except Exception as err:  # noqa: BLE001 - la prise reste le moyen sûr
            _LOGGER.warning("%s : arrêt par la voiture impossible (%s), prise coupée", self.display_name, err)
            await self._async_cut("refused")

    @callback
    def _check_stopping(self) -> None:
        """La voiture a-t-elle fini ? Il faut une vraie mesure : une prise muette ne prouve rien."""
        if self.stopping is None or self._cutting or self.stopping.get("retry"):
            return
        ended = (
            self._raw(self.cfg.get(CONF_PLUG_POWER)) is not None
            and self.plug_power <= self._threshold
            and not self.vehicle_says_charging
        )
        if ended and self._stop_confirm_unsub is None:
            self._stop_confirm_unsub = async_call_later(self.hass, STOP_CONFIRM_S, self._handle_car_stopped)
        elif not ended and self._stop_confirm_unsub is not None:
            self._stop_confirm_unsub()
            self._stop_confirm_unsub = None

    @callback
    def _handle_car_stopped(self, _now: datetime) -> None:
        self._stop_confirm_unsub = None
        self.hass.async_create_task(self._async_cut("car"))

    @callback
    def _arm_stop_timeout(self, seconds: float) -> None:
        if self._stop_timeout_unsub:
            self._stop_timeout_unsub()
        self._stop_timeout_unsub = async_call_later(self.hass, seconds, self._handle_stop_timeout)

    @callback
    def _handle_stop_timeout(self, _now: datetime) -> None:
        self._stop_timeout_unsub = None
        if self.stopping is None:
            return
        state = self._plug_state()
        if state == "off":
            self._stop_finished()
        elif state is None:  # prise injoignable : dès qu'elle répond, elle est coupée
            self._arm_stop_timeout(STOP_RETRY_S)
        else:
            if not self.stopping.get("retry"):
                _LOGGER.warning(
                    "%s : la voiture n'a pas confirmé l'arrêt en %s s, prise coupée",
                    self.display_name, STOP_TIMEOUT_S,
                )
            self.hass.async_create_task(self._async_cut("timeout"))

    @callback
    def _cancel_stop_timers(self) -> None:
        for name in ("_stop_confirm_unsub", "_stop_timeout_unsub"):
            if unsub := getattr(self, name):
                unsub()
                setattr(self, name, None)

    async def _async_cut(self, result: str) -> None:
        info = self.stopping
        if info is None or self._cutting:
            return
        self._cutting = True
        self._cancel_stop_timers()
        result = info.setdefault("result", result)
        try:
            await self.hass.services.async_call(
                "switch", "turn_off", {"entity_id": self.cfg[CONF_PLUG_SWITCH]}, blocking=True
            )
        except Exception as err:  # noqa: BLE001 - nouvel essai plus tard
            _LOGGER.warning("%s : prise impossible à couper (%s), nouvel essai", self.display_name, err)
            if self.stopping is not None:
                info["retry"] = True
                self._arm_stop_timeout(STOP_RETRY_S)
            return
        finally:
            self._cutting = False
        self._stop_finished(info, result)

    @callback
    def _stop_finished(self, info: dict[str, Any] | None = None, result: str = "manual") -> None:
        """Prise coupée : par nous (info), ou à la main pendant l'attente."""
        self._cancel_stop_timers()
        info = info or self.stopping
        self.stopping = None
        if info is None:
            return
        self.last_stop = {
            "reason": info["reason"], "result": result, "at": dt_util.utcnow().isoformat(),
        }
        common = {"entry_id": self.entry.entry_id, "name": self.display_name, "car_stopped": result == "car"}
        if info["reason"] == "target":
            data = {key: info.get(key) for key in ("target", "level", "estimated")}
            self.hass.bus.async_fire(EVENT_TARGET_REACHED, {**common, **data})
        elif info["reason"] == "end_time":
            self.hass.bus.async_fire(EVENT_END_TIME_REACHED, {**common, "end_time": info.get("end_time")})
        self._notify()
        self._schedule_save()

    # -- Puissance -------------------------------------------------------
    @property
    def has_limit(self) -> bool:
        return bool(self.cfg.get(CONF_VEHICLE_LIMIT))

    @property
    def charge_powers(self) -> list[int]:
        """Puissances possibles à la prise (W), la dernière étant le maximum ; 8 au plus."""
        values = settings(self.limit_range) if self.has_limit else []
        if len(values) > MAX_CHOICES:
            last = len(values) - 1
            values = [values[round(i * last / (MAX_CHOICES - 1))] for i in range(MAX_CHOICES)]
        return [round(plug_watts(v, self.limit_map)) for v in values]

    def power_too_low(self, power: float) -> bool:
        return bool(settings(self.limit_range)) and choose(power, self.limit_range, self.limit_map) is None

    @callback
    def set_power(self, power: float | None) -> None:
        """Puissance voulue à la prise pour la charge en cours ou à venir ; None = sans limite."""
        if not self.has_limit:
            return
        self.power_wish = power
        self.limit_setting = None
        self.power_followed = None
        self._limit_tried = None
        self._limit_tries = 0
        self._check_limit(dt_util.utcnow())
        self._notify()
        self._schedule_save()

    @callback
    def _release_limit(self) -> None:
        """Charge finie : le réglage de la voiture revient à ce qu'il était."""
        self.power_wish = self.limit_setting = self.power_followed = None
        self._limit_tried = None
        self._limit_tries = 0

    def _read_limit(self) -> float | None:
        """Réglage actuel (W) ; retient aussi ses bornes, lisibles même quand la voiture dort."""
        state = self.hass.states.get(self.cfg.get(CONF_VEHICLE_LIMIT) or "")
        if state is None:
            return None
        unit = state.attributes.get("unit_of_measurement")
        if unit not in (None, "W", "kW"):
            return None
        self._limit_factor = factor = 1000.0 if unit == "kW" else 1.0
        try:
            low, high, step = (float(state.attributes[key]) * factor for key in ("min", "max", "step"))
            if high > low and step > 0:
                self.limit_range = [low, high, step]
        except (KeyError, TypeError, ValueError):
            pass
        raw = self._raw(state.entity_id)
        return round(raw[0] * factor, 1) if raw and math.isfinite(raw[0]) else None

    @callback
    def _check_limit(self, now: datetime) -> None:
        """Applique la puissance voulue, la retire après la charge, et apprend l'écart avec la prise."""
        if not self.has_limit or (value := self._read_limit()) is None:
            return
        if self.power_wish is not None:
            if self._plug_state() != "on" or self.stopping is not None:
                return
            if self.limit_setting is None:
                choices = settings(self.limit_range)
                self.limit_setting = choose(self.power_wish, self.limit_range, self.limit_map) or (
                    choices[0] if choices else self.power_wish
                )
            if self.limit_before is None:
                self.limit_before = value
            if self.charging:
                self.vs["limited"] = True
            self._write_limit(value, self.limit_setting, now)
        elif self.limit_before is not None:
            if abs(value - self.limit_before) < 1 or self._limit_tries >= LIMIT_TRIES:
                self.limit_before = None
            else:
                self._write_limit(value, self.limit_before, now)
        if value != self._limit_value:
            self._limit_value, self._limit_at = value, now
            self.power_followed = None
            return
        self._learn_limit(value, now)

    @callback
    def _write_limit(self, current: float, wanted: float, now: datetime) -> None:
        if abs(current - wanted) < 1 or self._limit_tries >= LIMIT_TRIES:
            return
        if self._limit_tried and (now - self._limit_tried).total_seconds() < LIMIT_RETRY_S:
            return
        self._limit_tried = now
        self._limit_tries += 1
        self.hass.async_create_task(self._async_write_limit(wanted))

    async def _async_write_limit(self, watts: float) -> None:
        try:
            await self.hass.services.async_call(
                "number", "set_value",
                {"entity_id": self.cfg[CONF_VEHICLE_LIMIT], "value": round(watts / self._limit_factor, 3)},
                blocking=True,
            )
        except Exception as err:  # noqa: BLE001 - nouvel essai au prochain calcul
            _LOGGER.warning("%s : puissance de charge non réglée (%s)", self.display_name, err)

    @callback
    def _learn_limit(self, value: float, now: datetime) -> None:
        if value <= 0 or not self.charging or self.stopping is not None or self._limit_at is None:
            return
        if self.plug_power <= self._threshold or (now - self._limit_at).total_seconds() < LIMIT_SETTLE_S:
            return
        # Mesure envoyée après la stabilisation, pas la dernière d'avant le changement
        plug = self.hass.states.get(self.cfg.get(CONF_PLUG_POWER) or "")
        if plug is None or (plug.last_reported - self._limit_at).total_seconds() < LIMIT_SETTLE_S / 2:
            return
        self.power_followed = self.plug_power <= plug_watts(value, self.limit_map) * 1.25 + 50
        if self._limit_learned and (now - self._limit_learned).total_seconds() < LEARN_EVERY_S:
            return
        level = self.soc
        low, high = LEARN_RATIO
        if (level is not None and level >= LEARN_MAX_SOC) or not low <= self.plug_power / value <= high:
            return
        self._limit_learned = now
        key = f"{value:g}"
        old = self.limit_map.get(key)
        self.limit_map[key] = round(self.plug_power if old is None else old + 0.2 * (self.plug_power - old), 1)
