# 🔌 EV charge tracker — Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/)
![Version](https://img.shields.io/badge/version-1.10.0-blue)
![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2025.1%2B-41BDF5)

🇫🇷 [Français](README.md) · 🇬🇧 English

Track every charge of your electric vehicle plugged into a **smart plug**:
where the energy comes from (**grid**, **solar panels**, **home batteries**), how much it **cost**
and how much you **saved** — session by session, and day by day, month by month, year by year.

Designed for small vehicles charged on a regular socket (Renault Twizy, microcar, scooter, e-bike…),
it works with any vehicle whose charging goes through a plug that measures its consumption.

<p align="center"><img src="docs/carte.png" alt="EV charge tracker card" width="480"></p>

---

## ✨ Features

- **Automatic charge detection**: adjustable power threshold and start / end delays (no false session on a short spike).
- **Live source split**: the plug's power is shared pro rata between grid, solar and batteries.
- **Cost and savings**: grid energy is valued at the current price (off-peak / peak…), solar and battery energy counts as saved.
- **Current or last session**: start, end, duration, energy, share of each source, cost, savings.
- **History** compatible with Home Assistant long-term statistics (Energy dashboard, graphs…).
- **Lovelace card included**, loaded automatically:
  - photo of your vehicle (animated while charging) and its name;
  - **Start / Stop charging** button with **confirmation**;
  - **optional start time** (now, off-peak, +1 h, +2 h or a precise time): the plug stays off until then, and charging starts by itself;
  - **optional end time** at start (+1 h, +2 h, +4 h or a precise time) to stop before the end, editable while charging;
  - source pie chart, cost, savings;
  - history: today, yesterday, this month, last month, this year, last year.
- **Connected car (optional)**: battery level, health, voltage, current and temperatures on the card, **stop at a chosen level** (80% for instance), start and end levels, charger efficiency, **partial charge counter** and 100% charge advice.
- **Events** at the start and end of each session for your automations (SMS, notification…).
- **100% UI configuration**, card and setup **in French and English** (following Home Assistant's language), amounts in **your installation's currency**. Several vehicles possible.

---

## 📋 What you need

| | Sensor | Required | Example |
|---|---|:---:|---|
| 🔌 | Vehicle **plug power** (W or kW) | ✅ | `sensor.garage_plug_power` |
| 🔌 | **Plug cumulative energy** (Wh or kWh, a counter that never resets) | ✅ | `sensor.garage_plug_energy` |
| 🔌 | **Plug switch** | ➖ | `switch.garage_plug` — enables the card's button |
| 🏠 | **Grid power** (W or kW) | ✅ | energy meter, smart meter reader… |
| ☀️ | **Solar power** (W or kW) | ➖ | inverter, micro-inverters, meter on the PV line… |
| 🔋 | **Home battery power** (W or kW) | ➖ | any home battery |
| 💶 | **Current price per kWh** (in your currency) | ✅ | `input_number.price_kwh`, price sensor… |
| 🚗 | **Car sensors** (battery level, health, voltage, current, temperatures…) | ➖ | OBD / CAN box under ESPHome, manufacturer integration… |

Without solar or batteries, all energy is simply counted as coming from the grid.

### Sign convention

| Sensor | Must be **positive** when… | Otherwise |
|---|---|---|
| Grid | you **draw** from the grid | tick “Invert grid sign” |
| Solar | the panels **produce** | tick “Invert solar sign” |
| Batteries | the batteries **discharge** to the house | tick “Invert battery sign” |

Negative values (export, battery charging, inverter standby at night) are brought back to 0.

### Off-peak / peak price?

The integration reads **a single** price: the one in force. Example with two helpers `input_number.price_kwh_offpeak`,
`input_number.price_kwh_peak`, an `input_number.price_kwh` and a binary sensor `binary_sensor.offpeak`:

```yaml
alias: Electricity price
triggers:
  - trigger: state
    entity_id: [binary_sensor.offpeak, input_number.price_kwh_offpeak, input_number.price_kwh_peak]
actions:
  - action: input_number.set_value
    target: { entity_id: input_number.price_kwh }
    data:
      value: >
        {{ states('input_number.price_kwh_offpeak') if is_state('binary_sensor.offpeak', 'on')
           else states('input_number.price_kwh_peak') }}
```

---

## 📦 Installation

### Through HACS (recommended)

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=JVmaisGpeur&repository=ha-ev-charge-tracker&category=integration)

1. HACS → ⋮ menu → **Custom repositories** → add `https://github.com/JVmaisGpeur/ha-ev-charge-tracker`, category **Integration**.
2. Search for **EV charge tracker** (“Suivi de recharge VE”) → **Download**.
3. Restart Home Assistant.

### Manually

1. Copy `custom_components/ev_charge_tracker` into `/config/custom_components/`.
2. Restart Home Assistant.

---

## ⚙️ Configuration

**Settings → Devices & services → Add integration → Suivi de recharge VE**

| Field | Description | Default |
|---|---|---|
| Vehicle name | Also the **entity prefix** (“Zoe” → `sensor.zoe_session_energie`). The prefix cannot be changed afterwards. | Ma voiture |
| Vehicle photo | Upload a photo or pick it from your media (cut-out PNG advised). | car outline |
| Sensors | See [What you need](#-what-you-need). | |
| Detection threshold | Power above which the plug is “charging”. | 50 W |
| Delay before start | Time above the threshold before a session opens. | 30 s |
| Delay before end | Time below the threshold before the session closes. | 300 s |
| Off-peak hours (start, end, whole weekend) | Optional, in the advanced settings: shows the card's “Off-peak” button. Not needed with [Tarifs électricité](https://github.com/JVmaisGpeur/ha-tarifs-electricite), which gives them. The range may cross midnight (23:00 → 06:00). | empty |

Everything can be changed later through **Configure**: **display name**, **photo**, sensors and settings.

---

## 📊 Entities

Example for a vehicle named “Zoe” (prefix `zoe`). Entity ids keep their French keys, for compatibility.

| Entity | Description |
|---|---|
| `binary_sensor.zoe_en_charge` | Charging now |
| `sensor.zoe_source_reseau` / `_solaire` / `_batterie` | Power available per source: grid / solar / battery (W) |
| `sensor.zoe_p_reseau` / `_solaire` / `_batterie` | Share of the plug's power supplied by each source (W) |
| `sensor.zoe_kwh_reseau` / `_solaire` / `_batterie` | Cumulative energy per source (kWh, long-term statistics) |
| `sensor.zoe_cout_reseau` | Cumulative grid energy cost |
| `sensor.zoe_economie` | Cumulative solar + battery savings |
| `sensor.zoe_session_debut` / `_fin` / `_duree` | Session start, end and duration |
| `sensor.zoe_session_energie` | Session energy (kWh, read on the plug's counter) |
| `sensor.zoe_session_reseau` / `_solaire` / `_batterie` | Session energy per source (kWh) |
| `sensor.zoe_session_cout` / `_economie` | Session cost and savings |
| `sensor.zoe_arret_programme` | Scheduled plug stop time (empty if none) |
| `sensor.zoe_depart_programme` | Start time of a scheduled charge (empty if none; attributes `target_soc`, `end_time`, `require_plugged`, and the estimates `energy_kwh`, `duration_min`, `power_w`, empty if unknown) |

While charging, the `session_*` sensors update live; afterwards they keep the last session's summary.

With a battery level sensor:

| Entity | Description |
|---|---|
| `sensor.zoe_niveau_batterie` | Last known level, kept while the car sleeps (attributes `measured_at`, `estimated`, `readings`) |
| `sensor.zoe_niveau_vise` | Level at which the plug will be turned off (empty if none) |
| `sensor.zoe_session_niveau_debut` / `_fin` | Level at the start and end of the charge |
| `sensor.zoe_session_energie_batterie`, `sensor.zoe_rendement_chargeur` | Energy that entered the battery and efficiency (if the car answered at least 90% of the charge) |
| `sensor.zoe_charges_partielles` | Partial charges since the last full one |
| `sensor.zoe_charges_partielles_total`, `sensor.zoe_charges_completes` | Counters since installation |
| `sensor.zoe_derniere_charge_complete` | Date of the last 100% charge |
| `sensor.zoe_energie_restante` / `_duree_restante` | Energy at the plug and time to the wanted level, learned from your charges |
| `sensor.zoe_capacite_mesuree` | Measured battery capacity (kWh), if the car also gives its power (attributes `measures`, `percent_of_new`, `level_start`, `level_end`, `running_from`, `not_kept`) |
| `binary_sensor.zoe_charge_complete_conseillee` | A 100% charge is advised (attribute `reasons`) |

`binary_sensor.zoe_branchee` always exists: plugged in, confirmed by you or by a charge, forgotten when the car moves.

---

## 🖼️ Card

The card is loaded automatically, nothing to add to the resources.
Add it from the editor (**EV charge tracker**) or in YAML:

```yaml
type: custom:ev-charge-card
entity: binary_sensor.zoe_en_charge
# title: Zoe            # default: the integration's display name
# image: /local/my.png  # default: the photo chosen in the integration
# show_battery: true    # car battery
# show_history: true    # history by period
# confirm: true         # confirmation before stopping (starting always goes through the level and times)
```

---

## ⏱️ Charge end time

When confirming **Start charging**, the card offers an optional end time.
The integration turns the plug off at that time: it works with the browser closed
and survives a restart (if the time passed while Home Assistant was stopped, the plug is turned off at restart).
The scheduled stop is cancelled if the plug is turned off before, or when the charge ends by itself.

```yaml
action: ev_charge_tracker.set_end_time
data:
  entity_id: binary_sensor.zoe_en_charge
  end_time: "06:30"          # today, or tomorrow if the time has passed
```

```yaml
action: ev_charge_tracker.cancel_end_time
data:
  entity_id: binary_sensor.zoe_en_charge
```

## ⏰ Start time: scheduled charge

In the **Start charging** window, the **Start time** block is optional:

- **Now** (default): charging starts right away, as before.
- **Off-peak**: start of the next off-peak hours. With the [Tarifs électricité](https://github.com/JVmaisGpeur/ha-tarifs-electricite) integration, they are read from your contract, with no setting (several ranges, weekends and bank holidays included). Otherwise, enter them in **Configure → Advanced settings**. During off-peak hours, the button means “now”.
- **+1 h**, **+2 h** or a **precise time**.

If the chosen time is later, **the plug stays off until then** (it is turned off if it was on). At that time, the integration applies the wanted level and the end time, then turns the plug on. An end time “before” the start time counts for the next day (start 23:00, end 06:00 → 06:00 the next day).

The card then shows “Charge scheduled at 23:00 · up to 80% · ends at 06:00 (tomorrow)”, with **Edit** and **Cancel the schedule**.

- Works with the **browser closed** and **survives a restart** of Home Assistant. If Home Assistant was stopped at the planned time, charging starts at restart, unless the end time has passed or the delay exceeds 12 hours.
- Turning the plug on yourself while waiting starts charging right away, **with the same level and end time**.
- At the start time, charging does not start if being plugged in was required and is no longer confirmed (the car moved), or if the battery is already at the wanted level. A plug that does not answer is retried every minute for 30 minutes. In these cases you are warned (notification “Charging did not start”, if you chose it).

```yaml
action: ev_charge_tracker.start_charge
data:
  entity_id: binary_sensor.zoe_en_charge
  start_time: "23:00"        # optional: today, or tomorrow if the time has passed;
                             # or a full date "2026-01-17T00:00:00" (7 days at most)
  end_time: "06:00"          # optional: first occurrence after the start
  target_soc: 80             # optional
```

```yaml
action: ev_charge_tracker.cancel_scheduled_start
data:
  entity_id: binary_sensor.zoe_en_charge
```

## 🔋 Connected car

In **Configure → Connected car**, pick the sensors your car provides. Only the **battery level** is needed for the features below.

- **Wanted level**: the plug is turned off when it is reached. With an end time, whichever comes first stops the charge. At 100%, the car finishes by itself.
- **Sleeping car**: its sensors may become unavailable, the last reading stays displayed with its time. If it goes silent for more than 3 minutes while charging, the level is **estimated** from the plug's energy (enter the capacity in the advanced settings; otherwise it is learned after a charge of 10% or more). Without a known capacity, charging cannot stop at the wanted level while the car is silent.
- **100% charge advised**: after 10 partial charges or 30 days, as you prefer. These thresholds are **indicative**, not a manufacturer rule: follow your vehicle's manual first.
- **Battery details**: if your car provides the voltage of each cell or the temperature of each module, pick these sensors **in order**. A “Battery details” button then appears on the card and opens a window: one bar per cell, the lowest, the highest and their gap. From a 20 mV gap, these two cells are coloured; this is a visual cue, not a diagnosis. Tap a cell or a module to see its history.
- **12 V battery**: if your car provides the voltage of its 12 V battery, the card shows the latest reading and its date. With several sensors (after a trip, after a charge…), it shows the most recent one. The card does not say whether the battery is good: compare readings taken in the same conditions instead, by tapping the line to see the history. If it is read while the car is recharging it, tick the matching box: the card then says “12 V recharge”.
- **Health reported by the car**: value (SOH) given by the car; how it is computed depends on the manufacturer.
- **Measured capacity**: with the car's level and power (or its voltage and current), the tracker makes its own estimate, in kWh. It takes a charge from **40% or less** up to **100%**, in one or several steps, within 24 hours and without driving in between; the car must answer during at least 95% of the charge. The card shows the middle value of the last 5 measurements; below 3 measurements it is a first estimate. Enter the usable capacity when new in the advanced settings to see the comparison. It is rather flattering, as slightly more energy goes in than comes out, and cold weather changes it: watch its trend above all.

```yaml
action: ev_charge_tracker.start_charge
data:
  entity_id: binary_sensor.zoe_en_charge
  target_soc: 80             # optional, 100 = full charge
  end_time: "06:30"          # optional
  start_time: "23:00"        # optional: see “Start time”
  require_plugged: true      # optional: refuses if being plugged in is not confirmed
  power: 1000                # optional: limit in W at the plug, if the car can set it
```

Other actions: `set_target_soc`, `cancel_target_soc`, `set_plugged` (answer to “is the car plugged in?”), `cancel_scheduled_start`.
These entities and actions form a stable contract for an energy manager or your automations.

### Soft stop and charging power

Two optional settings, for cars that accept commands:

- **Car's stop charging button** (`button`): the car stops charging, then the plug is turned off once the end is confirmed (plug below the threshold and car no longer reporting a charge, for 5 seconds). If the car does not obey, the plug is turned off after **30 seconds**. A second press on the card turns it off right away. The plug's own switch in Home Assistant remains an immediate cut.
- **Car's power limit** (`number`, in W or kW): the card then offers a **charging power**, in watts **at the plug**. A car's setting is not always the power drawn (charger losses): the gap is learned for each value while charging. The choice applies to one charge; afterwards the car's setting is restored.

If a level was wanted and charging ends by itself, the plug is turned off. After a full charge it stays on: the car may still be balancing its cells.

```yaml
action: ev_charge_tracker.set_charge_power
data:
  entity_id: binary_sensor.zoe_en_charge
  power: 1000                # W at the plug; without this field the limit is removed
```

```yaml
action: ev_charge_tracker.stop_charge
data:
  entity_id: binary_sensor.zoe_en_charge
```

### Charging managed by SEE

With [SEE](https://github.com/JVmaisGpeur/ha-chef-orchestre-energie) 1.8.0 or later and a car whose power can be set, the **Start charging** window offers **Manual** or **Managed by SEE**:

- **Solar surplus only**: SEE sets the power to follow the sun, pauses when there is not enough and stops at sunset.
- **Solar and batteries**: the surplus, plus the home batteries down to their minimum level, or to the reserve if it is on.

The choice applies to this charge. There is no end time in this mode. Without SEE this choice does not appear and everything else works.

### Stop level away from home

If your car, or an add-on board, can stop by itself at a level, pick under **Connected car**:

- **Stop level away from home** (`number`, in %): shown on the card, where you can change it.
- **Automatic stop by the car** (`select` or switch): shown next to it, so you know whether the stop is active.

The integration never changes these settings on its own, and choices made for a charge at home leave them alone. They are out of reach while the car is away.

## 📣 Notifications

In **Configure → Notifications**, choose where to send them (Home Assistant panel, phone, SMS… several choices possible) and when: charge start, end with the summary, 100% charge advised, charge that did not start.
An update from 1.3 enables nothing until you save this choice.

## 🔔 Events

| Event | Data |
|---|---|
| `ev_charge_tracker_session_started` | `name`, `start`, `power`, `sources` (W per source) |
| `ev_charge_tracker_session_ended` | `name`, `start`, `end`, `duration` (min), `energy`, `reseau`, `solaire`, `batterie` (kWh), `cout`, `economie`, `soc_start`, `soc_end`, `efficiency` (%), `battery_energy` (kWh), `charge_type` (`full`, `partial` or empty) |
| `ev_charge_tracker_target_reached` | `name`, `target`, `level`, `estimated`, `car_stopped` (true if the car stopped first) — the plug was just turned off at the wanted level |
| `ev_charge_tracker_not_charging` | `name` — plug on, but nothing charges after 3 minutes |
| `ev_charge_tracker_end_time_reached` | `name`, `end_time`, `car_stopped` — the plug was just turned off at the scheduled time |
| `ev_charge_tracker_scheduled_start` | `name`, `start`, `started` (true / false), `reason` (`not_plugged`, `target_reached`, `switch_error`, `end_passed`, `too_late`; empty if started) — start time of a scheduled charge |

Example: end-of-charge notification.

```yaml
alias: Charge summary
triggers:
  - trigger: event
    event_type: ev_charge_tracker_session_ended
actions:
  - action: notify.mobile_app_my_phone
    data:
      title: "✅ {{ trigger.event.data.name }}: charge finished"
      message: >
        {{ trigger.event.data.energy }} kWh in {{ trigger.event.data.duration }} min —
        ☀️ {{ trigger.event.data.solaire }} · 🔋 {{ trigger.event.data.batterie }} ·
        grid {{ trigger.event.data.reseau }} kWh.
        Cost {{ trigger.event.data.cout }}, saved {{ trigger.event.data.economie }}.
```

---

## ❓ FAQ

**A session starts on the slightest consumption spike?** Raise the threshold or the delay before start.

**The session ends at the end of charging (slowdown)?** Raise the delay before end.

**Solar is counted at night / grid stays at 0?** Check the sign convention and tick “Invert” if needed.

**Does data survive a restart?** Yes: totals and sessions are saved and restored, and a charge in progress at restart goes on. A scheduled charge too.

**My offer has two off-peak ranges?** With the Tarifs électricité integration, the “Off-peak” button takes the next of the two. Without it, it knows only one range per day (plus the weekend): for the other one, pick the precise time.

**Moving from a YAML package with the same entity names?** First remove the package and its orphan entities, then add the integration with the same name:
ids, history and statistics are kept, and the latest totals are taken over automatically.

---

## 📄 License

[MIT](LICENSE) © JVmaisGpeur

A problem, an idea? [Open an issue](https://github.com/JVmaisGpeur/ha-ev-charge-tracker/issues).
