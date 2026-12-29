"""Charge programmée : la prise reste coupée jusqu'à l'heure de début choisie.

Complète le moteur (tracker.py). À l'heure dite, le niveau voulu et l'heure de fin
sont appliqués, puis la prise est allumée. La programmation est enregistrée avec le
reste et réarmée après un redémarrage.
"""

from __future__ import annotations

from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import CALLBACK_TYPE, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_call_later, async_track_point_in_time
from homeassistant.util import dt as dt_util

from . import battery, schedule
from .const import (
    CONF_OFFPEAK_END,
    CONF_OFFPEAK_START,
    CONF_OFFPEAK_WEEKEND,
    CONF_PLUG_SWITCH,
    CONF_PRICE,
    EVENT_SCHEDULED_START,
    TARIFF_DOMAIN,
    TARIFF_HOURS,
    TARIFF_REFRESH_S,
    TARIFF_SERVICE,
)

_LOGGER = logging.getLogger(__name__)

RETRY_S = 60


def _time(value: Any):
    return dt_util.parse_time(value) if isinstance(value, str) and value else None


class PlanMixin:
    """Partie « charge programmée » du ChargeTracker."""

    def _init_plan(self) -> None:
        # {"start": ISO UTC, "target": % ou None (100 %), "end": ISO UTC ou None, "require_plugged": bool}
        self.plan: dict[str, Any] | None = None
        self._plan_unsub: CALLBACK_TYPE | None = None
        self._plan_retry_until: datetime | None = None
        self._plan_running = False
        # Plages creuses lues dans Tarifs électricité, s'il est installé
        self._tariff_ranges: list[tuple[datetime, datetime]] = []
        self._tariff_read: datetime | None = None
        self._tariff_busy = False

    # -- Lecture ---------------------------------------------------------
    @property
    def plan_start(self) -> datetime | None:
        return dt_util.parse_datetime(self.plan["start"]) if self.plan else None

    @property
    def plan_end(self) -> datetime | None:
        end = (self.plan or {}).get("end")
        return dt_util.parse_datetime(end) if end else None

    @property
    def scheduled_start(self) -> dict[str, Any] | None:
        """Programmation lisible (heures locales), pour la carte et un pilote."""
        if not self.plan:
            return None
        end = self.plan_end
        return {
            "start": dt_util.as_local(self.plan_start).isoformat(),
            "target_soc": self.plan.get("target"),
            "end_time": dt_util.as_local(end).isoformat() if end else None,
            "require_plugged": bool(self.plan.get("require_plugged")),
            "power": self.plan.get("power"),
        }

    @property
    def plan_energy(self) -> float | None:
        """Énergie estimée à la prise (kWh) pour la charge programmée ; None si inconnue."""
        if not self.plan:
            return None
        goal = self.plan.get("target")
        value = battery.needed(self.soc, 100.0 if goal is None else goal, self._per_percent)
        return round(value, 2) if value is not None else None

    @property
    def plan_power(self) -> float | None:
        """Puissance attendue à la prise (W) : celle apprise, ou celle demandée si elle est plus basse."""
        known = [w for w in ((self.plan or {}).get("power"), self.charge_power) if w]
        return min(known) if self.plan and known else None

    @property
    def plan_minutes(self) -> int | None:
        """Durée estimée (min), avec la puissance de charge apprise ; bornée par l'heure de fin."""
        minutes = battery.minutes(self.plan_energy, self.plan_power)
        start, end = self.plan_start, self.plan_end
        if minutes is not None and start is not None and end is not None:
            minutes = min(minutes, round((end - start).total_seconds() / 60))
        return minutes

    @property
    def _tariff_offpeak(self) -> datetime | None:
        start = schedule.next_range(dt_util.now(), self._tariff_ranges)
        return dt_util.as_local(start) if start else None

    @property
    def offpeak_source(self) -> str | None:
        """D'où viennent les heures creuses : « tariff », « settings », ou rien."""
        if self._tariff_offpeak:
            return "tariff"
        return "settings" if self.next_offpeak else None

    @property
    def next_offpeak(self) -> datetime | None:
        if (start := self._tariff_offpeak) is not None:
            return start
        cfg = self.cfg
        return schedule.next_offpeak(
            dt_util.now(),
            _time(cfg.get(CONF_OFFPEAK_START)),
            _time(cfg.get(CONF_OFFPEAK_END)),
            bool(cfg.get(CONF_OFFPEAK_WEEKEND, False)),
        )

    @callback
    def _refresh_offpeak(self, force: bool = False) -> None:
        """Relit les heures creuses de Tarifs électricité : au démarrage, au changement de prix, puis tous les quarts d'heure."""
        if self._tariff_busy or not self.hass.services.has_service(TARIFF_DOMAIN, TARIFF_SERVICE):
            return
        now = dt_util.utcnow()
        if not force and self._tariff_read and (now - self._tariff_read).total_seconds() < TARIFF_REFRESH_S:
            return
        self._tariff_busy = True
        self._tariff_read = now
        self.entry.async_create_task(self.hass, self._async_read_tariff(), eager_start=False)

    async def _async_read_tariff(self) -> None:
        data: dict[str, Any] = {"heures": TARIFF_HOURS}
        # Plusieurs contrats : celui du capteur de prix choisi ; sinon le premier
        price = er.async_get(self.hass).async_get(self.cfg.get(CONF_PRICE) or "")
        if price is not None and price.platform == TARIFF_DOMAIN and price.config_entry_id:
            data["config_entry_id"] = price.config_entry_id
        before = (self.next_offpeak, self.offpeak_source)
        try:
            answer = await self.hass.services.async_call(
                TARIFF_DOMAIN, TARIFF_SERVICE, data, blocking=True, return_response=True
            )
            self._tariff_ranges = schedule.offpeak_ranges(
                (answer or {}).get("segments") or [], dt_util.parse_datetime, self._tariff_ranges
            )
        except Exception as err:  # noqa: BLE001 - facultatif : les plages déjà lues restent valables
            _LOGGER.debug("%s : heures creuses non lues dans Tarifs électricité (%s)", self.display_name, err)
            return
        finally:
            self._tariff_busy = False
        if (self.next_offpeak, self.offpeak_source) != before:
            self._notify()

    # -- Programmer / annuler --------------------------------------------
    @callback
    def schedule_start(
        self,
        start: datetime,
        target: float,
        end: datetime | None,
        require_plugged: bool,
        power: float | None = None,
    ) -> None:
        """Programme la charge ; la prise est coupée si elle était allumée."""
        self.plan = {
            "start": dt_util.as_utc(start).isoformat(),
            "target": None if target >= 100 else float(target),
            "end": dt_util.as_utc(end).isoformat() if end else None,
            "require_plugged": require_plugged,
            "power": power,
        }
        self._plan_retry_until = None
        self.hass.async_create_task(self.async_stop_charge("schedule"))
        self._arm_plan()
        self._notify()
        self._schedule_save()

    @callback
    def cancel_start(self) -> None:
        self._drop_plan()
        self._notify()
        self._schedule_save()

    @callback
    def _drop_plan(self) -> None:
        self.plan = None
        self._plan_retry_until = None
        if self._plan_unsub:
            self._plan_unsub()
            self._plan_unsub = None

    # -- Armement --------------------------------------------------------
    @callback
    def _arm_plan(self) -> None:
        """Au démarrage ou après une programmation : attend l'heure, ou rattrape un départ manqué."""
        if self._plan_unsub:
            self._plan_unsub()
            self._plan_unsub = None
        start = self.plan_start
        if start is None:
            return
        now = dt_util.utcnow()
        if start > now:
            self._plan_unsub = async_track_point_in_time(self.hass, self._handle_plan_time, start)
            return
        if (reason := schedule.check_missed(now, start, self.plan_end)) is not None:
            _LOGGER.info("%s : départ programmé manqué (%s), abandon", self.display_name, reason)
            self._plan_failed(reason)
            return
        self.hass.async_create_task(self._async_run_plan())

    @callback
    def _handle_plan_time(self, _now: datetime) -> None:
        self._plan_unsub = None
        self.hass.async_create_task(self._async_run_plan())

    # -- Départ ----------------------------------------------------------
    async def _async_run_plan(self) -> None:
        if not self.plan or self._plan_running:
            return
        self._plan_running = True
        try:
            await self._async_try_plan()
        finally:
            self._plan_running = False

    async def _async_try_plan(self) -> None:
        plan = dict(self.plan)
        now = dt_util.utcnow()
        end = self.plan_end
        if end is not None and end <= now:
            self._plan_failed("end_passed")
            return
        if plan.get("require_plugged") and not self.plugged:
            self._plan_failed("not_plugged")
            return
        if self.stopping is not None:
            # La charge précédente finit de s'arrêter : elle doit être coupée avant de repartir
            self._plan_unsub = async_call_later(self.hass, 5, self._handle_plan_time)
            return
        target = plan.get("target")
        level = self.soc
        if target is not None and level is not None and level >= target:
            self._plan_failed("target_reached")
            return
        switch = self.cfg.get(CONF_PLUG_SWITCH)
        state = self.hass.states.get(switch) if switch else None
        if state is not None and state.state == "on":
            # Déjà allumée (par exemple par une automatisation) : on applique les limites
            self._apply_plan()
            return
        # Gardé à part : _apply_plan l'efface avec la programmation
        until = self._plan_retry_until or max(now, self.plan_start) + schedule.RETRY_FOR
        self._plan_retry_until = until
        error: str | None = None
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            error = "indisponible"
        else:
            self._apply_plan(fire=False)  # retire la programmation avant d'allumer
            try:
                await self.hass.services.async_call(
                    "switch", "turn_on", {"entity_id": switch}, blocking=True
                )
            except Exception as err:  # noqa: BLE001 - nouvel essai ci-dessous
                error = str(err)
                self.plan = plan  # remise en attente
                self._plan_retry_until = until
                self.target_soc = None
                self._clear_stop()
                self._release_limit()
                self._changed()
        if error is None:
            self._fire_plan(True, None, plan)
            return
        if now + timedelta(seconds=RETRY_S) < until and (end is None or end > now):
            _LOGGER.warning("%s : prise impossible à allumer (%s), nouvel essai dans 1 min", self.display_name, error)
            self._plan_unsub = async_call_later(self.hass, RETRY_S, self._handle_plan_time)
            return
        self._plan_failed("switch_error")

    @callback
    def _apply_plan(self, fire: bool = True) -> None:
        """La charge commence : le niveau voulu et l'heure de fin prennent effet."""
        plan, end = self.plan, self.plan_end
        if not plan:
            return
        if fire:
            self._fire_plan(True, None)
        self._drop_plan()
        self.target_soc = plan.get("target")
        self.set_power(plan.get("power"))
        if end is not None:
            self.set_stop(end)
        else:
            self._clear_stop()
        self._changed()

    @callback
    def _plan_failed(self, reason: str) -> None:
        self._fire_plan(False, reason)
        self._drop_plan()
        self.send("not_charging", reason)
        self._notify()
        self._schedule_save()

    @callback
    def _fire_plan(self, started: bool, reason: str | None, plan: dict[str, Any] | None = None) -> None:
        plan = plan or self.plan or {}
        start = dt_util.parse_datetime(plan["start"]) if plan.get("start") else None
        self.hass.bus.async_fire(
            EVENT_SCHEDULED_START,
            {
                "entry_id": self.entry.entry_id,
                "name": self.display_name,
                "start": dt_util.as_local(start).isoformat() if start else None,
                "started": started,
                "reason": reason,
            },
        )

    @callback
    def _plan_switched_on(self) -> None:
        """Prise allumée à la main pendant l'attente : la charge programmée démarre plus tôt."""
        if self.plan and not self._plan_running:
            self._apply_plan()
