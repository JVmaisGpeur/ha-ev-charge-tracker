"""Assistant de configuration du Suivi de recharge VE."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers import selector
from homeassistant.util import slugify

from .const import (
    CONF_AWAY_LEVEL,
    CONF_AWAY_MODE,
    CONF_BATTERY_INVERT,
    CONF_BATTERY_POWER,
    CONF_CAPACITY,
    CONF_DEFAULT_TARGET,
    CONF_DELAY_OFF,
    CONF_FULL_LEVEL,
    CONF_MAX_DAYS,
    CONF_MAX_GAP,
    CONF_MAX_PARTIAL,
    CONF_OFFPEAK_END,
    CONF_OFFPEAK_START,
    CONF_OFFPEAK_WEEKEND,
    CONF_VEHICLE_AUX_CHARGING,
    CONF_VEHICLE_CHARGING,
    CONF_VEHICLE_INVERT,
    CONF_VEHICLE_LIMIT,
    CONF_VEHICLE_STOP,
    DEFAULT_CAPACITY,
    DEFAULT_FULL_LEVEL,
    DEFAULT_MAX_DAYS,
    DEFAULT_MAX_GAP,
    DEFAULT_MAX_PARTIAL,
    DEFAULT_NOTIFY_TARGETS,
    DEFAULT_TARGET,
    NOTIFY_EVENTS,
    SECTION_ADVANCED,
    SECTION_NOTIFY,
    SECTION_VEHICLE,
    VEHICLE_DETAILS,
    VEHICLE_SENSORS,
    CONF_DELAY_ON,
    CONF_DISPLAY_NAME,
    CONF_GRID_INVERT,
    CONF_GRID_POWER,
    CONF_IMAGE,
    CONF_NAME,
    CONF_NOTIFY_ON,
    CONF_NOTIFY_TARGETS,
    CONF_PLUG_ENERGY,
    CONF_PLUG_POWER,
    CONF_PLUG_SWITCH,
    CONF_PRICE,
    CONF_SOLAR_INVERT,
    CONF_SOLAR_POWER,
    CONF_THRESHOLD,
    DEFAULT_DELAY_OFF,
    DEFAULT_DELAY_ON,
    DEFAULT_NAME,
    DEFAULT_THRESHOLD,
    DOMAIN,
)
from .notifications import targets_available

_SENSOR = selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor"))
_SENSORS = selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor", multiple=True))
_BOOL = selector.BooleanSelector()


def _image_selector() -> selector.Selector:
    """Sélecteur de média limité aux images (envoi possible depuis l'appareil)."""
    try:
        return selector.MediaSelector(selector.MediaSelectorConfig(accept=["image/*"]))
    except Exception:  # noqa: BLE001 - versions sans filtre « accept »
        return selector.MediaSelector(selector.MediaSelectorConfig())


def _number(maximum: int, unit: str, minimum: int = 0, step: float = 1) -> selector.NumberSelector:
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=minimum, max=maximum, step=step, unit_of_measurement=unit,
            mode=selector.NumberSelectorMode.BOX,
        )
    )


def _vehicle_schema() -> vol.Schema:
    """Capteurs de la voiture connectée, tous facultatifs."""
    fields: dict = {vol.Optional(conf): _SENSOR for conf in VEHICLE_SENSORS.values()}
    fields.update({vol.Optional(conf): _SENSORS for conf in VEHICLE_DETAILS.values()})
    fields[vol.Optional(CONF_VEHICLE_AUX_CHARGING, default=False)] = _BOOL
    fields[vol.Optional(CONF_VEHICLE_CHARGING)] = selector.EntitySelector(
        selector.EntitySelectorConfig(domain="binary_sensor")
    )
    fields[vol.Optional(CONF_VEHICLE_INVERT, default=False)] = _BOOL
    fields[vol.Optional(CONF_VEHICLE_STOP)] = selector.EntitySelector(
        selector.EntitySelectorConfig(domain="button")
    )
    fields[vol.Optional(CONF_VEHICLE_LIMIT)] = selector.EntitySelector(
        selector.EntitySelectorConfig(domain="number")
    )
    fields[vol.Optional(CONF_AWAY_LEVEL)] = selector.EntitySelector(
        selector.EntitySelectorConfig(domain="number")
    )
    fields[vol.Optional(CONF_AWAY_MODE)] = selector.EntitySelector(
        selector.EntitySelectorConfig(domain=["select", "input_select", "switch", "input_boolean"])
    )
    return vol.Schema(fields)


def _advanced_schema() -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_THRESHOLD, default=DEFAULT_THRESHOLD): _number(10000, "W"),
            vol.Required(CONF_DELAY_ON, default=DEFAULT_DELAY_ON): _number(3600, "s"),
            vol.Required(CONF_DELAY_OFF, default=DEFAULT_DELAY_OFF): _number(3600, "s"),
            vol.Required(CONF_DEFAULT_TARGET, default=DEFAULT_TARGET): _number(100, "%", 1),
            vol.Required(CONF_CAPACITY, default=DEFAULT_CAPACITY): _number(200, "kWh", 0, 0.1),
            vol.Required(CONF_MAX_PARTIAL, default=DEFAULT_MAX_PARTIAL): _number(100, "charges"),
            vol.Required(CONF_MAX_DAYS, default=DEFAULT_MAX_DAYS): _number(365, "d"),
            vol.Required(CONF_MAX_GAP, default=DEFAULT_MAX_GAP): _number(1000, "mV"),
            vol.Required(CONF_FULL_LEVEL, default=DEFAULT_FULL_LEVEL): _number(100, "%", 80),
            vol.Optional(CONF_OFFPEAK_START): selector.TimeSelector(),
            vol.Optional(CONF_OFFPEAK_END): selector.TimeSelector(),
            vol.Optional(CONF_OFFPEAK_WEEKEND, default=False): _BOOL,
        }
    )


