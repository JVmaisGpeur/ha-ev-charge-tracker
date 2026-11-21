"""Assistant de configuration du Suivi de recharge VE."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.util import slugify

from .const import (
    CONF_BATTERY_INVERT,
    CONF_BATTERY_POWER,
    CONF_DELAY_OFF,
    CONF_DELAY_ON,
    CONF_DISPLAY_NAME,
    CONF_GRID_INVERT,
    CONF_GRID_POWER,
    CONF_IMAGE,
    CONF_NAME,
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

_SENSOR = selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor"))
_BOOL = selector.BooleanSelector()


def _image_selector() -> selector.Selector:
    """Sélecteur de média limité aux images (envoi possible depuis l'appareil)."""
    try:
        return selector.MediaSelector(selector.MediaSelectorConfig(accept=["image/*"]))
    except Exception:  # noqa: BLE001 - versions sans filtre « accept »
        return selector.MediaSelector(selector.MediaSelectorConfig())


def _number(maximum: int, unit: str) -> selector.NumberSelector:
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=0, max=maximum, step=1, unit_of_measurement=unit,
            mode=selector.NumberSelectorMode.BOX,
        )
    )


def _settings_schema(display_name: bool = True) -> vol.Schema:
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
            vol.Required(CONF_THRESHOLD, default=DEFAULT_THRESHOLD): _number(10000, "W"),
            vol.Required(CONF_DELAY_ON, default=DEFAULT_DELAY_ON): _number(3600, "s"),
            vol.Required(CONF_DELAY_OFF, default=DEFAULT_DELAY_OFF): _number(3600, "s"),
        }
    )


class EvChargeConfigFlow(ConfigFlow, domain=DOMAIN):
    """Création : nom du véhicule puis choix des capteurs."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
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
        ).extend(_settings_schema(display_name=False).schema)
        if user_input is not None:
            schema = self.add_suggested_values_to_schema(schema, user_input)
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return EvChargeOptionsFlow()


class EvChargeOptionsFlow(OptionsFlow):
    """Modification des capteurs et réglages après installation."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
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
            data_schema=self.add_suggested_values_to_schema(_settings_schema(), current),
        )
