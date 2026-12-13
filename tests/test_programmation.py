"""Heures de la charge programmée, sans Home Assistant (valeurs inventées)."""

import importlib.util
import pathlib
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest

PATH = pathlib.Path(__file__).resolve().parent.parent / "custom_components/ev_charge_tracker/schedule.py"
spec = importlib.util.spec_from_file_location("ev_schedule", PATH)
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)

TZ = ZoneInfo("Europe/Paris")
# Mercredi 14 janvier 2026, 19 h 40
WED = datetime(2026, 1, 14, 19, 40, tzinfo=TZ)
HC = (time(23, 0), time(6, 0))


def test_debut_heure_du_jour_ou_lendemain():
    assert s.resolve_start(WED, time(23, 0)) == WED.replace(hour=23, minute=0)
    assert s.resolve_start(WED, time(7, 15)) == datetime(2026, 1, 15, 7, 15, tzinfo=TZ)


def test_debut_maintenant():
    assert s.resolve_start(WED, None) is None
    # à moins d'une minute, ou déjà passée en date complète : maintenant
    assert s.resolve_start(WED, WED + timedelta(seconds=30)) is None
    assert s.resolve_start(WED, WED - timedelta(hours=2)) is None


def test_debut_date_complete():
    sat = datetime(2026, 1, 17, 0, 0, tzinfo=TZ)
    assert s.resolve_start(WED, sat) == sat
    assert s.resolve_start(WED, sat.replace(tzinfo=None)) == sat  # sans fuseau : heure de la maison
    with pytest.raises(ValueError):
        s.resolve_start(WED, WED + timedelta(days=8))


def test_fin_apres_le_debut():
    start = WED.replace(hour=23, minute=0)
    assert s.resolve_end(WED, start, time(6, 0)) == datetime(2026, 1, 15, 6, 0, tzinfo=TZ)
    # 22 h 30 est avant le début de 23 h : c'est 22 h 30 le lendemain
    assert s.resolve_end(WED, start, time(22, 30)) == datetime(2026, 1, 15, 22, 30, tzinfo=TZ)
    # sans début : comme avant, après maintenant
    assert s.resolve_end(WED, None, time(21, 0)) == WED.replace(hour=21, minute=0)
    assert s.resolve_end(WED, start, None) is None


@pytest.mark.parametrize(
    ("moment", "expected"),
    [
        (datetime(2026, 1, 14, 22, 59, tzinfo=TZ), False),
        (datetime(2026, 1, 14, 23, 0, tzinfo=TZ), True),
        (datetime(2026, 1, 15, 3, 0, tzinfo=TZ), True),
        (datetime(2026, 1, 15, 6, 0, tzinfo=TZ), False),
        (datetime(2026, 1, 17, 14, 0, tzinfo=TZ), True),  # samedi
        (datetime(2026, 1, 18, 23, 30, tzinfo=TZ), True),  # dimanche soir
        (datetime(2026, 1, 19, 5, 0, tzinfo=TZ), True),  # lundi avant 6 h
        (datetime(2026, 1, 19, 9, 0, tzinfo=TZ), False),
    ],
)
def test_heures_creuses_nuit_et_week_end(moment, expected):
    assert s.in_offpeak(moment, *HC, True) is expected


def test_heures_creuses_sans_week_end():
    assert not s.in_offpeak(datetime(2026, 1, 17, 14, 0, tzinfo=TZ), *HC, False)


def test_plage_de_jour():
    noon = (time(12, 0), time(14, 0))
    assert s.in_offpeak(WED.replace(hour=13), *noon, False)
    assert not s.in_offpeak(WED.replace(hour=14), *noon, False)
    assert s.next_offpeak(WED, *noon, False) == datetime(2026, 1, 15, 12, 0, tzinfo=TZ)


