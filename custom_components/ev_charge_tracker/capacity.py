"""Capacité mesurée de la batterie, sans dépendance à Home Assistant (testable seul).

Capacité = énergie entrée dans la batterie ÷ niveau gagné × 100, sur une charge partie de
40 % ou moins et menée jusqu'au bout. La charge peut se faire en plusieurs fois.
"""

from __future__ import annotations

from datetime import datetime
from statistics import median
from typing import Any

# Une petite charge donne un résultat trop variable
MAX_START = 40.0
# Part minimale du temps de charge avec une puissance reçue de la voiture
MIN_COVERAGE = 0.95
# Entre deux sessions, au-delà de cet écart de niveau, de l'énergie est passée sans être vue
MAX_SHIFT = 2.0
MAX_AGE_S = 24 * 3600
# Sans relevé depuis ce délai, l'énergie passée est inconnue
MAX_GAP_S = 600
# Résultats gardés ; en dessous de FIRST, la valeur est une première estimation
KEPT = 5
FIRST = 3
# Part de la capacité neuve jugée plausible, et bornes sans capacité connue (kWh)
PLAUSIBLE = (0.5, 1.2)
LIMITS = (0.3, 300.0)


def _zero() -> dict[str, float]:
    return {"dc": 0.0, "covered": 0.0, "active": 0.0}


def _add(total: dict[str, Any], seconds: float, watts: float | None) -> None:
    """Une puissance nulle ou négative pendant la charge n'est pas une mesure."""
    total["active"] += seconds
    if watts is not None and watts > 0:
        total["covered"] += seconds
        total["dc"] += watts * seconds / 3.6e6


