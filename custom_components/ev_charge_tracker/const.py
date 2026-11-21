"""Constantes du Suivi de recharge VE."""

from __future__ import annotations

DOMAIN = "ev_charge_tracker"
VERSION = "1.3.0"

STATIC_URL = f"/{DOMAIN}_static"
CARD_FILENAME = "ev-charge-card.js"

# Clés de configuration
CONF_NAME = "name"
CONF_DISPLAY_NAME = "display_name"
CONF_IMAGE = "image"
CONF_PLUG_POWER = "plug_power"
CONF_PLUG_ENERGY = "plug_energy"
CONF_PLUG_SWITCH = "plug_switch"
CONF_GRID_POWER = "grid_power"
CONF_SOLAR_POWER = "solar_power"
CONF_BATTERY_POWER = "battery_power"
CONF_GRID_INVERT = "grid_invert"
CONF_SOLAR_INVERT = "solar_invert"
CONF_BATTERY_INVERT = "battery_invert"
CONF_PRICE = "price_entity"
CONF_THRESHOLD = "threshold"
CONF_DELAY_ON = "delay_on"
CONF_DELAY_OFF = "delay_off"

DEFAULT_NAME = "Ma voiture"
DEFAULT_IMAGE = "vehicle.png"
DEFAULT_THRESHOLD = 50
DEFAULT_DELAY_ON = 30
DEFAULT_DELAY_OFF = 300

# Pas d'intégration maximal (comme max_sub_interval de l'intégration Riemann)
UPDATE_INTERVAL_S = 60

# Événements déclenchés au début et à la fin d'une session
EVENT_SESSION_STARTED = f"{DOMAIN}_session_started"
EVENT_SESSION_ENDED = f"{DOMAIN}_session_ended"
EVENT_END_TIME_REACHED = f"{DOMAIN}_end_time_reached"

# Services
SERVICE_SET_END_TIME = "set_end_time"
SERVICE_CANCEL_END_TIME = "cancel_end_time"
ATTR_END_TIME = "end_time"

# Sources : clé courte utilisée dans les relevés de session
SOURCES = ("reseau", "solaire", "batterie")
TOTAL_KEYS = {
    "kwh_reseau": "g",
    "kwh_solaire": "s",
    "kwh_batterie": "b",
    "cout_reseau": "c",
    "economie": "x",
}
