"""Calculs de la batterie du véhicule, sans dépendance à Home Assistant (testables seuls)."""

from __future__ import annotations

from datetime import datetime

# Rendement supposé du chargeur tant qu'aucune charge n'a été mesurée
DEFAULT_EFFICIENCY = 0.88
# En dessous, une session est un essai ou une coupure : elle n'est ni comptée ni apprise
MIN_COUNT_GAIN = 2.0
MIN_LEARN_GAIN = 10.0
# Part minimale de la charge couverte par les mesures de la voiture pour donner un rendement
MIN_COVERAGE = 0.9


def classify(start: float | None, end: float | None, full_level: float) -> str | None:
    """« full », « partial » ou None (gain trop faible ou niveau inconnu)."""
    if end is None:
        return None
    if end >= full_level:
        return "full"
    if start is None or end - start < MIN_COUNT_GAIN:
        return None
    return "partial"


def full_charge_reasons(
    partial: int,
    last_full: datetime | None,
    since: datetime | None,
    cell_gap: float | None,
    now: datetime,
    max_partial: int,
    max_days: int,
    max_gap: float,
) -> list[str]:
    """Raisons de conseiller une charge à 100 %. Un seuil à 0 désactive sa règle."""
    reasons = []
    if max_partial > 0 and partial >= max_partial:
        reasons.append("count")
    ref = last_full or since
    # Une voiture qui ne charge pas n'a pas besoin d'un rappel : au moins une charge partielle.
    if max_days > 0 and partial > 0 and ref and (now - ref).total_seconds() >= max_days * 86400:
        reasons.append("days")
    if max_gap > 0 and cell_gap is not None and cell_gap >= max_gap:
        reasons.append("gap")
    return reasons


def kwh_per_percent(learned: float | None, capacity: float) -> float | None:
    """Énergie à la prise pour gagner 1 % (apprise, sinon déduite de la capacité)."""
    if learned:
        return learned
    return capacity / 100 / DEFAULT_EFFICIENCY if capacity > 0 else None


def learn(previous: float | None, start: float | None, end: float | None, wall_kwh: float) -> float | None:
    """Moyenne glissante de l'énergie par %, sur les charges assez longues et plausibles."""
    if start is None or end is None or end - start < MIN_LEARN_GAIN or wall_kwh <= 0:
        return previous
    value = wall_kwh / (end - start)
    if not 0.005 <= value <= 3:
        return previous
    return round(value if not previous else previous * 0.7 + value * 0.3, 5)


def estimate(
    level: float | None, energy_then: float | None, energy_now: float | None, per_percent: float | None
) -> float | None:
    """Niveau estimé avec l'énergie passée par la prise depuis le dernier relevé."""
    if level is None or energy_then is None or energy_now is None or not per_percent:
        return None
    return min(level + max(energy_now - energy_then, 0.0) / per_percent, 100.0)


def needed(level: float | None, target: float, per_percent: float | None) -> float | None:
    """Énergie à la prise (kWh) pour atteindre l'objectif."""
    if level is None or not per_percent:
        return None
    return max(target - level, 0.0) * per_percent


def minutes(kwh: float | None, watts: float | None) -> int | None:
    if kwh is None or not watts or watts <= 0:
        return None
    return round(kwh * 60000 / watts)


def efficiency(dc_kwh: float, wall_kwh: float, covered_s: float, active_s: float) -> float | None:
    """Rendement du chargeur (%), si la voiture a été mesurée presque toute la charge."""
    if wall_kwh < 0.2 or active_s <= 0 or covered_s / active_s < MIN_COVERAGE:
        return None
    value = dc_kwh / wall_kwh * 100
    return round(value, 1) if 30 <= value <= 100 else None