class CapacityMeter:
    """Suit une mesure d'une session à la suivante. `data` est enregistré tel quel."""

    def __init__(self, data: dict[str, Any] | None = None) -> None:
        # run : mesure en cours ; at : dernier calcul, vide hors session ; wait : niveau attendu
        self.data: dict[str, Any] = {"run": None, "at": None, "wait": False, "from": None, "list": [], "why": None}
        self.data.update({k: v for k, v in (data or {}).items() if k in self.data})
        # Rechargé en pleine charge : ce qui a été manqué compte comme un trou
        self._hole = self.data["at"] is not None
        # Énergie passée avant que la session soit confirmée
        self._before = _zero()
        self._seen: datetime | None = None

    # -- Énergie --------------------------------------------------------
    def step(self, now: datetime, active: bool, watts: float | None) -> None:
        """Ajoute l'intervalle écoulé, avec l'état et la puissance d'avant ce calcul."""
        d, run = self.data, self.data["run"]
        if d["at"] is None:
            seconds = (now - self._seen).total_seconds() if self._seen else 0.0
            self._seen = now
            if not active or seconds > MAX_GAP_S:
                self._before = _zero()
            elif seconds > 0:
                _add(self._before, seconds, watts)
            return
        seconds = (now - datetime.fromisoformat(d["at"])).total_seconds()
        if seconds <= 0:
            return
        d["at"] = now.isoformat()
        hole, self._hole = self._hole or seconds > MAX_GAP_S, False
        if run is None:
            return
        if hole:
            run["active"] += seconds
        elif active:
            _add(run, seconds, watts)

    # -- Session --------------------------------------------------------
    def begin(self, now: datetime, level: float | None, km: float | None, temp: float | None) -> None:
        """Début de session ; `level` est vide si le dernier relevé est trop ancien."""
        d, run = self.data, self.data["run"]
        before, self._before = self._before, _zero()
        self._seen = None
        self._hole = False
        d.update(at=now.isoformat(), wait=False)
        d["from"] = None
        if run is not None:
            old = (now - datetime.fromisoformat(run["t0"])).total_seconds() > MAX_AGE_S
            shifted = level is not None and abs(level - run["last"]) > MAX_SHIFT
            if old or shifted or self._drove(km):
                self._drop()
            else:
                for key, value in before.items():
                    run[key] += value
                return
        if level is None:
            d["wait"] = True
        else:
            self._open(now, level, temp, before)

    def level(self, now: datetime, value: float, temp: float | None) -> None:
        """Nouveau relevé du niveau, pendant une session."""
        run = self.data["run"]
        if run is not None and value < run["last"] - MAX_SHIFT:
            self._drop()
            run = None
        if run is not None:
            run["last"] = value
        elif self.data["wait"]:
            self._open(now, value, temp, _zero())

    def moved(self, km: float | None) -> None:
        """Compteur kilométrique lu pendant une session."""
        if self.data["run"] is not None and self._drove(km):
            self._drop()

    def end(self, now: datetime, full_level: float, new_kwh: float, km: float | None, counted: bool) -> None:
        """Fin de session ; `counted` est faux pour un simple essai ou un appoint."""
        d, run = self.data, self.data["run"]
        d.update(at=None, wait=False)
        self._before = _zero()
        if run is None:
            if counted and d["from"] is not None:
                d["why"] = {"reason": "start", "value": d["from"]}
            return
        if run["last"] < full_level:
            run["km"] = km  # la suite peut venir à la prochaine session
            d["why"] = None
            return
        d["run"] = None
        gain = run["last"] - run["from"]
        kwh = run["dc"] / gain * 100 if gain > 0 else 0.0
        low, high = (new_kwh * PLAUSIBLE[0], new_kwh * PLAUSIBLE[1]) if new_kwh > 0 else LIMITS
        if run["active"] <= 0 or run["covered"] / run["active"] < MIN_COVERAGE:
            d["why"] = {"reason": "coverage", "value": None}
        elif not low <= kwh <= high:
            d["why"] = {"reason": "range", "value": round(kwh, 2)}
        else:
            d["why"] = None
            d["list"] = [*d["list"], {
                "t": now.isoformat(), "kwh": round(kwh, 3), "from": run["from"], "to": run["last"], "temp": run["temp"],
            }][-KEPT:]

    def _open(self, now: datetime, level: float, temp: float | None, before: dict[str, float]) -> None:
        self.data["wait"] = False
        self.data["from"] = level
        if level <= MAX_START:
            self.data["why"] = None
            self.data["run"] = {
                "t0": now.isoformat(), "from": level, "last": level, "km": None, "temp": temp, **before,
            }

    def _drove(self, km: float | None) -> bool:
        # km n'est posé qu'en fin de session : en charge, la voiture ne roule pas
        known = (self.data["run"] or {}).get("km")
        return known is not None and km is not None and km > known

    def _drop(self) -> None:
        self.data["run"] = None
        self.data["wait"] = self.data["at"] is not None
        self.data["why"] = {"reason": "unfinished", "value": None}

    # -- Résultat -------------------------------------------------------
    @property
    def value(self) -> float | None:
        kept = [m["kwh"] for m in self.data["list"]]
        return round(median(kept), 2) if kept else None

    def details(self, now: datetime, new_kwh: float, km: float | None) -> dict[str, Any]:
        """Ce que montrent le capteur et la carte."""
        d, run, value = self.data, self.data["run"], self.value
        last = d["list"][-1] if d["list"] else {}
        why = d["why"]
        if run is not None and d["at"] is None:
            if self._drove(km) or (now - datetime.fromisoformat(run["t0"])).total_seconds() > MAX_AGE_S:
                run, why = None, {"reason": "unfinished", "value": None}
        return {
            "measures": len(d["list"]),
            "first_estimate": 0 < len(d["list"]) < FIRST,
            "measured_at": last.get("t"),
            "level_start": last.get("from"),
            "level_end": last.get("to"),
            "battery_temperature": last.get("temp"),
            "percent_of_new": round(value / new_kwh * 100) if value and new_kwh > 0 else None,
            "running_from": run["from"] if run else None,
            "not_kept": None if run else (why or {}).get("reason"),
            "not_kept_value": None if run else (why or {}).get("value"),
        }
