"""Traductions, actions et boutons « i » : tout existe en français et en anglais."""

import json
import pathlib
import re

BASE = pathlib.Path(__file__).resolve().parent.parent / "custom_components" / "ev_charge_tracker"


def _load(name):
    return json.loads((BASE / name).read_text(encoding="utf-8"))


def _keys(d, prefix=""):
    out = set()
    for k, v in d.items():
        out |= _keys(v, f"{prefix}{k}.") if isinstance(v, dict) else {prefix + k}
    return out


def test_memes_cles():
    assert _keys(_load("translations/fr.json")) == _keys(_load("translations/en.json")) == _keys(_load("strings.json"))


def test_entites_traduites():
    fr = _load("translations/fr.json")["entity"]
    src = (BASE / "sensor.py").read_text(encoding="utf-8")
    keys = set(re.findall(r'(?:key=|_(?:power|percent|total_energy|total_money|session_energy|session_money)\(|"sensor", |_KEY = )"(\w+)"', src))
    assert len(keys) > 30 and keys == set(fr["sensor"]), keys ^ set(fr["sensor"])
    src = (BASE / "binary_sensor.py").read_text(encoding="utf-8")
    assert set(re.findall(r'"binary_sensor", "(\w+)"', src)) == set(fr["binary_sensor"])


def test_champs_traduits():
    const = (BASE / "const.py").read_text(encoding="utf-8")
    sensors = re.findall(r'"(\w+)"', re.search(r"for key in \((.*?)\)", const, re.S).group(1))
    fr = _load("translations/fr.json")
    for step in (fr["config"]["step"]["user"], fr["options"]["step"]["init"]):
        assert {f"vehicle_{k}" for k in sensors} <= set(step["sections"]["vehicle"]["data"])
        assert {"vehicle_cells", "vehicle_module_temps", "vehicle_aux_battery", "vehicle_aux_charging", "vehicle_stop", "vehicle_limit",
                "vehicle_away_level", "vehicle_away_mode"} <= set(step["sections"]["vehicle"]["data"])
        assert {"threshold", "default_target", "max_partial"} <= set(step["sections"]["advanced"]["data"])


def test_actions_traduites():
    names = set(re.findall(r"^(\w+):", (BASE / "services.yaml").read_text(encoding="utf-8"), re.M))
    const = set(re.findall(r'^SERVICE_\w+ = "(\w+)"', (BASE / "const.py").read_text(encoding="utf-8"), re.M))
    assert names == const == set(_load("translations/fr.json")["services"])


def test_carte():
    js = (BASE / "www" / "ev-charge-card.js").read_text(encoding="utf-8")
    fr, en = re.search(r"\n  fr: \{(.*?)\n  \},\n  en: \{(.*?)\n  \},\n", js, re.S).groups()
    help_keys = set(re.findall(r'"(\w+)"', re.search(r"HELP_KEYS = \[(.*?)\]", js).group(1)))
    for block in (fr, en):
        bubbles = re.search(r"help: \{(.*?)\n    \}", block, re.S).group(1)
        assert set(re.findall(r'^\s+(\w+): "', bubbles, re.M)) == help_keys
    for key in help_keys:
        assert f'_ib("{key}")' in js and f'_bubble("{key}")' in js, key
    words = [set(re.findall(r'(?:^|[ ,{])(\w+): "', re.sub(r"help: \{.*?\n    \}", "", x, flags=re.S), re.M)) for x in (fr, en)]
    assert words[0] == words[1], words[0] ^ words[1]
    used = set(re.findall(r'_t\("(\w+)"', js))
    assert used <= words[0], used - words[0]


def test_versions():
    version = _load("manifest.json")["version"]
    assert f'VERSION = "{version}"' in (BASE / "const.py").read_text(encoding="utf-8")
    assert f'CARD_VERSION = "{version}"' in (BASE / "www" / "ev-charge-card.js").read_text(encoding="utf-8")