def _flatten(user_input: dict[str, Any]) -> dict[str, Any]:
    """Les sections ne servent qu'à l'affichage : tout est enregistré à plat, comme en 1.3."""
    data = dict(user_input)
    for name in (SECTION_VEHICLE, SECTION_NOTIFY, SECTION_ADVANCED):
        data.update(data.pop(name, None) or {})
    return data


def _nest(flat: dict[str, Any]) -> dict[str, Any]:
    data = dict(flat)
    for name, schema in (
        (SECTION_VEHICLE, _vehicle_schema()),
        (SECTION_NOTIFY, _notify_schema()),
        (SECTION_ADVANCED, _advanced_schema()),
    ):
        data[name] = {str(k): data.pop(str(k)) for k in schema.schema if str(k) in data}
    return data


def _notify_schema(hass: HomeAssistant | None = None) -> vol.Schema:
    return vol.Schema(
        {
            vol.Optional(CONF_NOTIFY_TARGETS, default=DEFAULT_NOTIFY_TARGETS): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=targets_available(hass) if hass else [],
                    multiple=True,
                    custom_value=True,
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Optional(CONF_NOTIFY_ON, default=NOTIFY_EVENTS): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=NOTIFY_EVENTS, multiple=True, translation_key="notify_on",
                    mode=selector.SelectSelectorMode.LIST,
                )
            ),
        }
    )


def _settings_schema(hass: HomeAssistant, display_name: bool = True) -> vol.Schema:
    fields: dict = {}
    if display_name:
        fields[vol.Optional(CONF_DISPLAY_NAME)] = selector.TextSelector()
    return vol.Schema(
        {
            **fields,
            vol.Optional(CONF_IMAGE): _image_selector(),
            vol.Required(CONF_PLUG_POWER): _SENSOR,
            vol.Required(CONF_PLUG_ENERGY): _SENSOR,
            vol.Optional(CONF_PLUG_SWITCH): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="switch")
            ),
            vol.Required(CONF_GRID_POWER): _SENSOR,
            vol.Optional(CONF_GRID_INVERT, default=False): _BOOL,
            vol.Optional(CONF_SOLAR_POWER): _SENSOR,
            vol.Optional(CONF_SOLAR_INVERT, default=False): _BOOL,
            vol.Optional(CONF_BATTERY_POWER): _SENSOR,
            vol.Optional(CONF_BATTERY_INVERT, default=False): _BOOL,
            vol.Required(CONF_PRICE): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["sensor", "input_number", "number"])
            ),
            vol.Required(SECTION_VEHICLE): section(_vehicle_schema(), {"collapsed": True}),
            vol.Required(SECTION_NOTIFY): section(_notify_schema(hass), {"collapsed": True}),
            vol.Required(SECTION_ADVANCED): section(_advanced_schema(), {"collapsed": True}),
        }
    )


class EvChargeConfigFlow(ConfigFlow, domain=DOMAIN):
    """Création : nom du véhicule puis choix des capteurs."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            user_input = _flatten(user_input)
            name = user_input[CONF_NAME].strip()
            if not slugify(name):
                errors[CONF_NAME] = "invalid_name"
            else:
                await self.async_set_unique_id(slugify(name))
                self._abort_if_unique_id_configured()
                data = {**user_input, CONF_NAME: name}
                if not (data.get(CONF_DISPLAY_NAME) or "").strip():
                    data[CONF_DISPLAY_NAME] = name
                return self.async_create_entry(title=data[CONF_DISPLAY_NAME], data=data)

        schema = vol.Schema(
            {vol.Required(CONF_NAME, default=DEFAULT_NAME): selector.TextSelector()}
        ).extend(_settings_schema(self.hass, display_name=False).schema)
        if user_input is not None:
            schema = self.add_suggested_values_to_schema(schema, _nest(user_input))
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return EvChargeOptionsFlow()


class EvChargeOptionsFlow(OptionsFlow):
    """Modification des capteurs et réglages après installation."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            user_input = _flatten(user_input)
            display = (user_input.get(CONF_DISPLAY_NAME) or "").strip()
            user_input[CONF_DISPLAY_NAME] = display or self.config_entry.data[CONF_NAME]
            self.hass.config_entries.async_update_entry(
                self.config_entry, title=user_input[CONF_DISPLAY_NAME]
            )
            return self.async_create_entry(data=user_input)
        current = dict(self.config_entry.options or self.config_entry.data)
        current.pop(CONF_NAME, None)
        current.setdefault(CONF_DISPLAY_NAME, self.config_entry.data[CONF_NAME])
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(_settings_schema(self.hass), _nest(current)),
        )
