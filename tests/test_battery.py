"""Calculs de la batterie, sans Home Assistant."""

import importlib.util
import pathlib
from datetime import datetime, timedelta, timezone

import pytest

PATH = pathlib.Path(__file__).resolve().parent.parent / "custom_components/ev_charge_tracker/battery.py"
spec = importlib.util.spec_from_file_location("ev_battery", PATH)
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)

NOW = datetime(2026, 1, 31, tzinfo=timezone.utc)


@pytest.mark.parametrize(
    ("start", "end", "kind"),
    [(40, 80, "partial"), (40, 99, "full"), (None, 100, "full"), (40, 41.5, None),
     (40, None, None), (None, 80, None), (98.5, 99.5, "full"), (50, 45, None)],
)
def test_type_de_charge(start, end, kind):
    assert b.classify(start, end, 99) == kind


def reasons(partial=0, full_days=1, gap=None, max_gap=0, max_partial=10, max_days=30):
    return b.full_charge_reasons(
        partial, NOW - timedelta(days=full_days), None, gap, NOW, max_partial, max_days, max_gap)


def test_conseil_charge_complete():
    assert reasons(9) == []
    assert reasons(10) == ["count"]
    assert reasons(1, 30) == ["days"]
    assert reasons(0, 300) == []  # voiture immobile : pas de rappel
    assert reasons(gap=60, max_gap=50) == ["gap"]
    assert reasons(gap=60) == []
    assert reasons(50, 300, max_partial=0, max_days=0) == []
    assert b.full_charge_reasons(1, None, NOW - timedelta(days=31), None, NOW, 10, 30, 0) == ["days"]


def test_energie_par_pourcent():
    assert b.kwh_per_percent(None, 0) is None
    assert b.kwh_per_percent(None, 8.8) == pytest.approx(0.1)
    assert b.kwh_per_percent(0.07, 8.8) == 0.07


def test_apprentissage():
    assert b.learn(None, 40, 80, 4) == 0.1
    assert b.learn(0.1, 40, 80, 8) == pytest.approx(0.13)
    assert b.learn(0.1, 40, 45, 8) == 0.1  # charge trop courte
    assert b.learn(0.1, None, 80, 8) == 0.1
    assert b.learn(0.1, 40, 80, 0) == 0.1


def test_estimation_et_besoin():
    assert b.estimate(40, 10, 12, 0.1) == pytest.approx(60)
    assert b.estimate(95, 10, 12, 0.1) == 100
    assert b.estimate(40, 12, 10, 0.1) == 40  # compteur remis à zéro
    assert b.estimate(40, 10, 12, None) is None
    assert b.needed(40, 80, 0.1) == pytest.approx(4)
    assert b.needed(90, 80, 0.1) == 0
    assert b.minutes(4, 2000) == 120
    assert b.minutes(4, 0) is None


def test_rendement():
    assert b.efficiency(1.76, 2, 3600, 3600) == 88
    assert b.efficiency(1.76, 2, 1800, 3600) is None  # voiture muette la moitié du temps
    assert b.efficiency(3, 2, 3600, 3600) is None
    assert b.efficiency(0.1, 0.12, 60, 60) is None
