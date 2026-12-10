"""Notifications facultatives : panneau de Home Assistant, téléphone, SMS… au choix."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util

from .const import CONF_NOTIFY_ON, CONF_NOTIFY_TARGETS, NOTIFY_EVENTS

_LOGGER = logging.getLogger(__name__)

TEXTS = {
    "fr": {
        "start": "Charge démarrée",
        "end": "Charge terminée",
        "full_advised": "Charge à 100 % conseillée",
        "not_charging": "La charge n'a pas démarré",
        "power": "Puissance",
        "split": "Solaire {s} · batteries {b} · réseau {g}",
        "level": "Batterie",
        "energy": "Énergie",
        "cost": "Coût réseau {c}, économisé {x}",
        "efficiency": "Rendement du chargeur",
        "goal": "Arrêt prévu à {v} %",
        "advice": "{n} charges partielles depuis la dernière charge complète.",
        "check": "La prise est allumée mais rien ne se charge : vérifiez que la voiture est branchée.",
        "skip_not_plugged": "Charge programmée non démarrée : la voiture n'est plus confirmée branchée (elle a peut-être roulé).",
        "skip_target_reached": "Charge programmée non démarrée : la batterie est déjà au niveau voulu.",
        "skip_switch_error": "Charge programmée non démarrée : la prise n'a pas répondu pendant 30 minutes.",
        "skip_end_passed": "Charge programmée non démarrée : Home Assistant était arrêté et l'heure de fin est passée.",
        "skip_too_late": "Charge programmée non démarrée : Home Assistant était arrêté plus de 12 heures après l'heure de début.",
    },
    "en": {
        "start": "Charging started",
        "end": "Charging finished",
        "full_advised": "100% charge advised",
        "not_charging": "Charging did not start",
        "power": "Power",
        "split": "Solar {s} · batteries {b} · grid {g}",
        "level": "Battery",
        "energy": "Energy",
        "cost": "Grid cost {c}, saved {x}",
        "efficiency": "Charger efficiency",
        "goal": "Planned stop at {v}%",
        "advice": "{n} partial charges since the last full charge.",
        "check": "The plug is on but nothing is charging: check that the car is plugged in.",
        "skip_not_plugged": "Scheduled charge not started: the car is no longer confirmed as plugged in (it may have moved).",
        "skip_target_reached": "Scheduled charge not started: the battery is already at the wanted level.",
        "skip_switch_error": "Scheduled charge not started: the plug did not answer for 30 minutes.",
        "skip_end_passed": "Scheduled charge not started: Home Assistant was stopped and the end time has passed.",
        "skip_too_late": "Scheduled charge not started: Home Assistant was stopped more than 12 hours past the start time.",
    },
}


def targets_available(hass: HomeAssistant) -> list[dict[str, str]]:
    """Destinations proposées : chaque téléphone une seule fois, par son entité si elle existe."""
    entities = {s.entity_id: s.name for s in hass.states.async_all("notify")}
    options = [{"value": "notify.persistent_notification", "label": "Home Assistant"}]
    options += [{"value": e, "label": n} for e, n in sorted(entities.items())]
    for service in sorted(hass.services.async_services_for_domain("notify")):
        if service in ("notify", "send_message", "persistent_notification"):
            continue
        twin = f"notify.{service.removeprefix('mobile_app_')}"
        if f"notify.{service}" not in entities and twin not in entities:
            options.append({"value": f"notify.{service}", "label": f"notify.{service}"})
    return options


class NotifyMixin:
    """Envoi des notifications du ChargeTracker."""

    @property
    def _text(self) -> dict[str, str]:
        return TEXTS["fr" if (self.hass.config.language or "").startswith("fr") else "en"]

    def _number(self, value: float, digits: int) -> str:
        text = f"{value:.{digits}f}"
        return text.replace(".", ",") if self._text is TEXTS["fr"] else text

    def _money(self, value: float) -> str:
        currency = self.hass.config.currency
        return f"{self._number(value, 2)} {'€' if currency == 'EUR' else currency}"

    def _message(self, kind: str, reason: str | None = None) -> str:
        t, n = self._text, self._number
        session: dict[str, Any] = self.session()
        lines: list[str] = []
        if kind == "start":
            lines.append(f"{t['power']} : {n(self.plug_power, 0)} W")
            split = {k: f"{n(v, 0)} W" for k, v in self.split.items()}
            lines.append(t["split"].format(s=split["solaire"], b=split["batterie"], g=split["reseau"]))
            if self.soc is not None:
                lines.append(f"{t['level']} : {n(self.soc, 0)} %")
            if self.target_soc is not None:
                lines.append(t["goal"].format(v=n(self.target_soc, 0)))
        elif kind == "end":
            times = [dt_util.parse_datetime(x) if x else None for x in (session["start"], session["end"])]
            if all(times):
                hours, mins = divmod(session["duration"], 60)
                lines.append(f"{times[0]:%d/%m %H:%M} → {times[1]:%H:%M} ({hours} h {mins:02d})")
            if session["soc_start"] is not None and session["soc_end"] is not None:
                lines.append(f"{t['level']} : {n(session['soc_start'], 0)} → {n(session['soc_end'], 0)} %")
            lines.append(f"{t['energy']} : {n(session['energy'], 2)} kWh")
            lines.append(t["split"].format(
                s=n(session["solaire"], 2), b=n(session["batterie"], 2), g=n(session["reseau"], 2)))
            lines.append(t["cost"].format(c=self._money(session["cout"]), x=self._money(session["economie"])))
            if session["efficiency"] is not None:
                lines.append(f"{t['efficiency']} : {n(session['efficiency'], 0)} %")
        elif kind == "full_advised":
            lines.append(t["advice"].format(n=self.partial))
        elif reason:
            lines.append(t.get(f"skip_{reason}", t["check"]))
        else:
            lines.append(t["check"])
        return "\n".join(lines)

    @callback
    def send(self, kind: str, reason: str | None = None) -> None:
        targets = self.cfg.get(CONF_NOTIFY_TARGETS) or []
        if targets and kind in self.cfg.get(CONF_NOTIFY_ON, NOTIFY_EVENTS):
            title = f"{self.display_name} – {self._text[kind]}"
            self.hass.async_create_task(self._async_send(targets, title, self._message(kind, reason)))

    async def _async_send(self, targets: list[str], title: str, message: str) -> None:
        for target in targets:
            try:
                state = self.hass.states.get(target)
                if state is None:
                    domain, _, service = target.partition(".")
                    data = {"title": title, "message": message}
                    await self.hass.services.async_call(domain, service, data, blocking=True)
                    continue
                data = {"entity_id": target, "message": message}
                if int(state.attributes.get("supported_features") or 0) & 1:
                    data["title"] = title
                else:  # un SMS n'a pas de titre
                    data["message"] = f"{title}\n{message}"
                await self.hass.services.async_call("notify", "send_message", data, blocking=True)
            except Exception as err:  # noqa: BLE001 - une destination en panne ne bloque pas les autres
                _LOGGER.warning("%s : notification impossible (%s) : %s", self.display_name, target, err)