def test_prochaines_heures_creuses():
    assert s.next_offpeak(WED, *HC, True) == WED.replace(hour=23, minute=0)
    late = WED.replace(hour=23, minute=30)
    # on y est déjà : le début de la plage, qui ne change pas d'une mesure à l'autre
    assert s.next_offpeak(late, *HC, True) == WED.replace(hour=23, minute=0)
    assert s.next_offpeak(late + timedelta(hours=3), *HC, True) == WED.replace(hour=23, minute=0)
    # week-end seul, dimanche soir : samedi 0 h
    sunday = datetime(2026, 1, 18, 22, 0, tzinfo=TZ)
    assert s.next_offpeak(sunday, None, None, True) == datetime(2026, 1, 17, 0, 0, tzinfo=TZ)
    # vendredi 10 h : 23 h le soir même
    fri = datetime(2026, 1, 16, 10, 0, tzinfo=TZ)
    assert s.next_offpeak(fri, *HC, True) == fri.replace(hour=23)
    # week-end seul : samedi 0 h
    assert s.next_offpeak(fri, None, None, True) == datetime(2026, 1, 17, 0, 0, tzinfo=TZ)


def test_heures_creuses_non_reglees():
    assert s.next_offpeak(WED, None, None, False) is None
    assert s.next_offpeak(WED, time(23, 0), None, False) is None
    assert s.next_offpeak(WED, time(23, 0), time(23, 0), False) is None


def seg(a, b, hc):
    return {"debut": a.isoformat(), "fin": b.isoformat(), "heures_creuses": hc}


def test_plages_lues_dans_le_tarif():
    """Deux plages par jour, plages voisines réunies, début de la plage en cours gardé."""
    d = WED.replace(hour=0, minute=0)
    h = lambda x: d + timedelta(hours=x)  # noqa: E731
    segs = [seg(h(19), h(22.5), False), seg(h(22.5), h(24), True), seg(h(24), h(30), True),
            seg(h(30), h(36), False), seg(h(36), h(38), True), seg(h(38), h(48), False)]
    ranges = s.offpeak_ranges(segs, datetime.fromisoformat)
    assert ranges == [(h(22.5), h(30)), (h(36), h(38))]
    assert s.next_range(h(20), ranges) == h(22.5)
    assert s.next_range(h(25), ranges) == h(22.5)  # en cours : début déjà passé
    assert s.next_range(h(30), ranges) == h(36)  # à la fin exacte : la suivante
    assert s.next_range(h(40), ranges) is None
    # relecture pendant la plage : le premier segment commence « maintenant »
    again = s.offpeak_ranges([seg(h(25), h(30), True), seg(h(30), h(36), False)], datetime.fromisoformat, ranges)
    assert again == [(h(22.5), h(30))]
    # heures du contrat modifiées : la plage à venir prend le nouveau début, même si elle chevauche l'ancienne
    moved = s.offpeak_ranges([seg(h(20), h(23.5), False), seg(h(23.5), h(31), True)], datetime.fromisoformat, ranges)
    assert moved == [(h(23.5), h(31))]
    # une ancienne plage sans rapport ne change rien
    later = s.offpeak_ranges([seg(h(36.5), h(38), True)], datetime.fromisoformat, [(h(22.5), h(30))])
    assert later == [(h(36.5), h(38))]


def test_tarif_sans_heures_creuses():
    assert s.offpeak_ranges([seg(WED, WED + timedelta(days=3), False)], datetime.fromisoformat) == []
    assert s.offpeak_ranges([], datetime.fromisoformat) == []
    assert s.next_range(WED, []) is None


def test_depart_manque():
    start = WED.replace(hour=23, minute=0)
    assert s.check_missed(start + timedelta(minutes=20), start, None) is None
    assert s.check_missed(start + timedelta(hours=2), start, start + timedelta(hours=7)) is None
    assert s.check_missed(start + timedelta(hours=8), start, start + timedelta(hours=7)) == "end_passed"
    assert s.check_missed(start + timedelta(hours=13), start, None) == "too_late"
