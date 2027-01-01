"""Capacité mesurée, sans Home Assistant. Toutes les valeurs sont inventées."""

import importlib.util
import json
import pathlib
from datetime import datetime, timedelta, timezone

import pytest

PATH = pathlib.Path(__file__).resolve().parent.parent / "custom_components/ev_charge_tracker/capacity.py"
spec = importlib.util.spec_from_file_location("ev_capacity", PATH)
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)

T0 = datetime(2026, 1, 10, 22, tzinfo=timezone.utc)
KWH = 10.0  # batterie d'exemple : 10 kWh, donc 0,1 kWh par %


class Car:
    """Joue une charge minute par minute : 2 kW dans la batterie, soit un tiers de % par minute."""

    def __init__(self, level, km=1000):
        self.m, self.now, self.real, self.km = c.CapacityMeter(), T0, float(level), km

    def charge(self, to, fresh=True, silent=0.0, watts=2000, new=KWH, full=99, counted=True):
        self.m.step(self.now, False, None)
        self.now += timedelta(seconds=30)  # délai de confirmation de la charge
        self.real += 30 / 180
        self.m.step(self.now, True, watts)
        self.m.begin(self.now, self.real if fresh else None, self.km, 15)
        minutes = round((to - self.real) * 3)
        for i in range(minutes):
            self.now += timedelta(minutes=1)
            self.real += 1 / 3
            self.m.step(self.now, True, None if i < silent * minutes else watts)
            self.m.level(self.now, round(self.real, 2), 15)
            self.m.moved(self.km)
        self.m.end(self.now, full, new, self.km, counted)
        return self

    def wait(self, hours=1.0, level=None, km=0):
        self.now += timedelta(hours=hours)
        self.real = self.real if level is None else level
        self.km += km
        return self

    def restart(self):
        self.m = c.CapacityMeter(json.loads(json.dumps(self.m.data)))
        return self

    def info(self, new=KWH):
        return self.m.details(self.now, new, self.km)


def test_charge_en_une_fois():
    car = Car(30).charge(100)
    assert car.m.value == pytest.approx(KWH, rel=0.01)
    info = car.info()
    assert info["measures"] == 1 and info["first_estimate"] and info["percent_of_new"] == pytest.approx(100, abs=1)
    assert info["level_start"] == pytest.approx(30, abs=0.5) and info["level_end"] >= 99 and info["battery_temperature"] == 15
    assert info["not_kept"] is None and info["running_from"] is None


def test_charge_en_trois_fois():
    car = Car(30).charge(50).wait()
    assert car.m.value is None and car.info()["running_from"] == pytest.approx(30, abs=0.5)
    car.charge(75).wait(3).charge(100)
    assert car.m.value == pytest.approx(KWH, rel=0.01) and car.info()["measures"] == 1


@pytest.mark.parametrize(("start", "end", "silent", "reason"), [
    (45, 100, 0, "start"), (30, 100, 0.1, "coverage"), (30, 90, 0, None),
])
def test_conditions_non_remplies(start, end, silent, reason):
    car = Car(start).charge(end, silent=silent)
    assert car.m.value is None and car.info()["not_kept"] == reason
    if reason is None:  # arrêtée à 90 % : en attente, puis abandonnée
        assert car.info()["running_from"] and car.wait(25).info()["not_kept"] == "unfinished"


def test_quatre_pour_cent_manquants_acceptes():
    assert Car(30).charge(100, silent=0.04).m.value == pytest.approx(KWH * 0.96, rel=0.02)


@pytest.mark.parametrize("change", [{"km": 12}, {"level": 65}, {"level": 75}, {"hours": 25}])
def test_mesure_abandonnee(change):
    """Trajet, niveau qui a bougé sans être vu, ou plus de 24 heures."""
    car = Car(30).charge(70).wait(**change).charge(100)
    assert car.m.value is None
    assert car.info()["not_kept"] == "start" and car.info()["not_kept_value"] >= 65


def test_trajet_visible_avant_la_charge_suivante():
    assert Car(30).charge(70).wait(km=12).info()["not_kept"] == "unfinished"


def test_nouvelle_mesure_apres_un_trajet():
    car = Car(30).charge(70).wait(level=35, km=40).charge(100)
    assert car.m.value == pytest.approx(KWH, rel=0.01) and car.info()["level_start"] == pytest.approx(35, abs=0.5)


def test_petite_variation_entre_deux_sessions():
    assert Car(30).charge(70).wait(level=69).charge(100).m.value == pytest.approx(KWH, rel=0.03)


def test_niveau_de_depart_ancien():
    """Sans relevé récent, la mesure part du premier relevé de la charge, énergie comprise."""
    car = Car(30).charge(100, fresh=False)
    assert car.m.value == pytest.approx(KWH, rel=0.01)
    assert Car(39.9).charge(100, fresh=False).info()["not_kept"] == "start"


def test_redemarrage_entre_deux_sessions():
    assert Car(30).charge(60).restart().wait().restart().charge(100).m.value == pytest.approx(KWH, rel=0.01)


@pytest.mark.parametrize(("down", "kept"), [(3, True), (40, False)])
def test_redemarrage_pendant_la_charge(down, kept):
    """Le temps d'arrêt compte comme un trou, même court."""
    m = c.CapacityMeter()
    now, level = T0, 30.0
    m.begin(now, level, None, None)
    for i in range(210):
        if i == 60:
            m = c.CapacityMeter(json.loads(json.dumps(m.data)))
            now += timedelta(minutes=down)
            level += down / 3
            m.step(now, True, 2000)
        now += timedelta(minutes=1)
        level = min(level + 1 / 3, 100)
        m.step(now, True, 2000)
        m.level(now, level, None)
    run = m.data["run"]
    assert run["active"] - run["covered"] == down * 60
    m.end(now, 99, KWH, None, True)
    assert (m.value is not None) is kept
    assert kept or m.details(now, KWH, None)["not_kept"] == "coverage"


def test_signe_inverse_et_valeur_impossible():
    assert Car(30).charge(100, watts=-2000).info()["not_kept"] == "coverage"
    car = Car(30).charge(100, watts=6000)
    assert car.m.value is None and car.info()["not_kept"] == "range" and car.info()["not_kept_value"] == pytest.approx(30, rel=0.02)
    assert Car(30).charge(100, watts=6000, new=0).m.value == pytest.approx(30, rel=0.02)


def test_capacite_neuve_inconnue():
    car = Car(30).charge(100, new=0)
    assert car.m.value and car.info(new=0)["percent_of_new"] is None


def test_mediane_des_cinq_dernieres():
    car = Car(30)
    for watts in (1700, 2000, 2000, 2000, 2000, 2300):
        car.charge(100, watts=watts).wait(30, level=30, km=50)
    info = car.info()
    assert info["measures"] == 5 and not info["first_estimate"] and car.m.value == pytest.approx(KWH, rel=0.01)


def test_appoint_apres_une_charge_complete():
    """Une petite reprise à 99 % ne remplace pas le résultat par un reproche."""
    car = Car(30).charge(100).wait(level=99)
    car.charge(100, counted=False)
    assert car.m.value and car.info()["not_kept"] is None
