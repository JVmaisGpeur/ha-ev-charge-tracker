"""Constantes du Suivi de recharge VE."""

from __future__ import annotations

DOMAIN = "ev_charge_tracker"
VERSION = "1.10.0"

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

# Batterie du véhicule (facultatif) : clé du relevé -> clé de configuration
SECTION_VEHICLE = "vehicle"
SECTION_ADVANCED = "advanced"
CONF_VEHICLE_CHARGING = "vehicle_charging"
CONF_VEHICLE_INVERT = "vehicle_invert"
VEHICLE_SENSORS = {
    key: f"vehicle_{key}"
    for key in (
        "soc", "soh", "voltage", "current", "power", "temp_min", "temp_max",
        "temp_charger", "cell_gap", "range", "odometer",
    )
}
# Détail de la batterie (facultatif) : plusieurs capteurs, dans l'ordre d'affichage
CONF_VEHICLE_CELLS = "vehicle_cells"
CONF_VEHICLE_MODULE_TEMPS = "vehicle_module_temps"
# Batterie 12 V (facultatif) : un ou plusieurs capteurs, la carte montre le relevé le plus récent
CONF_VEHICLE_AUX = "vehicle_aux_battery"
# Ces relevés sont faits pendant que la voiture recharge la 12 V : la carte le dit
CONF_VEHICLE_AUX_CHARGING = "vehicle_aux_charging"
VEHICLE_DETAILS = {
    "cells": CONF_VEHICLE_CELLS,
    "module_temps": CONF_VEHICLE_MODULE_TEMPS,
    "aux_battery": CONF_VEHICLE_AUX,
}
# Commandes de la voiture (facultatif) : arrêt de la charge et limite de puissance
CONF_VEHICLE_STOP = "vehicle_stop"
CONF_VEHICLE_LIMIT = "vehicle_limit"
# Arrêt gardé par la voiture, pour les charges hors de la maison (facultatif) : montré et réglé par la carte
CONF_AWAY_LEVEL = "vehicle_away_level"
CONF_AWAY_MODE = "vehicle_away_mode"
SECTION_NOTIFY = "notifications"
CONF_NOTIFY_TARGETS = "notify_targets"
CONF_NOTIFY_ON = "notify_on"
NOTIFY_EVENTS = ["start", "end", "full_advised", "not_charging"]
DEFAULT_NOTIFY_TARGETS = ["notify.persistent_notification"]
CONF_CAPACITY = "capacity"
CONF_DEFAULT_TARGET = "default_target"
CONF_FULL_LEVEL = "full_level"
CONF_MAX_PARTIAL = "max_partial"
CONF_MAX_DAYS = "max_days"
CONF_MAX_GAP = "max_gap"
# Heures creuses (facultatif, sans Tarifs électricité) : seulement pour le raccourci « Heures creuses » de la carte
CONF_OFFPEAK_START = "offpeak_start"
CONF_OFFPEAK_END = "offpeak_end"
CONF_OFFPEAK_WEEKEND = "offpeak_weekend"
# ha-tarifs-electricite (facultatif) : heures creuses lues dans son service de prévisions,
# elles passent avant les réglages ci-dessus
TARIFF_DOMAIN = "tarifs_electricite"
TARIFF_SERVICE = "previsions"
TARIFF_HOURS = 72
TARIFF_REFRESH_S = 900

DEFAULT_NAME = "Ma voiture"
DEFAULT_IMAGE = "vehicle.png"
DEFAULT_THRESHOLD = 50
DEFAULT_DELAY_ON = 30
DEFAULT_DELAY_OFF = 300
DEFAULT_CAPACITY = 0
DEFAULT_TARGET = 80
DEFAULT_FULL_LEVEL = 99
# Seuils indicatifs, sans consigne de constructeur : réglables
DEFAULT_MAX_PARTIAL = 10
DEFAULT_MAX_DAYS = 30
DEFAULT_MAX_GAP = 0

# Pas d'intégration maximal (comme max_sub_interval de l'intégration Riemann)
UPDATE_INTERVAL_S = 60

# Événements déclenchés au début et à la fin d'une session
EVENT_SESSION_STARTED = f"{DOMAIN}_session_started"
EVENT_SESSION_ENDED = f"{DOMAIN}_session_ended"
EVENT_END_TIME_REACHED = f"{DOMAIN}_end_time_reached"

EVENT_TARGET_REACHED = f"{DOMAIN}_target_reached"
EVENT_NOT_CHARGING = f"{DOMAIN}_not_charging"
EVENT_SCHEDULED_START = f"{DOMAIN}_scheduled_start"

# Services
SERVICE_SET_TARGET = "set_target_soc"
SERVICE_CANCEL_TARGET = "cancel_target_soc"
SERVICE_SET_PLUGGED = "set_plugged"
SERVICE_START_CHARGE = "start_charge"
SERVICE_STOP_CHARGE = "stop_charge"
SERVICE_SET_POWER = "set_charge_power"
ATTR_POWER = "power"
ATTR_TARGET = "target_soc"
ATTR_PLUGGED = "plugged"
ATTR_REQUIRE_PLUGGED = "require_plugged"
SERVICE_SET_END_TIME = "set_end_time"
SERVICE_CANCEL_END_TIME = "cancel_end_time"
ATTR_END_TIME = "end_time"
SERVICE_CANCEL_START = "cancel_scheduled_start"
ATTR_START_TIME = "start_time"

# Sources : clé courte utilisée dans les relevés de session
SOURCES = ("reseau", "solaire", "batterie")
TOTAL_KEYS = {
    "kwh_reseau": "g",
    "kwh_solaire": "s",
    "kwh_batterie": "b",
    "cout_reseau": "c",
    "economie": "x",
}
