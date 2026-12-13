"""Heures de la charge programmée, sans Home Assistant.

Toutes les dates sont « avec fuseau » et dans l'heure locale de la maison.
"""

from __future__ import annotations

from datetime import datetime, time, timedelta

# Une heure de début plus proche que cela vaut « maintenant »
NOW_MARGIN = timedelta(minutes=1)
# Une programmation ne va pas au-delà
MAX_AHEAD = timedelta(days=7)
# Départ manqué (Home Assistant arrêté) : au-delà de ce retard, on abandonne
MAX_LATE = timedelta(hours=12)
# Prise indisponible au départ : nouvel essai pendant ce délai
RETRY_FOR = timedelta(minutes=30)


def next_occurrence(after: datetime, when: time) -> datetime:
    """Première occurrence de l'heure strictement après « after »."""
    target = after.replace(hour=when.hour, minute=when.minute, second=when.second, microsecond=0)
    return target if target > after else target + timedelta(days=1)


def resolve_start(now: datetime, value: time | datetime | None) -> datetime | None:
    """Heure de début demandée → date, ou None pour « maintenant »."""
    if value is None:
        return None
    if isinstance(value, datetime):
        start = value if value.tzinfo else value.replace(tzinfo=now.tzinfo)
        start = start.astimezone(now.tzinfo)
    else:
        start = next_occurrence(now, value)
    if start - now < NOW_MARGIN:
        return None
    if start - now > MAX_AHEAD:
        raise ValueError("too_far")
    return start


def resolve_end(now: datetime, start: datetime | None, value: time | None) -> datetime | None:
    """Heure de fin : la première occurrence après le début (ou après maintenant)."""
    if value is None:
        return None
    return next_occurrence(start or now, value)


def in_offpeak(moment: datetime, start: time | None, end: time | None, weekend: bool) -> bool:
    """Vrai si le moment tombe dans les heures creuses réglées."""
    if weekend and moment.weekday() >= 5:
        return True
    if start is None or end is None or start == end:
        return False
    t = moment.time().replace(tzinfo=None)
    if start < end:
        return start <= t < end
    return t >= start or t < end  # la plage passe minuit


def next_offpeak(now: datetime, start: time | None, end: time | None, weekend: bool) -> datetime | None:
    """Début des prochaines heures creuses ; None si non réglées.

    Pendant les heures creuses : leur dernier début connu, déjà passé. La valeur reste donc
    la même toute la plage, au lieu de changer (et d'être enregistrée) à chaque mesure.
    """
    daily = start is not None and end is not None and start != end
    if not daily and not weekend:
        return None
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    candidates = []
    for days in range(-2, 8):
        day = midnight + timedelta(days=days)
        if daily:
            candidates.append(day.replace(hour=start.hour, minute=start.minute))
        if weekend and day.weekday() == 5:
            candidates.append(day)
    if in_offpeak(now, start, end, weekend):
        return max(c for c in candidates if c <= now)
    return min(c for c in candidates if c > now)


def offpeak_ranges(
    segments: list[dict], parse, known: list[tuple[datetime, datetime]] | None = None
) -> list[tuple[datetime, datetime]]:
    """Plages creuses (début, fin) des segments de prix à venir, les plages qui se touchent réunies.

    Le premier segment commence à l'heure de la lecture : si la plage en cours est déjà connue
    (« known »), son début est gardé, pour que la valeur ne change pas à chaque lecture.
    """
    out: list[tuple[datetime, datetime]] = []
    for seg in segments:
        if not seg.get("heures_creuses"):
            continue
        start, end = parse(seg["debut"]), parse(seg["fin"])
        if start is None or end is None or end <= start:
            continue
        if out and start <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], end))
        else:
            out.append((start, end))
    if out and out[0][0] == parse(segments[0]["debut"]):  # plage déjà commencée à la lecture
        first = out[0][0]
        for start, end in known or []:
            if start <= first <= end:
                out[0] = (start, out[0][1])
                break
    return out


def next_range(now: datetime, ranges: list[tuple[datetime, datetime]]) -> datetime | None:
    """Début de la plage en cours (déjà passé) ou de la prochaine ; None sans plage à venir."""
    return min((start for start, end in ranges if end > now), default=None)


def check_missed(now: datetime, start: datetime, end: datetime | None) -> str | None:
    """Départ passé pendant un arrêt : raison d'abandon, ou None pour démarrer tout de suite."""
    if end is not None and end <= now:
        return "end_passed"
    if now - start > MAX_LATE:
        return "too_late"
    return None
