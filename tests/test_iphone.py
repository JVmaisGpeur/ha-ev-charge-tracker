"""Lecture sur iPhone (moteur de Safari) : une mesure qui arrive ne déplace ni la page ni la fenêtre.

Lancé dans la CI ; ignoré ici si le moteur n'est pas installé.
"""

from __future__ import annotations

import pathlib

import pytest

api = pytest.importorskip("playwright.sync_api")
ICI = pathlib.Path(__file__).resolve().parent
CARTE = ICI.parent / "custom_components/ev_charge_tracker/www/ev-charge-card.js"


@pytest.fixture
def page():
    with api.sync_playwright() as p:
        moteur = p.webkit.launch()
        vue = moteur.new_context(**p.devices["iPhone 13"]).new_page()
        vue.set_content((ICI / "page_iphone.html").read_text(encoding="utf-8"))
        vue.add_script_tag(path=str(CARTE), type="module")
        vue.evaluate("pose()")
        yield vue
        moteur.close()


@pytest.mark.parametrize("depart", [200, 700, 99999])
def test_la_page_ne_bouge_pas(page, depart):
    r = page.evaluate(f"lecture({depart})")
    assert not r["errs"] and r["debut"] > 0 and r["sauts"] == 0, r


def test_seul_ce_qui_change_est_refait(page):
    r = page.evaluate("""() => {
      const garde = ['.title', '.donut', '[data-ask]', '.tabs'].map(q), niveau = q('.soc');
      pose1('sensor.prise', 1234); carte.hass = hass();
      return [garde.every((e) => e.isConnected), niveau.isConnected, texte('.power')];
    }""")
    assert r == [True, True, "1234W"]


def test_details_et_touche_retour(page):
    r = page.evaluate("""async () => {
      q('[data-details]').click();
      const d = q('dialog.details'), zone = q('.details-body'), b = q('.bk');
      const avant = [d.open, b.textContent, getComputedStyle(b).backgroundColor, b.offsetHeight >= 48, zone.scrollHeight > zone.clientHeight];
      const lu = await lecture(150, zone);
      b.click();
      return [avant, lu.debut > 0, lu.sauts, d.open, lu.errs.length];
    }""")
    assert r == [[True, "← Carte de la voiture", "rgb(26, 115, 232)", True, True], True, 0, False, 0]


def test_capacite_et_recharge_12_v(page):
    r = page.evaluate("""() => {
      const lu = () => texte('[data-p=battery]'), out = [];
      out.push(lu().includes('Capacité mesurée : 9,6 kWh, environ 96 % du neuf'), lu().includes('Première estimation (1 sur 3)'), lu().includes('Recharge de la 12 V : 14,40 V'));
      const vide = { measures: 0, percent_of_new: null, running_from: null, not_kept: null };
      pose1(CAPA, 'unknown', vide); carte.hass = hass(); out.push(lu().includes('Pas encore mesurée'));
      pose1(CAPA, 'unknown', { ...vide, not_kept: 'start', not_kept_value: 52.4 }); carte.hass = hass(); out.push(lu().includes('partie de 52 %'));
      pose1(CAPA, 'unknown', { ...vide, running_from: 31 }); carte.hass = hass(); out.push(lu().includes('en cours depuis 31 %'));
      pose1(NIVEAU, 44, { ...S[NIVEAU].attributes, aux_charging: false }); carte.hass = hass(); out.push(lu().includes('Batterie 12 V : 14,40 V'));
      delete S[CAPA]; carte.hass = hass(); out.push(!lu().includes('Capacité'));
      return [out, errs.length];
    }""")
    assert r == [[True] * 8, 0]


def test_saisie_annulee_puis_refaite(page):
    """Le curseur déplacé puis abandonné reprend la bonne valeur."""
    r = page.evaluate("""() => {
      q('[data-edit-end]').click();
      const c = q('[data-target]'); c.value = 55; c.dispatchEvent(new Event('input', { bubbles: true }));
      q('[data-cancel]').click(); q('[data-edit-end]').click();
      const n = [q('[data-target]').value, texte('[data-target-out]')];
      q('[data-level="80"]').click();
      return [...n, q('[data-target]').value];
    }""")
    assert r == ["100", "100 %", "80"]
