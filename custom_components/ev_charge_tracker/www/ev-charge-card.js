/*
 * Carte « Suivi de recharge VE » — servie par l'intégration ev_charge_tracker.
 * type: custom:ev-charge-card
 * entity: binary_sensor.<nom>_en_charge   (obligatoire)
 * title: Ma voiture   (facultatif — par défaut : nom affiché de l'intégration)
 * image: /local/x.png  (facultatif — par défaut : photo choisie dans l'intégration)
 * show_battery: true   (facultatif — état de la batterie du véhicule)
 * show_history: true   (facultatif)
 * confirm: true        (facultatif — demander confirmation avant d'arrêter la charge)
 */
const DOMAIN = "ev_charge_tracker";
const SEE = "chef_orchestre_energie"; // facultatif : gestionnaire d'énergie de la maison
const CARD_VERSION = "1.10.0";

const SOURCES = [
  { key: "solaire", label: "src_solaire", icon: "mdi:solar-power-variant", color: "#f5b301" },
  { key: "batterie", label: "src_batterie", icon: "mdi:home-battery", color: "#2fb36b" },
  { key: "reseau", label: "src_reseau", icon: "mdi:transmission-tower", color: "#3f6fd8" },
];

const HELP_KEYS = ["plugged", "target", "begin", "end", "power", "scheduled", "battery", "capacity", "care", "session", "history", "away"];

const READINGS = [
  { key: "soh", icon: "mdi:battery-heart-variant", unit: "%", digits: 0 },
  { key: "voltage", icon: "mdi:sine-wave", unit: "V", digits: 1 },
  { key: "current", icon: "mdi:current-dc", unit: "A", digits: 1 },
  { key: "power", icon: "mdi:flash", unit: "W", digits: 0 },
  { key: "temp", icon: "mdi:thermometer", unit: "°C", digits: 0 },
  { key: "temp_charger", icon: "mdi:ev-plug-type2", unit: "°C", digits: 0 },
  { key: "cell_gap", icon: "mdi:battery-unknown", unit: "mV", digits: 0 },
  { key: "range", icon: "mdi:map-marker-distance", unit: "km", digits: 0 },
  { key: "odometer", icon: "mdi:counter", unit: "km", digits: 0 },
];

// Fenêtre « Détails batterie » : échelle des barres (V) et écart (mV) à partir duquel les extrêmes sont colorés
const CELL_MIN = 2.5;
const CELL_MAX = 4.25;
const MARK_GAP = 20;

const PERIODS = [
  { id: "today", label: "p_today", period: "day", offset: 0 },
  { id: "yesterday", label: "p_yesterday", period: "day", offset: -1 },
  { id: "month", label: "p_month", period: "month", offset: 0 },
  { id: "last_month", label: "p_last_month", period: "month", offset: -1 },
  { id: "year", label: "p_year", period: "year", offset: 0 },
  { id: "last_year", label: "p_last_year", period: "year", offset: -1 },
];

const HISTORY_KEYS = {
  reseau: "kwh_reseau",
  solaire: "kwh_solaire",
  batterie: "kwh_batterie",
  cout: "cout_reseau",
  economie: "economie",
};


const I18N = {
  fr: {
    src_solaire: "Solaire", src_batterie: "Batteries", src_reseau: "Réseau",
    p_today: "Aujourd'hui", p_yesterday: "Hier", p_month: "Ce mois", p_last_month: "Mois dernier",
    p_year: "Cette année", p_last_year: "Année dernière",
    missing_entity: "Choisissez l'entité « En charge » du véhicule (entity).",
    f_entity: "Véhicule (capteur « En charge »)", f_title: "Titre", f_image: "Image (URL)",
    f_history: "Afficher l'historique", f_confirm: "Demander confirmation avant d'arrêter la charge",
    vehicle: "Véhicule", not_found: "Entité introuvable : {id}",
    st_live: "En charge", st_ready: "Prise allumée", st_off: "Prise coupée", st_idle: "Inactive",
    live_title: "⚡ Charge en cours", last_title: "🔋 Dernière charge",
    start: "Début", end: "Fin", duration: "Durée", energy: "Énergie", ongoing: "en cours…",
    cost: "Coût réseau", saved: "Économisé", history: "📊 Historique",
    loading: "Chargement…", history_error: "Historique indisponible ({err})", no_charge: "Aucune recharge sur cette période.",
    end_time: "Heure de fin", optional: "(facultatif)", normal_end: "Fin normale",
    cut_at: "La prise sera coupée à {t}.", full_charge: "La charge ira jusqu'à son terme.",
    tomorrow: " (demain)", h: "h",
    q_stop_live: "Arrêter la charge de {name} ? La prise sera coupée.", q_stop: "Couper la prise de {name} ?",
    q_start: "Démarrer la charge de {name} ?",
    cancel: "Annuler", yes_stop: "Oui, couper", yes_start: "Oui, démarrer", validate: "Valider",
    btn_stop_live: "Arrêter la charge", btn_stop: "Couper la prise", btn_start: "Démarrer la charge",
    unavailable: "Prise indisponible", planned: "Arrêt programmé à", edit: "Modifier", remove: "Supprimer",
    plan: "Programmer une heure de fin", plan_both: "Programmer un niveau ou une heure de fin",
    card_desc: "Session en cours ou dernière charge, répartition solaire / batteries / réseau, coût et historique.",
    card_name: "Suivi de recharge VE",
    f_battery: "Afficher la batterie du véhicule", info: "Explication",
    details: "Détails batterie", back: "Carte de la voiture", cells: "Tension des cellules", cell_low: "Plus basse", cell_high: "Plus haute",
    cell_diff: "Écart", module_temps: "Température des modules", module: "Module",
    battery: "🚗 Batterie du véhicule", soc: "Niveau", estimated: "estimé", measured: "Relevé {t}", no_reading: "Aucun relevé reçu pour l'instant.",
    r_soh: "Santé annoncée par la voiture", r_voltage: "Tension", r_current: "Courant", r_power: "Puissance", r_temp: "Température",
    r_temp_charger: "Chargeur", r_cell_gap: "Écart modules", r_range: "Autonomie", r_odometer: "Compteur",
    cold: "Batterie froide : recharger sous 0 °C l'use davantage, mieux vaut attendre qu'elle se réchauffe.",
    aux: "Batterie 12 V", aux_charging: "Recharge de la 12 V",
    cap: "Capacité mesurée", cap_new: "environ {v} % du neuf",
    cap_none: "Pas encore mesurée : il faut une charge partant de 40 % ou moins et allant jusqu'à 100 %.",
    cap_first: "Première estimation ({n} sur 3), le {t}", cap_many: "{n} mesures, la dernière le {t}",
    cap_running: "Mesure en cours depuis {v} % : chargez jusqu'à 100 % dans les 24 heures, sans rouler entre-temps.",
    cap_start: "Dernière charge non retenue : elle est partie de {v} %, il faut 40 % ou moins.",
    cap_unfinished: "Mesure abandonnée : la voiture a roulé, ou la charge n'est pas allée à 100 % dans les 24 heures.",
    cap_coverage: "Dernière charge non retenue : il manquait des mesures de la voiture.",
    cap_range: "Dernière charge non retenue : {v} kWh, résultat impossible. Vérifiez le capteur de puissance et la capacité dans les réglages.",
    care: "Charges partielles", care_since: "depuis la dernière charge complète", last_full: "Dernière charge à 100 %", never: "pas encore observée",
    advise: "Une charge à 100 % est conseillée", reason_count: "{n} charges partielles d'affilée", reason_days: "longtemps sans charge complète",
    reason_gap: "écart élevé entre modules", do_full: "Charger à 100 %",
    target: "Niveau de charge voulu", stop_level: "Arrêt à {v} %", full: "100 %",
    target_hint: "La prise sera coupée à {v} %.", target_full: "Charge complète, jusqu'à 100 %.",
    target_both: "Le premier atteint, niveau ou heure, arrête la charge.", already: "La batterie est déjà à ce niveau.",
    eta: "encore {d} environ", plugged_q: "Voiture branchée ?", plugged_yes: "Voiture branchée", say_yes: "Oui, branchée", say_no: "Débranchée",
    soc_change: "Batterie", efficiency: "Rendement du chargeur",
    start_time: "Heure de début", now: "Maintenant", offpeak: "Heures creuses", offpeak_now: "Heures creuses (maintenant)", offpeak_tariff: "Vos heures creuses sont lues dans Tarifs électricité.", offpeak_settings: "Vos heures creuses viennent des réglages avancés du suivi.",
    starts_at: "La charge démarrera {t}. D'ici là, la prise reste coupée.", starts_now: "La charge démarre tout de suite.",
    yes_plan: "Oui, programmer", scheduled: "Charge programmée {t}", sched_level: "jusqu'à {v} %", sched_end: "fin {t}",
    st_stopping: "Arrêt en cours", stopping: "La voiture arrête la charge, puis la prise sera coupée.", stop_now: "Couper la prise tout de suite",
    q_stop_soft: "Arrêter la charge de {name} ? La voiture s'arrête d'abord, puis la prise se coupe.",
    power: "Puissance de charge", power_max: "Au maximum", power_hint: "Environ {v} W à la prise. La charge durera plus longtemps.", power_free: "La voiture charge à sa puissance normale.",
    power_line: "limitée à {v} W", power_ignored: "La voiture ne suit pas la puissance demandée.",
    by_hand: "Manuelle", by_see: "Gérée par SEE", see_solar: "Surplus solaire seulement", see_help: "Solaire et batteries",
    see_solar_hint: "SEE suit le soleil : il règle la puissance, met la charge en pause s'il n'y en a pas assez et l'arrête au coucher du soleil. Un nuage peut faire acheter un peu de courant pendant quelques minutes.",
    see_help_hint: "Le surplus solaire, plus les batteries de la maison jusqu'à leur niveau minimum, ou jusqu'à la réserve si elle est active. Ensuite, le surplus seul.",
    see_now: "La charge démarre dès qu'il y a assez d'énergie.", see_later: "Pas avant {t}, puis dès qu'il y a assez d'énergie.",
    see_run: "Gérée par <b>SEE</b>", see_wait_sun: "attend le soleil", see_wait_help: "attend le soleil ou les batteries", see_wait_limit: "en pause, limite du contrat atteinte",
    see_from: "départ {t}", see_power: "environ {v} W", see_helped: "les batteries aident", st_wait: "En pause",
    away: "Hors de chez vous : arrêt à <b>{v} %</b>", away_title: "Niveau d'arrêt hors de chez vous", away_mode: "Arrêt automatique", away_off: "Hors de chez vous : réglage injoignable pour l'instant",
    away_hint: "Ce niveau reste en place : les choix faits pour une charge à la maison ne le changent pas.",
    cancel_plan: "Annuler la programmation", at: "à {t}", on_day: "{d} à {t}",
    help: {
      begin: "Par défaut, la charge démarre tout de suite. Choisissez une heure plus tard, par exemple en heures creuses : la prise reste coupée jusque-là, puis la charge démarre toute seule avec le niveau et l'heure de fin choisis. Cela fonctionne navigateur fermé et après un redémarrage de Home Assistant. Le bouton « Heures creuses » apparaît quand elles sont connues : lues dans l'intégration Tarifs électricité si elle est installée, sinon dans les réglages avancés du suivi.",
      scheduled: "La prise reste coupée jusqu'à l'heure de début, puis la charge démarre toute seule. « Modifier » rouvre les choix ; « Annuler la programmation » laisse la prise coupée. Si vous allumez la prise vous-même avant, la charge démarre tout de suite avec le même niveau et la même heure de fin. Si Home Assistant est arrêté à l'heure prévue, la charge démarre au redémarrage, sauf si l'heure de fin est déjà passée.",
      plugged: "Dit si la voiture est prête à être rechargée. Une charge le confirme toute seule ; c'est oublié dès que la voiture roule ou si la prise s'allume sans rien charger. Un pilote d'énergie peut s'en servir avant de lancer une charge.",
      target: "La prise est coupée quand la batterie atteint ce niveau. Si la voiture ne répond plus pendant la charge, le niveau est estimé avec l'énergie passée par la prise, si la capacité est connue. 80 % ménage la batterie au quotidien ; 100 % laisse la voiture finir seule.",
      end: "La prise est coupée à cette heure, même si la charge n'est pas finie. Fonctionne navigateur fermé.",
      power: "Puissance soutirée à la prise. Une puissance plus basse suit mieux le soleil ou évite de dépasser votre abonnement, mais la charge dure plus longtemps. Les valeurs se précisent au fil des charges, en comparant le réglage de la voiture à la mesure de la prise. Avec SEE, s'il est installé et connaît la voiture, la puissance peut suivre le soleil ; il n'y a alors pas d'heure de fin. Le choix vaut pour cette charge seulement.",
      away: "Niveau gardé par la voiture ou par son boîtier, utilisé quand elle charge ailleurs, sans Home Assistant. Il n'agit que si l'arrêt automatique de la voiture est actif. Quand elle est loin, il ne peut pas être changé d'ici.",
      battery: "Dernières valeurs envoyées par la voiture. Quand elle dort, elles restent affichées avec l'heure du relevé. Un courant positif charge la batterie. Touchez une valeur pour voir son historique.",
      capacity: "Énergie entrée dans la batterie, divisée par le niveau gagné, pendant une charge partie de 40 % ou moins et allée jusqu'à 100 %, même en plusieurs fois. C'est une estimation indépendante de la santé annoncée par la voiture. Elle est plutôt flatteuse, car il entre un peu plus d'énergie qu'il n'en ressort, et le froid la fait varier : regardez surtout son évolution. La valeur affichée est celle du milieu des 5 dernières mesures.",
      care: "Une charge compte comme partielle si la batterie a gagné au moins 2 % sans être pleine. Une charge à 100 % de temps en temps aide la voiture à recaler son niveau et peut lui permettre d'équilibrer ses modules. Les seuils sont indicatifs, pas une consigne du constructeur : changez-les dans les réglages avancés. Finissez-la de préférence juste avant de partir.",
      session: "Charge en cours ou dernière charge : énergie mesurée à la prise et son origine. Le rendement du chargeur compare l'énergie entrée dans la batterie à celle de la prise ; il n'apparaît que si la voiture a répondu pendant presque toute la charge.",
      history: "Énergie, coût et économie de toutes les charges de la période. L'énergie solaire et celle des batteries de la maison comptent comme économisées.",
    },
  },
  en: {
    src_solaire: "Solar", src_batterie: "Batteries", src_reseau: "Grid",
    p_today: "Today", p_yesterday: "Yesterday", p_month: "This month", p_last_month: "Last month",
    p_year: "This year", p_last_year: "Last year",
    missing_entity: "Pick the vehicle's “Charging” entity (entity).",
    f_entity: "Vehicle (“Charging” sensor)", f_title: "Title", f_image: "Image (URL)",
    f_history: "Show history", f_confirm: "Ask for confirmation before stopping the charge",
    vehicle: "Vehicle", not_found: "Entity not found: {id}",
    st_live: "Charging", st_ready: "Plug on", st_off: "Plug off", st_idle: "Idle",
    live_title: "⚡ Charging now", last_title: "🔋 Last charge",
    start: "Start", end: "End", duration: "Duration", energy: "Energy", ongoing: "ongoing…",
    cost: "Grid cost", saved: "Saved", history: "📊 History",
    loading: "Loading…", history_error: "History unavailable ({err})", no_charge: "No charging in this period.",
    end_time: "End time", optional: "(optional)", normal_end: "Normal end",
    cut_at: "The plug will be turned off at {t}.", full_charge: "Charging will run to completion.",
    tomorrow: " (tomorrow)", h: "h",
    q_stop_live: "Stop charging {name}? The plug will be turned off.", q_stop: "Turn off {name}'s plug?",
    q_start: "Start charging {name}?",
    cancel: "Cancel", yes_stop: "Yes, stop", yes_start: "Yes, start", validate: "Save",
    btn_stop_live: "Stop charging", btn_stop: "Turn plug off", btn_start: "Start charging",
    unavailable: "Plug unavailable", planned: "Scheduled stop at", edit: "Edit", remove: "Remove",
    plan: "Schedule an end time", plan_both: "Schedule a level or an end time",
    card_desc: "Current or last charging session, solar / battery / grid split, cost and history.",
    card_name: "EV charge tracker",
    f_battery: "Show the vehicle battery", info: "Explanation",
    details: "Battery details", back: "Car card", cells: "Cell voltages", cell_low: "Lowest", cell_high: "Highest",
    cell_diff: "Gap", module_temps: "Module temperatures", module: "Module",
    battery: "🚗 Vehicle battery", soc: "Level", estimated: "estimated", measured: "Read {t}", no_reading: "No reading received yet.",
    r_soh: "Health reported by the car", r_voltage: "Voltage", r_current: "Current", r_power: "Power", r_temp: "Temperature",
    r_temp_charger: "Charger", r_cell_gap: "Module gap", r_range: "Range", r_odometer: "Odometer",
    cold: "Cold battery: charging below 0 °C wears it more, better wait until it warms up.",
    aux: "12 V battery", aux_charging: "12 V recharge",
    cap: "Measured capacity", cap_new: "about {v}% of new",
    cap_none: "Not measured yet: it takes a charge from 40% or less up to 100%.",
    cap_first: "First estimate ({n} of 3), on {t}", cap_many: "{n} measurements, latest on {t}",
    cap_running: "Measurement running since {v}%: charge to 100% within 24 hours, without driving in between.",
    cap_start: "Last charge not kept: it started at {v}%, 40% or less is needed.",
    cap_unfinished: "Measurement dropped: the car was driven, or charging did not reach 100% within 24 hours.",
    cap_coverage: "Last charge not kept: some readings from the car were missing.",
    cap_range: "Last charge not kept: {v} kWh, impossible result. Check the power sensor and the capacity in the settings.",
    care: "Partial charges", care_since: "since the last full charge", last_full: "Last 100% charge", never: "not seen yet",
    advise: "A 100% charge is advised", reason_count: "{n} partial charges in a row", reason_days: "a long time without a full charge",
    reason_gap: "high gap between modules", do_full: "Charge to 100%",
    target: "Wanted charge level", stop_level: "Stop at {v}%", full: "100%",
    target_hint: "The plug will be turned off at {v}%.", target_full: "Full charge, up to 100%.",
    target_both: "Level or time: whichever comes first stops the charge.", already: "The battery is already at this level.",
    eta: "about {d} left", plugged_q: "Is the car plugged in?", plugged_yes: "Car plugged in", say_yes: "Yes, plugged in", say_no: "Unplugged",
    soc_change: "Battery", efficiency: "Charger efficiency",
    start_time: "Start time", now: "Now", offpeak: "Off-peak", offpeak_now: "Off-peak (now)", offpeak_tariff: "Your off-peak hours are read from Tarifs électricité.", offpeak_settings: "Your off-peak hours come from the tracker's advanced settings.",
    starts_at: "Charging will start {t}. Until then, the plug stays off.", starts_now: "Charging starts right away.",
    yes_plan: "Yes, schedule", scheduled: "Charge scheduled {t}", sched_level: "up to {v}%", sched_end: "ends {t}",
    st_stopping: "Stopping", stopping: "The car is stopping the charge, then the plug will be turned off.", stop_now: "Turn the plug off now",
    q_stop_soft: "Stop charging {name}? The car stops first, then the plug is turned off.",
    power: "Charging power", power_max: "Maximum", power_hint: "About {v} W at the plug. Charging will take longer.", power_free: "The car charges at its normal power.",
    power_line: "limited to {v} W", power_ignored: "The car does not follow the requested power.",
    by_hand: "Manual", by_see: "Managed by SEE", see_solar: "Solar surplus only", see_help: "Solar and batteries",
    see_solar_hint: "SEE follows the sun: it sets the power, pauses the charge when there is not enough and stops it at sunset. A cloud may cause a little power to be bought for a few minutes.",
    see_help_hint: "The solar surplus, plus the home batteries down to their minimum level, or to the reserve if it is on. After that, the surplus alone.",
    see_now: "Charging starts as soon as there is enough energy.", see_later: "Not before {t}, then as soon as there is enough energy.",
    see_run: "Managed by <b>SEE</b>", see_wait_sun: "waiting for the sun", see_wait_help: "waiting for the sun or the batteries", see_wait_limit: "paused, contract limit reached",
    see_from: "starts {t}", see_power: "about {v} W", see_helped: "the batteries are helping", st_wait: "Paused",
    away: "Away from home: stop at <b>{v}%</b>", away_title: "Stop level away from home", away_mode: "Automatic stop", away_off: "Away from home: setting out of reach for now",
    away_hint: "This level stays in place: choices made for a charge at home do not change it.",
    cancel_plan: "Cancel the schedule", at: "at {t}", on_day: "on {d} at {t}",
    help: {
      begin: "By default, charging starts right away. Pick a later time, for example off-peak: the plug stays off until then, and charging starts by itself with the chosen level and end time. Works with the browser closed and after a Home Assistant restart. The “Off-peak” button shows up when off-peak hours are known: read from the Tarifs électricité integration if installed, otherwise from the tracker's advanced settings.",
      scheduled: "The plug stays off until the start time, then charging starts by itself. “Edit” reopens the choices; “Cancel the schedule” keeps the plug off. If you turn the plug on yourself earlier, charging starts right away with the same level and end time. If Home Assistant is stopped at the planned time, charging starts when it restarts, unless the end time has already passed.",
      plugged: "Tells whether the car is ready to charge. A charge confirms it by itself; it is forgotten as soon as the car moves, or if the plug turns on and nothing charges. An energy manager can use it before starting a charge.",
      target: "The plug is turned off when the battery reaches this level. If the car goes silent while charging, the level is estimated from the plug's energy, provided the capacity is known. 80% is gentler for daily use; 100% lets the car finish by itself.",
      end: "The plug is turned off at this time, even if charging is not finished. Works with the browser closed.",
      power: "Power drawn at the plug. A lower power follows the sun better or keeps you within your contract, but charging takes longer. The values get more accurate with each charge, by comparing the car's setting with the plug's reading. With SEE, if installed and aware of the car, the power can follow the sun; there is no end time then. The choice applies to this charge only.",
      away: "Level kept by the car or its add-on board, used when it charges elsewhere, without Home Assistant. It only works if the car's automatic stop is active. While the car is away, it cannot be changed from here.",
      battery: "Latest values sent by the car. While it sleeps they stay displayed with the time of the reading. A positive current charges the battery. Tap a value to see its history.",
      capacity: "Energy that entered the battery divided by the level gained, during a charge from 40% or less up to 100%, even in several steps. It is an estimate, independent of the health reported by the car. It is rather flattering, as slightly more energy goes in than comes out, and cold weather changes it: watch its trend above all. The value shown is the middle one of the last 5 measurements.",
      care: "A charge counts as partial if the battery gained at least 2% without being full. An occasional 100% charge helps the car recalibrate its level and may let it balance its modules. The thresholds are indicative, not a manufacturer rule: change them in the advanced settings. Preferably finish it right before leaving.",
      session: "Current or last charge: energy measured at the plug and where it came from. Charger efficiency compares the energy that entered the battery with the plug's; it only shows if the car answered during almost all of the charge.",
      history: "Energy, cost and savings of all charges in the period. Solar and home battery energy count as saved.",
    },
  },
};

function i18nLang(hass) {
  const l = (hass && ((hass.locale && hass.locale.language) || hass.language)) || navigator.language || "fr";
  return String(l).toLowerCase().startsWith("fr") ? "fr" : "en";
}

function tr(lang, key, vars = {}) {
  let text = (I18N[lang] && I18N[lang][key]) || I18N.fr[key] || key;
  for (const [k, v] of Object.entries(vars)) text = text.replace(`{${k}}`, v);
  return text;
}

const esc = (v) => String(v).replace(/[&<>"]/g, (c) => `&#${c.charCodeAt(0)};`);

class EvChargeCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._period = "today";
    this._history = {};
    this._historyAt = {};
    this._lastSig = "";
    this._confirm = null;
    this._editEnd = false;
    this._endTime = "";
    this._target = 100;
    this._start = { kind: "now", value: "" };
    this._power = null; // null = sans limite
    this._mode = "manual"; // ou, avec SEE : "solar", "help"
    this._editAway = false;
    this._awayLevel = null;
    this._help = null;
    this._error = null;
    this._images = {};
    this._painted = {}; // ce qui est affiché, morceau par morceau
    // La fenêtre de détail reste à part : la carte se redessine sans la fermer
    this._root = document.createElement("div");
    this._root.style.display = "contents";
    this._dialog = document.createElement("dialog");
    this._dialog.className = "details";
    this._dialog.innerHTML = `<div class="details-body"></div><button class="bk" data-close-details></button>`;
    this.shadowRoot.append(this._root, this._dialog);
    this.shadowRoot.addEventListener("click", (ev) => this._onClick(ev));
    this.shadowRoot.addEventListener("input", (ev) => this._onInput(ev, false));
    this.shadowRoot.addEventListener("change", (ev) => this._onInput(ev, true));
  }

  setConfig(config) {
    if (!config || !config.entity) {
      throw new Error(tr(i18nLang(this._hass), "missing_entity"));
    }
    this._config = { show_history: true, show_battery: true, confirm: true, ...config };
    this._lastSig = "";
    if (this._hass) this._render();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._confirm || this._editEnd || this._editAway) return; // ne pas redessiner pendant une saisie
    const sig = this._signature();
    if (sig !== this._lastSig) {
      this._lastSig = sig;
      this._render();
    }
    this._maybeFetchHistory();
  }

  getCardSize() {
    return 8;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  static getConfigForm() {
    const l = i18nLang(null);
    const labels = {
      entity: tr(l, "f_entity"),
      title: tr(l, "f_title"),
      image: tr(l, "f_image"),
      show_history: tr(l, "f_history"),
      show_battery: tr(l, "f_battery"),
      confirm: tr(l, "f_confirm"),
    };
    return {
      schema: [
        {
          name: "entity",
          required: true,
          selector: { entity: { filter: { integration: DOMAIN, domain: "binary_sensor" } } },
        },
        { name: "title", selector: { text: {} } },
        { name: "image", selector: { text: {} } },
        { name: "show_battery", selector: { boolean: {} } },
        { name: "show_history", selector: { boolean: {} } },
        { name: "confirm", selector: { boolean: {} } },
      ],
      computeLabel: (s) => labels[s.name] || s.name,
    };
  }

  static getStubConfig(hass) {
    const found = Object.values(hass.entities || {}).find(
      (e) => e.platform === DOMAIN && e.entity_id.startsWith("binary_sensor.")
    );
    return { entity: found ? found.entity_id : "", show_history: true, confirm: true };
  }

  // ------------------------------------------------------------------
  // Données
  // ------------------------------------------------------------------
  _t(key, vars) {
    return tr(i18nLang(this._hass), key, vars);
  }

  _money(v) {
    if (v === null || v === undefined) return "—";
    const currency = (this._hass && this._hass.config && this._hass.config.currency) || "EUR";
    try {
      return Number(v).toLocaleString(this._lang, { style: "currency", currency, minimumFractionDigits: 2, maximumFractionDigits: 2 });
    } catch (e) {
      return `${this._fmt(v, 2)} ${currency}`;
    }
  }

  get _main() {
    return this._hass && this._hass.states[this._config.entity];
  }

  _prefix() {
    const m = this._main;
    if (m && m.attributes.entity_prefix) return m.attributes.entity_prefix;
    return this._config.entity.replace(/^binary_sensor\./, "").replace(/_en_charge$/, "");
  }

  _id(key) {
    return `sensor.${this._prefix()}_${key}`;
  }

  _num(entityId, digits = null) {
    const s = this._hass.states[entityId];
    if (!s || ["unknown", "unavailable", ""].includes(s.state)) return null;
    const v = Number(s.state);
    if (Number.isNaN(v)) return null;
    return digits === null ? v : Number(v.toFixed(digits));
  }

  _image(a) {
    if (this._config.image) return this._config.image;
    const mediaId = a.image_media_id;
    if (!mediaId || mediaId.startsWith("media-source://image_upload/") || mediaId.startsWith("/")) {
      return a.image;
    }
    if (this._images[mediaId] === undefined) {
      this._images[mediaId] = null;
      this._hass
        .callWS({ type: "media_source/resolve_media", media_content_id: mediaId })
        .then((res) => {
          this._images[mediaId] = res && res.url ? res.url : a.image;
          this._render();
        })
        .catch(() => {
          this._images[mediaId] = a.image;
          this._render();
        });
    }
    return this._images[mediaId] || a.image;
  }

  _signature() {
    if (!this._hass || !this._config) return "";
    const m = this._main;
    const ids = [
      this._config.entity,
      "session_debut", "session_fin", "session_duree", "session_energie",
      "session_reseau", "session_solaire", "session_batterie", "session_cout",
      "session_economie", "p_reseau", "p_solaire", "p_batterie",
    ].map((k) => (k.includes(".") ? k : this._id(k)));
    if (m) {
      ids.push(m.attributes.plug_power_entity, m.attributes.plug_switch_entity);
    }
    const b = this._hass.states[this._id("niveau_batterie")];
    const c = this._hass.states[this._id("capacite_mesuree")];
    const extra = [
      m && m.attributes.end_time, m && m.attributes.target_soc, m && m.attributes.plugged,
      m && JSON.stringify([m.attributes.stopping, m.attributes.charge_powers, m.attributes.power_limit, m.attributes.power_followed]),
      m && JSON.stringify(m.attributes.scheduled_start), m && m.attributes.next_offpeak, m && m.attributes.offpeak_source,
      b && b.state, b && JSON.stringify(b.attributes.readings), b && b.attributes.measured_at, b && b.attributes.estimated,
      b && JSON.stringify([b.attributes.cells, b.attributes.module_temps, b.attributes.aux_battery, b.attributes.aux_charging]),
      c && c.state, c && JSON.stringify(c.attributes),
      JSON.stringify(this._see()), JSON.stringify(this._away()),
    ];
    ids.push(this._id("charges_partielles"), this._id("derniere_charge_complete"), this._id("duree_restante"),
      `binary_sensor.${this._prefix()}_charge_complete_conseillee`);
    return ids.map((id) => (id && this._hass.states[id] ? this._hass.states[id].state : "")).concat(extra).join("|");
  }

  async _maybeFetchHistory(force = false) {
    if (!this._hass || !this._config || this._config.show_history === false) return;
    const p = PERIODS.find((x) => x.id === this._period);
    const age = Date.now() - (this._historyAt[p.id] || 0);
    const ttl = p.offset < 0 ? 3600e3 : 300e3;
    if (!force && age < ttl) return;
    this._historyAt[p.id] = Date.now();
    try {
      const entries = await Promise.all(
        Object.entries(HISTORY_KEYS).map(async ([field, key]) => {
          const res = await this._hass.callWS({
            type: "recorder/statistic_during_period",
            statistic_id: this._id(key),
            calendar: { period: p.period, offset: p.offset },
            types: ["change"],
          });
          return [field, res && res.change != null ? res.change : 0];
        })
      );
      this._history[p.id] = Object.fromEntries(entries);
    } catch (err) {
      this._history[p.id] = { error: String(err && err.message ? err.message : err) };
    }
    this._render();
  }

  // ------------------------------------------------------------------
  // Interactions
  // ------------------------------------------------------------------
  _onClick(ev) {
    const help = ev.target.closest("[data-help]");
    const helpWas = this._help;
    this._help = help && help.dataset.help !== helpWas ? help.dataset.help : null;
    if (help) {
      ev.stopPropagation();
      this._render();
      return;
    }
    const closing = helpWas !== null;
    if (closing && !ev.target.closest("button, input, [data-info]")) {
      this._render();
      return;
    }
    if (ev.target.closest("[data-details]")) {
      this._renderDetails();
      if (!this._dialog.open) this._dialog.showModal();
      return;
    }
    // Touche Retour, ou clic à côté de la fenêtre
    if (ev.target === this._dialog || ev.target.closest("[data-close-details]")) {
      this._dialog.close();
      return;
    }
    if (ev.target.closest("[data-full]")) {
      this._confirm = "on";
      this._endTime = "";
      this._target = 100;
      this._start = { kind: "now", value: "" };
      this._power = null;
      this._mode = "manual";
      this._editAway = false;
      this._armTimer();
      this._render();
      return;
    }
    if (ev.target.closest("[data-stop-now]")) {
      this._guard(() => this._service("stop_charge", {}));
      return;
    }
    const mode = ev.target.closest("[data-mode]");
    if (mode) {
      this._mode = mode.dataset.mode;
      if (this._mode !== "manual" && this._start.kind === "offpeak") this._start = { kind: "now", value: "" };
      this._armTimer();
      this._render();
      return;
    }
    if (ev.target.closest("[data-edit-away]")) {
      this._closePanels(false);
      this._editAway = true;
      this._awayLevel = this._away().level;
      this._armTimer();
      this._render();
      return;
    }
    const awayChip = ev.target.closest("[data-away-level]");
    if (awayChip) {
      this._awayLevel = Number(awayChip.dataset.awayLevel);
      this._armTimer();
      this._render();
      return;
    }
    if (ev.target.closest("[data-save-away]")) {
      const { id, level } = this._away();
      const value = this._awayLevel;
      this._closePanels(false);
      this._guard(async () => {
        if (value !== level) await this._hass.callService("number", "set_value", { entity_id: id, value });
      });
      return;
    }
    if (ev.target.closest("[data-edit-see]")) {
      this._closePanels(false);
      const run = this._seeRun();
      // Charge en cours : seuls le niveau et la puissance changent ; sinon, toute la demande est refaite
      if (run && run.running && this._plugOn()) this._editEnd = true;
      else this._confirm = "on";
      this._start = { kind: "now", value: "" };
      this._endTime = "";
      this._prefillSee();
      this._armTimer();
      this._render();
      return;
    }
    if (ev.target.closest("[data-cancel-see]")) {
      this._guard(() => this._seeCancel());
      return;
    }
    const watts = ev.target.closest("[data-power]");
    if (watts) {
      this._power = watts.dataset.power ? Number(watts.dataset.power) : null;
      this._armTimer();
      this._render();
      return;
    }
    const level = ev.target.closest("[data-level]");
    if (level) {
      this._target = Number(level.dataset.level);
      this._armTimer();
      this._render();
      return;
    }
    const plug = ev.target.closest("[data-plugged]");
    if (plug) {
      this._guard(() => this._service("set_plugged", { plugged: plug.dataset.plugged === "1" }));
      return;
    }
    const tab = ev.target.closest("[data-period]");
    if (tab) {
      this._period = tab.dataset.period;
      this._render();
      this._maybeFetchHistory();
      return;
    }
    const ask = ev.target.closest("[data-ask]");
    if (ask) {
      const action = ask.dataset.ask;
      if (this._config.confirm === false && action === "off") {
        this._stop();
        return;
      }
      this._editAway = false;
      this._confirm = action;
      this._endTime = "";
      this._target = this._defaultTarget();
      this._start = { kind: "now", value: "" };
      this._power = null;
      this._mode = "manual";
      if (action === "on") {
        if (this._plan()) this._prefillPlan();
        else this._prefillSee();
      }
      this._armTimer();
      this._render();
      return;
    }
    if (ev.target.closest("[data-edit-plan]")) {
      this._confirm = "on";
      this._mode = "manual";
      this._editAway = false;
      this._prefillPlan();
      this._armTimer();
      this._render();
      return;
    }
    if (ev.target.closest("[data-cancel-plan]")) {
      this._guard(() => this._service("cancel_scheduled_start", {}));
      return;
    }
    const begin = ev.target.closest("[data-begin]");
    if (begin) {
      const kind = begin.dataset.begin;
      if (kind === "now" || kind === "offpeak") this._start = { kind, value: "" };
      else this._start = { kind: "time", value: this._inMinutes(Number(kind)) };
      this._armTimer();
      this._render();
      return;
    }
    if (ev.target.closest("[data-cancel]")) {
      this._closePanels();
      return;
    }
    const quick = ev.target.closest("[data-quick]");
    if (quick) {
      // « +1 h » compte à partir du début choisi, pas de maintenant
      const base = this._startDate() || new Date();
      this._endTime = this._inMinutes(Number(quick.dataset.quick), base);
      this._armTimer();
      this._render();
      return;
    }
    if (ev.target.closest("[data-noend]")) {
      this._endTime = "";
      this._armTimer();
      this._render();
      return;
    }
    if (ev.target.closest("[data-confirm]")) {
      const action = this._confirm;
      const endTime = this._endTime;
      this._closePanels(false);
      this._confirmAction(action, endTime);
      return;
    }
    if (ev.target.closest("[data-edit-end]")) {
      this._editEnd = true;
      this._editAway = false;
      this._mode = "manual";
      this._endTime = this._endTimeValue() || "";
      this._target = (this._main && this._main.attributes.target_soc) || 100;
      this._power = (this._main && this._main.attributes.power_limit) || null;
      this._armTimer();
      this._render();
      return;
    }
    if (ev.target.closest("[data-save-end]")) {
      const endTime = this._endTime;
      this._closePanels(false);
      this._applyLimits(endTime, this._target, this._power);
      return;
    }
    if (ev.target.closest("[data-drop-end]")) {
      this._mode = "manual";
      this._applyLimits("", 100, null);
      return;
    }
    const info = ev.target.closest("[data-info]");
    if (info) {
      if (this._dialog.open) this._dialog.close(); // sinon l'historique s'ouvrirait dessous
      const e = new Event("hass-more-info", { bubbles: true, composed: true });
      e.detail = { entityId: info.dataset.info };
      this.dispatchEvent(e);
    }
  }

  _onInput(ev, rerender) {
    const t = ev.target;
    // La saisie a changé la page : ces morceaux sont à refaire au prochain rendu
    this._painted.control = this._painted.away = null;
    if (t && t.dataset && t.dataset.away !== undefined) {
      this._awayLevel = Number(t.value);
      this._armTimer();
      const out = this.shadowRoot.querySelector("[data-away-out]");
      if (out) out.textContent = `${this._awayLevel} %`;
      if (rerender) this._render();
      return;
    }
    if (t && t.dataset && t.dataset.target !== undefined) {
      this._target = Number(t.value);
      this._armTimer();
      const out = this.shadowRoot.querySelector("[data-target-out]");
      if (out) out.textContent = `${this._target} %`;
      if (rerender) this._render();
      return;
    }
    if (t && t.dataset && t.dataset.starttime !== undefined) {
      this._start = t.value ? { kind: "time", value: t.value } : { kind: "now", value: "" };
      this._armTimer();
      if (rerender) this._render();
      return;
    }
    if (!t || !t.dataset || t.dataset.endtime === undefined) return;
    this._endTime = t.value || "";
    this._armTimer();
    if (rerender) this._render();
  }

  _armTimer() {
    clearTimeout(this._confirmTimer);
    this._confirmTimer = setTimeout(() => this._closePanels(), 45000);
  }

  _closePanels(render = true) {
    clearTimeout(this._confirmTimer);
    this._confirm = null;
    this._editEnd = false;
    this._editAway = false;
    if (render) {
      this._lastSig = "";
      this._render();
    }
  }

  async _guard(action) {
    try {
      await action();
      this._error = null;
    } catch (err) {
      this._error = String(err && err.message ? err.message : err);
    }
    this._lastSig = "";
    this._render();
  }

  _confirmAction(action, endTime) {
    if (action !== "on") return this._stop();
    if (this._mode !== "manual") {
      const at = this._startDate();
      return this._guard(async () => {
        await this._seeCharge(at);
        // Une seule demande à la fois : celle du suivi partirait sans attendre le soleil
        if (this._plan()) await this._service("cancel_scheduled_start", {});
      });
    }
    const data = { target_soc: this._hasSoc() ? this._target : 100 };
    if (endTime) data.end_time = endTime;
    if (this._power && this._powers().length) data.power = this._power;
    const start = this._startValue();
    if (start) data.start_time = start;
    return this._guard(async () => {
      if (this._seeRun()) await this._seeCancel();
      await this._service("start_charge", data);
    });
  }

  // Le suivi arrête d'abord, il ne dépend pas de SEE ; une demande prévue plus tard est gardée
  _stop() {
    const run = this._seeRun();
    return this._guard(async () => {
      await this._service("stop_charge", {});
      if (run && run.running) await this._seeCancel();
    });
  }

  // ------------------------------------------------------------------
  // SEE (facultatif) : charge au surplus solaire, avec ou sans les batteries de la maison
  // ------------------------------------------------------------------
  _seeState() {
    const services = this._hass.services || {};
    if (!services[SEE] || !services[SEE].force_car_charge) return null;
    const list = this._hass.entities || {};
    if (this._seeList !== list) {
      this._seeList = list;
      const found = Object.values(list).find((e) => e.platform === SEE && e.translation_key === "night_plan");
      this._seeId = found ? found.entity_id : null;
    }
    return (this._seeId && this._hass.states[this._seeId]) || null;
  }

  // null : SEE absent ou voiture inconnue de lui ; run : sa demande en cours pour cette voiture
  _see() {
    const s = this._seeState();
    if (!s) return null;
    const id = this._config.entity;
    const run = (s.attributes.forcing && s.attributes.forcing.car) || null;
    const car = (s.attributes.cars || []).find((c) => c.entity_id === id);
    const mine = run && run.device_id === id ? run : null;
    return car || mine ? { modes: !!(car && (car.powers || []).length), run: mine } : null;
  }

  _seeRun() {
    const see = this._see();
    return see && see.run;
  }

  _prefillSee() {
    const run = this._seeRun();
    if (!run) return;
    this._mode = run.help ? "help" : run.solar ? "solar" : "manual";
    this._target = Number(run.target) || 100;
    this._power = run.power_w || null;
    if (!run.running && new Date(run.at) > new Date()) this._start = { kind: "keep", value: run.at };
  }

  _seeCharge(at = null) {
    const data = { entity_id: this._config.entity, target_soc: this._hasSoc() ? this._target : 100 };
    if (at) data.at = at.toISOString();
    if (this._mode === "help") data.battery_help = true;
    else if (this._mode === "solar") data.solar_only = true;
    else if (this._power) data.power_w = this._power;
    return this._hass.callService(SEE, "force_car_charge", data);
  }

  _seeCancel() {
    return this._hass.callService(SEE, "cancel_forcing", { what: ["car"] });
  }

  _seeLine() {
    const run = this._seeRun();
    if (!run) return "";
    const parts = [this._t("see_run")];
    if (run.solar) parts.push(this._t(run.help ? "see_help" : "see_solar"));
    parts.push(this._t("sched_level", { v: Math.round(run.target) }));
    if (!run.running && new Date(run.at) > new Date()) parts.push(this._t("see_from", { t: this._whenLabel(new Date(run.at)) }));
    else if (!run.running || run.paused) parts.push(this._t(run.help ? "see_wait_help" : run.solar || !run.running ? "see_wait_sun" : "see_wait_limit"));
    else {
      const w = run.power_now || run.power_w;
      if (w) parts.push(this._t("see_power", { v: Math.round(w) }));
      if (run.helped) parts.push(this._t("see_helped"));
    }
    // Charge en marche : le grand bouton l'arrête déjà
    const cancel = run.running && this._plugOn() ? "" : `<button class="link" data-cancel-see>${this._t("cancel")}</button>`;
    return `<div class="endline"><ha-icon icon="mdi:solar-power-variant"></ha-icon><span>${parts.join(" · ")}</span>
      <button class="link" data-edit-see>${this._t("edit")}</button>${cancel}</div>`;
  }

  _plugOn() {
    const sw = this._main && this._hass.states[this._main.attributes.plug_switch_entity];
    return !!sw && sw.state === "on";
  }

  // ------------------------------------------------------------------
  // Hors de la maison : niveau d'arrêt gardé par la voiture
  // ------------------------------------------------------------------
  _away() {
    const a = this._main ? this._main.attributes : {};
    const s = a.away_level_entity && this._hass.states[a.away_level_entity];
    if (!s) return { id: null };
    const m = a.away_mode_entity && this._hass.states[a.away_mode_entity];
    const known = m && !["unknown", "unavailable"].includes(m.state);
    const num = (v, d) => (Number.isFinite(Number(v)) && v !== null && v !== undefined ? Number(v) : d);
    return {
      id: s.entity_id,
      level: this._num(s.entity_id),
      min: num(s.attributes.min, 0), max: num(s.attributes.max, 100), step: num(s.attributes.step, 1),
      modeId: known ? m.entity_id : null,
      mode: known ? (this._hass.formatEntityState ? this._hass.formatEntityState(m) : m.state) : null,
    };
  }

  _awayBlock() {
    const x = this._away();
    if (!x.id) return "";
    if (this._editAway && x.level !== null) {
      const v = this._awayLevel;
      const chips = [50, 60, 70, 80, 90, 100].filter((n) => n >= x.min && n <= x.max)
        .map((n) => `<button class="chip-btn ${v === n ? "active" : ""}" data-away-level="${n}">${n} %</button>`).join("");
      return `<div class="confirm start"><div class="endtime">
          <div class="endtime-title"><ha-icon icon="mdi:home-export-outline"></ha-icon>${this._t("away_title")}</div>
          <div class="chips">${chips}</div>
          <div class="slider"><input type="range" min="${x.min}" max="${x.max}" step="${x.step}" data-away value="${v}" aria-label="${this._t("away_title")}"><b data-away-out>${v} %</b></div>
          <div class="hint">${this._t("away_hint")}</div>
        </div>
        <div class="confirm-actions">
          <button class="btn ghost" data-cancel>${this._t("cancel")}</button>
          <button class="btn start" data-save-away>${this._t("validate")}</button>
        </div></div>`;
    }
    const mode = x.mode === null ? "" :
      `<span class="soft">${this._t("away_mode")} : <button class="link" data-info="${x.modeId}">${esc(x.mode)}</button></span>`;
    return `<div class="endline"><ha-icon icon="mdi:home-export-outline"></ha-icon>
        <span>${x.level === null ? this._t("away_off") : this._t("away", { v: this._fmt(x.level, 0) })}</span>
        ${x.level === null ? "" : `<button class="link" data-edit-away>${this._t("edit")}</button>`}${this._ib("away")}</div>
      ${mode ? `<div class="endline sub">${mode}</div>` : ""}
      ${this._bubble("away")}`;
  }

  _applyLimits(endTime, target, power) {
    const run = this._seeRun();
    return this._guard(async () => {
      // SEE tient cette charge, ou va la tenir : c'est lui qui doit connaître le nouveau choix
      if (this._mode !== "manual" || (run && run.running)) {
        await this._seeCharge();
        return;
      }
      if (this._powers().length && power !== (this._main.attributes.power_limit || null)) {
        await this._service("set_charge_power", power ? { power } : {});
      }
      if (this._hasSoc()) {
        const now = this._main.attributes.target_soc || 100;
        if (target < 100 && target !== now) await this._service("set_target_soc", { target_soc: target });
        else if (target >= 100 && now < 100) await this._service("cancel_target_soc", {});
      }
      if (endTime && endTime !== this._endTimeValue()) await this._service("set_end_time", { end_time: endTime });
      else if (!endTime && this._endTimeValue()) await this._service("cancel_end_time", {});
    });
  }

  _hasSoc() {
    return !!(this._main && this._main.attributes.has_soc);
  }

  _soc() {
    return this._hasSoc() ? this._num(this._id("niveau_batterie")) : null;
  }

  _defaultTarget() {
    if (!this._hasSoc()) return 100;
    const t = Number(this._main.attributes.default_target) || 80;
    const soc = this._soc();
    return soc !== null && soc >= t ? 100 : t;
  }

  _service(service, data) {
    return this._hass.callService(DOMAIN, service, { entity_id: this._config.entity, ...data });
  }

  // Puissances proposées, en watts à la prise ; la dernière est le maximum, proposé à part
  _powers() {
    return ((this._main && this._main.attributes.charge_powers) || []).slice(0, -1);
  }

  _plan() {
    return (this._main && this._main.attributes.scheduled_start) || null;
  }

  _hhmm(d) {
    return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
  }

  _inMinutes(minutes, base = new Date()) {
    const d = new Date(base.getTime() + minutes * 60000);
    d.setMinutes(Math.ceil(d.getMinutes() / 5) * 5, 0, 0);
    return this._hhmm(d);
  }

  // Prochaine occurrence de « HH:MM » strictement après « after »
  _nextAt(hhmm, after = new Date()) {
    const [h, m] = hhmm.split(":").map(Number);
    const d = new Date(after.getTime());
    d.setHours(h, m, 0, 0);
    if (d <= after) d.setDate(d.getDate() + 1);
    return d;
  }

  _offpeakDate() {
    const iso = this._main && this._main.attributes.next_offpeak;
    return iso ? new Date(iso) : null;
  }

  _offpeakNow() {
    const d = this._offpeakDate();
    return !!d && d.getTime() - Date.now() < 60000;
  }

  // Date de début choisie, ou null pour « maintenant »
  _startDate() {
    const s = this._start;
    if (s.kind === "offpeak") return this._offpeakNow() ? null : this._offpeakDate();
    if (s.kind === "keep") return new Date(s.value);
    if (s.kind === "time" && s.value) return this._nextAt(s.value);
    return null;
  }

  // Valeur envoyée à start_charge : heure, date complète, ou rien (maintenant)
  _startValue() {
    const s = this._start;
    if (s.kind === "time") return s.value;
    if (s.kind === "keep") return s.value;
    if (s.kind === "offpeak" && !this._offpeakNow()) return this._main.attributes.next_offpeak;
    return "";
  }

  _prefillPlan() {
    const plan = this._plan();
    if (!plan) return;
    this._start = { kind: "keep", value: plan.start };
    this._target = this._hasSoc() ? plan.target_soc || 100 : 100;
    this._endTime = plan.end_time ? this._hhmm(new Date(plan.end_time)) : "";
    this._power = plan.power || null;
  }

  // « à 23 h 00 », « à 6 h 00 (demain) », « samedi à 0 h 00 »
  _whenLabel(d) {
    const time = this._lang.startsWith("fr") ? this._hhmm(d).replace(":", " h ") : this._hhmm(d);
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    const days = Math.round((new Date(d.getFullYear(), d.getMonth(), d.getDate()) - today) / 86400000);
    if (days <= 0) return this._t("at", { t: time });
    if (days === 1) return `${this._t("at", { t: time })}${this._t("tomorrow")}`;
    return this._t("on_day", { d: d.toLocaleDateString(this._lang, { weekday: "long" }), t: time });
  }

  _endTimeValue() {
    const iso = this._main && this._main.attributes.end_time;
    if (!iso) return null;
    const d = new Date(iso);
    return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
  }

  _endTimeLabel(hhmm, after = null) {
    if (!hhmm) return "";
    const [h, m] = hhmm.split(":").map(Number);
    const ref = after || new Date();
    const time = this._lang.startsWith("fr") ? hhmm.replace(":", " h ") : hhmm;
    if (after) return this._whenLabel(this._nextAt(hhmm, ref)).replace(/^(à|at) /, "");
    const tomorrow = h * 60 + m <= ref.getHours() * 60 + ref.getMinutes();
    return `${time}${tomorrow ? this._t("tomorrow") : ""}`;
  }

  _startPicker() {
    const s = this._start;
    const offpeak = this._offpeakDate();
    const chip = (attr, label, active) =>
      `<button class="chip-btn ${active ? "active" : ""}" ${attr}>${label}</button>`;
    const start = this._startDate();
    const timeValue = s.kind === "time" ? s.value : s.kind === "keep" ? this._hhmm(new Date(s.value)) : "";
    return `<div class="endtime">
      <div class="endtime-title"><ha-icon icon="mdi:clock-start"></ha-icon>${this._t("start_time")} <span class="soft">${this._t("optional")}</span> ${this._ib("begin")}</div>
      ${this._bubble("begin")}
      ${this._help === "begin" && offpeak ? `<div class="hint">${this._main.attributes.offpeak_source === "tariff" ? this._t("offpeak_tariff") : this._t("offpeak_settings")}</div>` : ""}
      <div class="chips">
        ${chip('data-begin="now"', this._t("now"), !start && s.kind !== "offpeak")}
        ${offpeak && this._mode === "manual" ? chip('data-begin="offpeak"', this._t(this._offpeakNow() ? "offpeak_now" : "offpeak"), s.kind === "offpeak") : ""}
        ${chip('data-begin="60"', "+1 h", false)}
        ${chip('data-begin="120"', "+2 h", false)}
        <input class="time-input" type="time" step="300" data-starttime value="${timeValue}" aria-label="${this._t("start_time")}">
      </div>
      <div class="hint">${this._mode !== "manual"
        ? start ? this._t("see_later", { t: this._whenLabel(start) }) : this._t("see_now")
        : start ? this._t("starts_at", { t: this._whenLabel(start) }) : this._t("starts_now")}</div>
    </div>`;
  }

  _planLine() {
    const plan = this._plan();
    if (!plan) return "";
    const parts = [this._t("scheduled", { t: `<b>${this._whenLabel(new Date(plan.start))}</b>` })];
    if (plan.target_soc) parts.push(this._t("sched_level", { v: plan.target_soc }));
    if (plan.power) parts.push(this._t("power_line", { v: Math.round(plan.power) }));
    if (plan.end_time) parts.push(this._t("sched_end", { t: this._whenLabel(new Date(plan.end_time)) }));
    return `<div class="endline"><ha-icon icon="mdi:clock-start"></ha-icon>
        <span>${parts.join(" · ")}</span>
        <button class="link" data-edit-plan>${this._t("edit")}</button>
        <button class="link" data-cancel-plan>${this._t("cancel_plan")}</button>${this._ib("scheduled")}</div>
      ${this._bubble("scheduled")}`;
  }

  _ib(key) {
    const open = this._help === key;
    return `<button class="ib" data-help="${key}" aria-expanded="${open}" aria-label="${this._t("info")}"><ha-icon icon="mdi:information-outline"></ha-icon></button>`;
  }

  _bubble(key) {
    if (this._help !== key) return "";
    return `<div class="bubble" role="note">${I18N[i18nLang(this._hass)].help[key]}</div>`;
  }

  _targetPicker() {
    if (!this._hasSoc()) return "";
    const v = this._target;
    const soc = this._soc();
    const blocked = (n) => n < 100 && soc !== null && soc >= n;
    const chip = (n) =>
      `<button class="chip-btn ${v === n ? "active" : ""}" data-level="${n}" ${blocked(n) ? "disabled" : ""}>${n} %</button>`;
    const levels = [...new Set([60, 70, 80, 90, 100, Number(this._main.attributes.default_target) || 80])].sort((x, y) => x - y);
    return `<div class="endtime">
      <div class="endtime-title"><ha-icon icon="mdi:battery-charging-80"></ha-icon>${this._t("target")} ${this._ib("target")}</div>
      ${this._bubble("target")}
      <div class="chips">${levels.map(chip).join("")}</div>
      <div class="slider"><input type="range" min="10" max="100" step="1" data-target value="${v}" aria-label="${this._t("target")}"><b data-target-out>${v} %</b></div>
      <div class="hint">${blocked(v) ? this._t("already") : v < 100 ? this._t("target_hint", { v }) : this._t("target_full")}</div>
    </div>`;
  }

  _powerPicker() {
    const powers = this._powers();
    const see = this._see();
    const modes = !!see && see.modes;
    if (!powers.length && !modes) return "";
    const auto = this._mode !== "manual";
    const v = this._power;
    // Les valeurs se précisent en cours de charge : la plus proche du choix reste cochée
    const near = v ? powers.reduce((x, y) => (Math.abs(y - v) < Math.abs(x - v) ? y : x)) : null;
    const chip = (w, label) =>
      `<button class="chip-btn ${w === near ? "active" : ""}" data-power="${w || ""}">${label}</button>`;
    const tab = (mode, label, active) =>
      `<button class="${active ? "active" : ""}" aria-pressed="${active}" ${active ? "" : `data-mode="${mode}"`}>${this._t(label)}</button>`;
    const energy = (mode) =>
      `<button class="chip-btn ${this._mode === mode ? "active" : ""}" data-mode="${mode}">${this._t(`see_${mode}`)}</button>`;
    return `<div class="endtime">
      <div class="endtime-title"><ha-icon icon="mdi:speedometer"></ha-icon>${this._t("power")} <span class="soft">${this._t("optional")}</span> ${this._ib("power")}</div>
      ${this._bubble("power")}
      ${modes ? `<div class="seg">${tab("manual", "by_hand", !auto)}${tab("solar", "by_see", auto)}</div>` : ""}
      ${auto
        ? `<div class="chips">${energy("solar")}${energy("help")}</div>
          <div class="hint">${this._t(`see_${this._mode}_hint`)}</div>`
        : `<div class="chips">${chip(null, this._t("power_max"))}${powers.map((w) => chip(w, `${w} W`)).join("")}</div>
          <div class="hint">${v ? this._t("power_hint", { v: Math.round(v) }) : this._t("power_free")}</div>`}
    </div>`;
  }

  _pluggedLine(live) {
    if (live || !this._main) return "";
    const yes = this._main.attributes.plugged;
    return `<div class="endline"><ha-icon icon="${yes ? "mdi:power-plug" : "mdi:power-plug-off-outline"}"></ha-icon>
      <span>${this._t(yes ? "plugged_yes" : "plugged_q")}</span>
      <button class="link" data-plugged="${yes ? 0 : 1}">${this._t(yes ? "say_no" : "say_yes")}</button>${this._ib("plugged")}</div>
      ${this._bubble("plugged")}`;
  }

  _renderBattery(live) {
    if (!this._hasSoc() || this._config.show_battery === false) return "";
    const s = this._hass.states[this._id("niveau_batterie")];
    const soc = this._soc();
    const a = (s && s.attributes) || {};
    const readings = a.readings || {};
    const ids = a.entities || {};
    const target = this._main.attributes.target_soc;
    const color = soc === null ? "var(--disabled-color)" : soc < 15 ? "#d9534f" : soc < 30 ? "#f5b301" : "#2fb36b";
    const eta = this._num(this._id("duree_restante"));
    const facts = READINGS.map((x) => {
      let id = ids[x.key];
      let text;
      if (x.key === "temp") {
        const lo = readings.temp_min;
        const hi = readings.temp_max;
        if (lo == null && hi == null) return "";
        id = ids.temp_max || ids.temp_min;
        const one = lo == null || hi == null || Math.round(lo) === Math.round(hi);
        text = one ? this._fmt(hi == null ? lo : hi, 0) : `${this._fmt(lo, 0)} – ${this._fmt(hi, 0)}`;
      } else {
        if (readings[x.key] == null) return "";
        text = this._fmt(readings[x.key], x.digits);
      }
      return `<div class="fact" ${id ? `data-info="${id}"` : ""}><span><ha-icon icon="${x.icon}"></ha-icon>${this._t(`r_${x.key}`)}</span><b>${text} ${x.unit}</b></div>`;
    }).join("");
    const when = a.measured_at
      ? this._t("measured", {
          t: new Date(a.measured_at).toLocaleString(this._lang, { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }),
        })
      : this._t("no_reading");
    const temp = readings.temp_min == null ? readings.temp_max : readings.temp_min;
    const cold = temp != null && temp < 0 ? `<div class="advice">❄️ ${this._t("cold")}</div>` : "";

    const partial = this._num(this._id("charges_partielles")) || 0;
    const advised = this._hass.states[`binary_sensor.${this._prefix()}_charge_complete_conseillee`];
    const reasons = (advised && advised.state === "on" && advised.attributes.reasons) || [];
    const sw = this._main.attributes.plug_switch_entity && this._hass.states[this._main.attributes.plug_switch_entity];
    const advice = reasons.length
      ? `<div class="advice"><b>${this._t("advise")}</b> : ${reasons.map((k) => this._t(`reason_${k}`, { n: partial })).join(", ")}.
          ${sw && sw.state === "off" ? `<button class="link" data-full>${this._t("do_full")}</button>` : ""}</div>`
      : "";
    const lastFull = this._date(this._id("derniere_charge_complete"));
    return `<div class="section">
      <div class="section-title">${this._t("battery")} ${this._ib("battery")}</div>
      ${this._bubble("battery")}
      <div class="soc" data-info="${this._id("niveau_batterie")}">
        <span class="soc-val">${soc === null ? "—" : this._fmt(soc, 0)} %</span>
        <div class="soc-bar"><span style="width:${soc || 0}%;background:${color}"></span>
          ${target ? `<i style="left:${target}%" title="${target} %"></i>` : ""}</div>
      </div>
      <div class="hint">${when}${a.estimated ? ` · ${this._t("estimated")}` : ""}${
        live && eta !== null ? ` · ${this._t("eta", { d: this._duration(eta) })}` : ""}</div>
      <div class="facts readings">${facts}</div>
      ${this._hasDetails(a) ? `<button class="details-btn" data-details>
        <ha-icon icon="mdi:battery-heart-variant"></ha-icon><span>${this._t("details")}</span>
        <ha-icon class="chev" icon="mdi:chevron-right"></ha-icon></button>` : ""}
      ${this._renderCapacity()}
      ${this._renderAux(a.aux_battery || [], a.aux_charging)}
      ${cold}
      <div class="care">
        <div class="endline"><ha-icon icon="mdi:battery-sync"></ha-icon><span>${this._t("care")} : <b>${partial}</b> ${this._t("care_since")}</span>${this._ib("care")}</div>
        ${this._bubble("care")}
        <div class="hint">${this._t("last_full")} : ${lastFull === "—" ? this._t("never") : lastFull}</div>
      </div>
      ${advice}
    </div>`;
  }

  // Capacité mesurée : valeur, ou ce qu'il faut pour l'avoir, et pourquoi la dernière charge n'a pas servi
  _renderCapacity() {
    const id = this._id("capacite_mesuree");
    const s = this._hass.states[id];
    if (!s || s.state === "unavailable") return "";
    const a = s.attributes;
    const value = this._num(id);
    const share = value !== null && a.percent_of_new ? `, ${this._t("cap_new", { v: a.percent_of_new })}` : "";
    const when = a.measured_at ? new Date(a.measured_at).toLocaleDateString(this._lang, { day: "2-digit", month: "2-digit", year: "numeric" }) : "";
    const about = value === null ? this._t("cap_none") : this._t(a.first_estimate ? "cap_first" : "cap_many", { n: a.measures, t: when });
    const note = a.running_from != null
      ? this._t("cap_running", { v: this._fmt(a.running_from, 0) })
      : a.not_kept ? this._t(`cap_${a.not_kept}`, { v: this._fmt(a.not_kept_value, a.not_kept === "range" ? 1 : 0) }) : "";
    return `<div class="endline aux" data-info="${id}"><ha-icon icon="mdi:battery-check-outline"></ha-icon>
        <span>${this._t("cap")} : <b>${value === null ? "—" : `${this._fmt(value, 1)} kWh`}</b>${share}</span>${this._ib("capacity")}</div>
      ${this._bubble("capacity")}
      <div class="hint">${about}</div>${note ? `<div class="hint">${note}</div>` : ""}`;
  }

  // Batterie 12 V : le relevé le plus récent et sa date, sans avis sur son état
  _renderAux(list, charging) {
    if (!list.length) return "";
    const last = list.filter((x) => x.t).sort((x, y) => new Date(x.t) - new Date(y.t)).pop();
    const when = last
      ? this._t("measured", { t: new Date(last.t).toLocaleString(this._lang, { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) })
      : this._t("no_reading");
    return `<div class="endline aux" data-info="${(last || list[0]).entity}"><ha-icon icon="mdi:car-battery"></ha-icon>
      <span>${this._t(charging ? "aux_charging" : "aux")} : <b>${last ? `${this._fmt(last.v, 2)} V` : "—"}</b></span><span class="soft">${when}</span></div>`;
  }

  // ------------------------------------------------------------------
  // Fenêtre « Détails batterie » : une barre par cellule, une case par module
  // ------------------------------------------------------------------
  _hasDetails(a) {
    return !!((a.cells && a.cells.length) || (a.module_temps && a.module_temps.length));
  }

  _renderDetails() {
    const s = this._hass.states[this._id("niveau_batterie")];
    const a = (s && s.attributes) || {};
    const cells = a.cells || [];
    const temps = a.module_temps || [];
    const known = cells.filter((c) => c.v !== null);
    const volts = known.map((c) => c.v);
    const lo = Math.min(...volts);
    const hi = Math.max(...volts);
    const gap = Math.round((hi - lo) * 1000);
    const marked = known.length > 1 && gap >= MARK_GAP;
    // Échelle fixe d'une cellule au lithium ; au-delà (cellules groupées), de zéro au maximum
    const [from, to] = known.length && (lo < CELL_MIN || hi > CELL_MAX) ? [0, hi * 1.05] : [CELL_MIN, CELL_MAX];
    const bar = (c, i) => {
      const cls = !marked || c.v === null ? "" : c.v === lo ? "low" : c.v === hi ? "high" : "";
      const width = c.v === null ? 0 : Math.max(2, ((c.v - from) / (to - from)) * 100);
      return `<div class="cell ${cls}" data-info="${c.entity}"><span>${i + 1}</span>
        <div class="cell-bar"><i style="width:${width}%"></i></div><b>${c.v === null ? "—" : `${this._fmt(c.v, 3)} V`}</b></div>`;
    };
    const tile = (label, value) => `<div class="tile"><span>${label}</span><b>${value}</b></div>`;
    const last = [...cells, ...temps].map((x) => x.t).filter(Boolean).sort((x, y) => new Date(x) - new Date(y)).pop();
    const when = last
      ? this._t("measured", { t: new Date(last).toLocaleString(this._lang, { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) })
      : this._t("no_reading");
    this._dialog.querySelector(".bk").textContent = `← ${this._t("back")}`;
    this._paint("details", this._dialog.querySelector(".details-body"), `
      <div class="details-head">${this._t("details")}</div>
      <div class="hint">${when}</div>
      ${known.length > 1 ? `<div class="tiles">
        ${tile(this._t("cell_low"), `${this._fmt(lo, 3)} V`)}
        ${tile(this._t("cell_high"), `${this._fmt(hi, 3)} V`)}
        ${tile(this._t("cell_diff"), `${gap} mV`)}</div>` : ""}
      ${cells.length ? `<div class="details-title">${this._t("cells")}</div>
        <div class="cells">${cells.map(bar).join("")}</div>
        ${marked ? `<div class="hint"><span class="dot low"></span>${this._t("cell_low")} <span class="dot high"></span>${this._t("cell_high")}</div>` : ""}` : ""}
      ${temps.length ? `<div class="details-title">${this._t("module_temps")}</div>
        <div class="tiles">${temps.map((m, i) => `<div class="tile" data-info="${m.entity}"><span>${this._t("module")} ${i + 1}</span>
          <b>${m.v === null ? "—" : `${this._fmt(m.v, 0)} °C`}</b></div>`).join("")}</div>` : ""}`);
  }

  _timePicker() {
    const v = this._endTime;
    const chip = (attr, label, active) =>
      `<button class="chip-btn ${active ? "active" : ""}" ${attr}>${label}</button>`;
    return `<div class="endtime">
      <div class="endtime-title"><ha-icon icon="mdi:clock-end"></ha-icon>${this._t("end_time")} <span class="soft">${this._t("optional")}</span> ${this._ib("end")}</div>
      ${this._bubble("end")}
      <div class="chips">
        ${chip("data-noend", this._t("normal_end"), !v)}
        ${chip('data-quick="60"', "+1 h", false)}
        ${chip('data-quick="120"', "+2 h", false)}
        ${chip('data-quick="240"', "+4 h", false)}
        <input class="time-input" type="time" step="300" data-endtime value="${v}">
      </div>
      <div class="hint">${v ? this._t("cut_at", { t: this._endTimeLabel(v, this._confirm === "on" ? this._startDate() : null) }) : this._target < 100 ? "" : this._t("full_charge")}</div>
      ${v && this._target < 100 ? `<div class="hint">${this._t("target_both")}</div>` : ""}
    </div>`;
  }

  _renderControl(sw, live, title) {
    if (!sw) return "";
    const on = sw.state === "on";
    const unavailable = ["unavailable", "unknown"].includes(sw.state);
    const error = this._error ? `<div class="error">${this._error}</div>` : "";
    const run = this._seeRun();

    if (this._main.attributes.stopping) {
      return `<div class="endline"><ha-icon icon="mdi:timer-sand"></ha-icon><span>${this._t("stopping")}</span></div>
        <button class="control stop" data-stop-now><ha-icon icon="mdi:power-plug-off"></ha-icon><span>${this._t("stop_now")}</span></button>${error}`;
    }

    if (this._confirm) {
      const stop = this._confirm === "off";
      const question = stop
        ? live
          ? this._t(this._main.attributes.car_stop ? "q_stop_soft" : "q_stop_live", { name: title })
          : this._t("q_stop", { name: title })
        : this._t("q_start", { name: title });
      return `<div class="confirm ${stop ? "stop" : "start"}">
        <div class="confirm-head"><ha-icon icon="mdi:help-circle-outline"></ha-icon><span class="confirm-text">${question}</span></div>
        ${stop ? "" : this._targetPicker() + this._powerPicker() + this._startPicker() + (this._mode === "manual" ? this._timePicker() : "")}
        <div class="confirm-actions">
          <button class="btn ghost" data-cancel>${this._t("cancel")}</button>
          <button class="btn ${stop ? "stop" : "start"}" data-confirm>${stop ? this._t("yes_stop") : this._startDate() ? this._t("yes_plan") : this._t("yes_start")}</button>
        </div>
      </div>${error}`;
    }

    if (this._editEnd) {
      return `<div class="confirm start">
        ${this._targetPicker()}${this._powerPicker()}${this._mode !== "manual" || (run && run.running) ? "" : this._timePicker()}
        <div class="confirm-actions">
          <button class="btn ghost" data-cancel>${this._t("cancel")}</button>
          <button class="btn start" data-save-end>${this._t("validate")}</button>
        </div>
      </div>${error}`;
    }

    const label = on ? (live ? this._t("btn_stop_live") : this._t("btn_stop")) : this._t("btn_start");
    const icon = on ? "mdi:stop-circle-outline" : "mdi:play-circle-outline";
    const end = this._endTimeValue();
    const target = this._main.attributes.target_soc;
    const limits = [
      target ? this._t("stop_level", { v: target }) : "",
      end ? `${this._t("planned")} <b>${this._endTimeLabel(end)}</b>` : "",
      this._main.attributes.power_limit ? this._t("power_line", { v: Math.round(this._main.attributes.power_limit) }) : "",
    ].filter(Boolean).join(" · ");
    const endLine = on && !unavailable && !(run && run.running)
      ? limits
        ? `<div class="endline"><ha-icon icon="${target ? "mdi:battery-charging-80" : "mdi:clock-end"}"></ha-icon>
            <span>${limits}</span>
            <button class="link" data-edit-end>${this._t("edit")}</button>
            <button class="link" data-drop-end>${this._t("remove")}</button></div>`
        : `<div class="endline"><button class="link" data-edit-end><ha-icon icon="mdi:clock-plus-outline"></ha-icon>${this._t(this._hasSoc() ? "plan_both" : "plan")}</button></div>`
      : "";
    const ignored = on && this._main.attributes.power_limit && this._main.attributes.power_followed === false
      ? `<div class="advice">${this._t("power_ignored")}</div>` : "";
    return `<button class="control ${on ? "stop" : "start"}" data-ask="${on ? "off" : "on"}" ${unavailable ? "disabled" : ""}>
      <ha-icon icon="${unavailable ? "mdi:power-plug-off-outline" : icon}"></ha-icon>
      <span>${unavailable ? this._t("unavailable") : label}</span>
    </button>${endLine}${ignored}${on ? "" : this._planLine()}${this._seeLine()}${this._pluggedLine(live)}${error}`;
  }

  // ------------------------------------------------------------------
  // Formatage
  // ------------------------------------------------------------------
  get _lang() {
    return (this._hass && this._hass.locale && this._hass.locale.language) || "fr";
  }

  _fmt(v, digits = 2) {
    if (v === null || v === undefined) return "—";
    return Number(v).toLocaleString(this._lang, {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    });
  }

  _date(entityId, withDay = true) {
    const s = this._hass.states[entityId];
    if (!s || ["unknown", "unavailable", ""].includes(s.state)) return "—";
    const d = new Date(s.state);
    const opts = withDay
      ? { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }
      : { hour: "2-digit", minute: "2-digit" };
    return d.toLocaleString(this._lang, opts);
  }

  _duration(minutes) {
    if (minutes === null) return "—";
    const h = Math.floor(minutes / 60);
    const m = Math.round(minutes % 60);
    return `${h} h ${String(m).padStart(2, "0")}`;
  }

  _donut(values, size = 120, stroke = 16) {
    const total = values.reduce((a, b) => a + b.value, 0);
    const r = (size - stroke) / 2;
    const c = 2 * Math.PI * r;
    let offset = 0;
    const arcs = total > 0
      ? values
          .filter((v) => v.value > 0)
          .map((v) => {
            const len = (v.value / total) * c;
            const arc = `<circle r="${r}" cx="${size / 2}" cy="${size / 2}" fill="none"
              stroke="${v.color}" stroke-width="${stroke}"
              stroke-dasharray="${len} ${c - len}" stroke-dashoffset="${-offset}"
              transform="rotate(-90 ${size / 2} ${size / 2})"></circle>`;
            offset += len;
            return arc;
          })
          .join("")
      : "";
    return `<svg viewBox="0 0 ${size} ${size}" class="donut" role="img">
      <circle r="${r}" cx="${size / 2}" cy="${size / 2}" fill="none"
        stroke="var(--divider-color, #ddd)" stroke-width="${stroke}"></circle>
      ${arcs}
      <text x="50%" y="47%" class="donut-value">${this._fmt(total, 2)}</text>
      <text x="50%" y="63%" class="donut-unit">kWh</text>
    </svg>`;
  }

  _legend(values) {
    const total = values.reduce((a, b) => a + b.value, 0);
    return values
      .map((v) => {
        const pct = total > 0 ? Math.round((v.value / total) * 100) : 0;
        return `<div class="legend-row">
          <span class="dot" style="background:${v.color}"></span>
          <ha-icon icon="${v.icon}"></ha-icon>
          <span class="legend-label">${this._t(v.label)}</span>
          <span class="legend-val">${this._fmt(v.value, 2)} kWh</span>
          <span class="legend-pct">${pct} %</span>
        </div>`;
      })
      .join("");
  }

  // ------------------------------------------------------------------
  // Rendu
  // ------------------------------------------------------------------
  _render() {
    if (!this._hass || !this._config) return;
    const m = this._main;
    if (!m) {
      this._painted = {};
      this._root.innerHTML = `<style>${STYLE}</style><ha-card><div class="warn">${this._t("not_found", { id: this._config.entity })}</div></ha-card>`;
      return;
    }
    const a = m.attributes;
    const live = m.state === "on";
    const title =
      this._config.title || a.display_name || (a.friendly_name || "").replace(/\s*(En charge|Charging)$/i, "") || this._t("vehicle");
    const image = this._image(a);
    const power = this._num(a.plug_power_entity, 0);
    const sw = a.plug_switch_entity ? this._hass.states[a.plug_switch_entity] : null;
    const plugged = sw ? sw.state === "on" : null;
    const seeRun = this._seeRun();

    let status = { text: this._t("st_idle"), cls: "idle", icon: "mdi:power-plug-off-outline" };
    if (a.stopping) status = { text: this._t("st_stopping"), cls: "ready", icon: "mdi:timer-sand" };
    else if (live) status = { text: this._t("st_live"), cls: "live", icon: "mdi:battery-charging" };
    else if (plugged) status = { text: this._t("st_ready"), cls: "ready", icon: "mdi:power-plug-outline" };
    else if (sw && sw.state === "off" && seeRun && seeRun.running) status = { text: this._t("st_wait"), cls: "ready", icon: "mdi:pause-circle-outline" };
    else if (sw) status = { text: this._t("st_off"), cls: "idle", icon: "mdi:power-plug-off-outline" };

    const session = SOURCES.map((s) => ({ ...s, value: this._num(this._id(`session_${s.key}`)) || 0 }));
    const split = SOURCES.map((s) => ({ ...s, value: this._num(this._id(`p_${s.key}`)) || 0 }));
    const splitTotal = split.reduce((x, y) => x + y.value, 0);

    const liveBar = live && splitTotal > 0
      ? `<div class="bar">${split
          .filter((s) => s.value > 0)
          .map((s) => `<span style="flex:${s.value};background:${s.color}" title="${this._t(s.label)} ${Math.round(s.value)} W"></span>`)
          .join("")}</div>
        <div class="bar-legend">${split
          .map((s) => `<span><span class="dot" style="background:${s.color}"></span>${this._t(s.label)} ${Math.round(s.value)} W</span>`)
          .join("")}</div>`
      : "";

    if (this._dialog.open) this._renderDetails();
    if (!this._root.querySelector("[data-p]")) {
      const part = (key) => `<div class="p" data-p="${key}"></div>`;
      this._root.innerHTML = `
        <style>${STYLE}</style>
        <ha-card>
          <div class="head">${part("image")}<div class="head-info">${part("title")}${part("status")}${part("power")}</div></div>
          ${["control", "away", "bar", "battery", "session", "history"].map(part).join("")}
        </ha-card>`;
    }
    const parts = {
      image: image ? `<img class="vehicle ${live ? "charging" : ""}" src="${image}" alt="">` : "",
      title: `<div class="title">${title}</div>`,
      status: `<div class="pill ${status.cls}" data-info="${this._config.entity}"><ha-icon icon="${status.icon}"></ha-icon>${status.text}</div>`,
      power: `<div class="power" ${a.plug_power_entity ? `data-info="${a.plug_power_entity}"` : ""}>
        <span class="power-val">${power === null ? "—" : Math.round(power)}</span><span class="power-unit">W</span></div>`,
      control: this._renderControl(sw, live, title),
      away: this._awayBlock(),
      bar: liveBar,
      battery: this._renderBattery(live),
      session: this._renderSession(live, session),
      history: this._renderHistory(),
    };
    for (const [key, html] of Object.entries(parts)) this._paint(key, this._root.querySelector(`[data-p="${key}"]`), html);
  }

  // Seul ce qui a changé est refait : la page ne bouge pas pendant la lecture
  _paint(key, box, html) {
    if (this._painted[key] === html) return;
    this._painted[key] = html;
    box.innerHTML = html;
  }

  _renderSession(live, session) {
    return `<div class="section">
      <div class="section-title">${live ? this._t("live_title") : this._t("last_title")} ${this._ib("session")}</div>
      ${this._bubble("session")}
      <div class="facts">
        <div class="fact" data-info="${this._id("session_debut")}"><span>${this._t("start")}</span><b>${this._date(this._id("session_debut"))}</b></div>
        <div class="fact" data-info="${this._id("session_fin")}"><span>${this._t("end")}</span><b>${live ? this._t("ongoing") : this._date(this._id("session_fin"))}</b></div>
        <div class="fact" data-info="${this._id("session_duree")}"><span>${this._t("duration")}</span><b>${this._duration(this._num(this._id("session_duree")))}</b></div>
        <div class="fact" data-info="${this._id("session_energie")}"><span>${this._t("energy")}</span><b>${this._fmt(this._num(this._id("session_energie")), 2)} kWh</b></div>
        ${this._sessionBattery()}
      </div>
      <div class="split">
        ${this._donut(session)}
        <div class="legend">${this._legend(session)}</div>
      </div>
      <div class="money">
        <div class="chip cost" data-info="${this._id("session_cout")}"><ha-icon icon="mdi:cash-minus"></ha-icon><span>${this._t("cost")}</span><b>${this._money(this._num(this._id("session_cout")))}</b></div>
        <div class="chip save" data-info="${this._id("session_economie")}"><ha-icon icon="mdi:piggy-bank-outline"></ha-icon><span>${this._t("saved")}</span><b>${this._money(this._num(this._id("session_economie")))}</b></div>
      </div>
    </div>`;
  }

  _sessionBattery() {
    if (!this._hasSoc()) return "";
    const from = this._num(this._id("session_niveau_debut"));
    const to = this._num(this._id("session_niveau_fin"));
    const eff = this._num(this._id("rendement_chargeur"));
    const level = from === null && to === null ? "" :
      `<div class="fact" data-info="${this._id("session_niveau_fin")}"><span>${this._t("soc_change")}</span><b>${from === null ? "?" : this._fmt(from, 0)} → ${to === null ? "?" : this._fmt(to, 0)} %</b></div>`;
    const yieldFact = eff === null ? "" :
      `<div class="fact" data-info="${this._id("rendement_chargeur")}"><span>${this._t("efficiency")}</span><b>${this._fmt(eff, 0)} %</b></div>`;
    return level + yieldFact;
  }

  _renderHistory() {
    if (this._config.show_history === false) return "";
    const tabs = PERIODS.map(
      (p) => `<button class="tab ${p.id === this._period ? "active" : ""}" data-period="${p.id}">${this._t(p.label)}</button>`
    ).join("");
    const h = this._history[this._period];
    let body;
    if (!h) {
      body = `<div class="muted">${this._t("loading")}</div>`;
    } else if (h.error) {
      body = `<div class="muted">${this._t("history_error", { err: h.error })}</div>`;
    } else {
      const values = SOURCES.map((s) => ({ ...s, value: Math.max(h[s.key] || 0, 0) }));
      const total = values.reduce((x, y) => x + y.value, 0);
      body = total <= 0
        ? `<div class="muted">${this._t("no_charge")}</div>`
        : `<div class="split">
            ${this._donut(values)}
            <div class="legend">${this._legend(values)}</div>
          </div>
          <div class="money">
            <div class="chip cost"><ha-icon icon="mdi:cash-minus"></ha-icon><span>${this._t("cost")}</span><b>${this._money(Math.max(h.cout || 0, 0))}</b></div>
            <div class="chip save"><ha-icon icon="mdi:piggy-bank-outline"></ha-icon><span>${this._t("saved")}</span><b>${this._money(Math.max(h.economie || 0, 0))}</b></div>
          </div>`;
    }
    return `<div class="section">
      <div class="section-title">${this._t("history")} ${this._ib("history")}</div>
      ${this._bubble("history")}
      <div class="tabs">${tabs}</div>
      ${body}
    </div>`;
  }
}

const STYLE = `
  ha-card { padding: 16px; overflow: hidden; }
  .p { display: contents; }
  .warn { padding: 8px; color: var(--error-color); }
  .head { display: flex; align-items: center; gap: 16px; }
  .vehicle { width: 42%; max-width: 230px; min-width: 120px; height: auto; filter: drop-shadow(0 6px 10px rgba(0,0,0,.25)); }
  .vehicle.charging { animation: pulse 2.4s ease-in-out infinite; }
  @keyframes pulse { 50% { filter: drop-shadow(0 0 14px rgba(63,111,216,.75)); } }
  .head-info { flex: 1; display: flex; flex-direction: column; gap: 6px; min-width: 0; }
  .title { font-size: 1.5em; font-weight: 600; }
  .pill { align-self: flex-start; display: inline-flex; align-items: center; gap: 4px; padding: 2px 10px 2px 6px;
    border-radius: 999px; font-size: .85em; cursor: pointer; background: var(--secondary-background-color); }
  .pill ha-icon { --mdc-icon-size: 18px; }
  .pill.live { background: rgba(63,111,216,.18); color: #3f6fd8; }
  .pill.ready { background: rgba(47,179,107,.16); color: #2fb36b; }
  .pill.idle { color: var(--secondary-text-color); }
  .power { cursor: pointer; }
  .power-val { font-size: 2em; font-weight: 600; }
  .power-unit { margin-left: 4px; color: var(--secondary-text-color); }
  .control { width: 100%; margin-top: 14px; display: flex; align-items: center; justify-content: center; gap: 8px;
    padding: 12px; border: none; border-radius: 12px; font: inherit; font-weight: 600; font-size: 1em; cursor: pointer;
    color: #fff; transition: filter .15s; }
  .control:hover { filter: brightness(1.1); }
  .control:disabled { cursor: default; background: var(--secondary-background-color); color: var(--secondary-text-color); }
  .control.start { background: #2fb36b; }
  .control.stop { background: #d9534f; }
  .confirm { margin-top: 14px; display: flex; flex-direction: column; gap: 10px; padding: 12px;
    border-radius: 12px; background: var(--secondary-background-color); border: 1px solid var(--divider-color); }
  .confirm-head { display: flex; align-items: center; gap: 8px; }
  .confirm-actions { display: flex; justify-content: flex-end; gap: 8px; }
  .endtime { display: flex; flex-direction: column; gap: 8px; }
  .endtime-title { display: flex; align-items: center; gap: 6px; font-weight: 600; }
  .endtime-title ha-icon, .endline ha-icon { --mdc-icon-size: 18px; color: var(--secondary-text-color); }
  .soft { font-weight: 400; color: var(--secondary-text-color); font-size: .85em; }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
  .chip-btn { border: 1px solid var(--divider-color); background: var(--card-background-color, none); color: var(--primary-text-color);
    border-radius: 999px; padding: 5px 12px; cursor: pointer; font: inherit; font-size: .85em; }
  .chip-btn.active { background: #2fb36b; border-color: #2fb36b; color: #fff; }
  .time-input { font: inherit; font-size: .95em; padding: 4px 8px; border-radius: 8px; border: 1px solid var(--divider-color);
    background: var(--card-background-color, transparent); color: var(--primary-text-color); color-scheme: light dark; }
  .hint { font-size: .85em; color: var(--secondary-text-color); }
  .endline { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-top: 8px; font-size: .9em; }
  .link { background: none; border: none; color: #3f6fd8; cursor: pointer; font: inherit; padding: 2px 4px;
    display: inline-flex; align-items: center; gap: 4px; }
  .error { margin-top: 8px; color: var(--error-color, #d9534f); font-size: .85em; }
  .confirm.stop { border-color: #d9534f; }
  .confirm.start { border-color: #2fb36b; }
  .confirm-text { flex: 1; min-width: 160px; }
  .btn { border: none; border-radius: 8px; padding: 8px 14px; font: inherit; font-weight: 600; cursor: pointer; color: #fff; }
  .btn.ghost { background: none; color: var(--primary-text-color); border: 1px solid var(--divider-color); }
  .btn.start { background: #2fb36b; }
  .btn.stop { background: #d9534f; }
  .bar { display: flex; height: 10px; border-radius: 5px; overflow: hidden; margin: 14px 0 6px; gap: 2px; }
  .bar-legend { display: flex; flex-wrap: wrap; gap: 12px; font-size: .85em; color: var(--secondary-text-color); }
  .section { margin-top: 18px; padding-top: 14px; border-top: 1px solid var(--divider-color); }
  .section-title { font-weight: 600; margin-bottom: 10px; }
  .facts { display: grid; grid-template-columns: repeat(auto-fit, minmax(110px, 1fr)); gap: 8px; }
  .fact { display: flex; flex-direction: column; padding: 8px 10px; border-radius: 10px; cursor: pointer;
    background: var(--secondary-background-color); }
  .fact span { font-size: .8em; color: var(--secondary-text-color); }
  .split { display: flex; align-items: center; gap: 16px; margin-top: 12px; flex-wrap: wrap; }
  .donut { width: 120px; height: 120px; flex: none; }
  .donut circle { transition: stroke-dasharray .4s; }
  .donut-value { text-anchor: middle; font-size: 19px; font-weight: 600; fill: var(--primary-text-color); }
  .donut-unit { text-anchor: middle; font-size: 11px; fill: var(--secondary-text-color); }
  .legend { flex: 1; min-width: 180px; display: flex; flex-direction: column; gap: 6px; }
  .legend-row { display: flex; align-items: center; gap: 6px; }
  .legend-row ha-icon { --mdc-icon-size: 18px; color: var(--secondary-text-color); }
  .legend-label { flex: 1; }
  .legend-val { font-weight: 600; }
  .legend-pct { width: 44px; text-align: right; color: var(--secondary-text-color); font-size: .85em; }
  .dot { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 4px; }
  .money { display: flex; gap: 8px; margin-top: 12px; flex-wrap: wrap; }
  .chip { flex: 1; min-width: 130px; display: flex; align-items: center; gap: 8px; padding: 8px 12px;
    border-radius: 10px; cursor: pointer; background: var(--secondary-background-color); }
  .chip span { flex: 1; font-size: .85em; color: var(--secondary-text-color); }
  .chip.cost ha-icon { color: #3f6fd8; }
  .chip.save ha-icon { color: #2fb36b; }
  .tabs { display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 6px; }
  .tab { border: 1px solid var(--divider-color); background: none; color: var(--primary-text-color);
    border-radius: 999px; padding: 4px 12px; cursor: pointer; font: inherit; font-size: .85em; }
  .tab.active { background: #3f6fd8; border-color: #3f6fd8; color: #fff; }
  .ib { background: none; border: none; padding: 0 2px; cursor: pointer; color: var(--secondary-text-color); vertical-align: middle; }
  .ib ha-icon { --mdc-icon-size: 17px; }
  .bubble { margin: 4px 0 8px; padding: 8px 12px; border-radius: 10px; font-size: .85em; font-weight: 400; line-height: 1.4;
    background: var(--secondary-background-color); border-left: 3px solid #3f6fd8; }
  .soc { display: flex; align-items: center; gap: 12px; cursor: pointer; }
  .soc-val { font-size: 1.6em; font-weight: 600; min-width: 78px; }
  .soc-bar { position: relative; flex: 1; height: 14px; border-radius: 7px; background: var(--divider-color, #ddd); }
  .soc-bar span { display: block; height: 100%; border-radius: 7px; max-width: 100%; transition: width .4s; }
  .soc-bar i { position: absolute; top: -3px; bottom: -3px; width: 3px; border-radius: 2px; background: var(--primary-text-color); }
  .readings { margin-top: 10px; }
  .readings ha-icon { --mdc-icon-size: 15px; margin-right: 4px; }
  .details-btn { width: 100%; margin-top: 10px; display: flex; align-items: center; gap: 8px;
    padding: 9px 12px; border: 1px solid var(--divider-color); border-radius: 10px;
    background: var(--secondary-background-color); color: var(--primary-text-color);
    font: inherit; font-weight: 600; font-size: .9em; cursor: pointer; transition: filter .15s; }
  .details-btn:hover { filter: brightness(1.08); }
  .details-btn ha-icon { --mdc-icon-size: 20px; color: #2fb36b; }
  .details-btn span { flex: 1; text-align: left; }
  .details-btn .chev { color: var(--secondary-text-color); }
  dialog.details { box-sizing: border-box; width: min(520px, calc(100vw - 24px)); max-height: calc(100vh - 48px); max-height: calc(100dvh - 48px); overflow: hidden;
    padding: 16px; border: none; border-radius: 16px; background: var(--card-background-color, #fff); color: var(--primary-text-color);
    font-family: var(--paper-font-body1_-_font-family, inherit); box-shadow: 0 12px 40px rgba(0,0,0,.4); }
  dialog.details[open] { display: flex; flex-direction: column; }
  .details-body { overflow-y: auto; overscroll-behavior: contain; min-height: 0; }
  .bk { flex: none; min-height: 48px; margin-top: 12px; border: none; border-radius: 12px; background: #1a73e8; color: #fff;
    font: inherit; font-weight: 600; cursor: pointer; }
  .bk:active { background: #1257b0; }
  @media (hover: hover) { .bk:hover { background: #1257b0; } }
  dialog.details::backdrop { background: rgba(0,0,0,.55); }
  .details-head { font-size: 1.2em; font-weight: 600; }
  .details-title { margin: 16px 0 8px; font-weight: 600; }
  .tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(88px, 1fr)); gap: 8px; margin-top: 10px; }
  .tile { display: flex; flex-direction: column; align-items: center; gap: 2px; padding: 8px; border-radius: 10px; background: var(--secondary-background-color); }
  .tile span { font-size: .8em; color: var(--secondary-text-color); }
  .tile[data-info], .cell { cursor: pointer; }
  .cells { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 6px 18px; }
  .cell { display: flex; align-items: center; gap: 8px; min-height: 26px; font-size: .9em; }
  .cell span { width: 1.6em; text-align: right; color: var(--secondary-text-color); }
  .cell b { width: 4.6em; text-align: right; font-variant-numeric: tabular-nums; }
  .cell-bar { flex: 1; height: 10px; border-radius: 5px; overflow: hidden; background: var(--secondary-background-color); }
  .cell-bar i { display: block; height: 100%; border-radius: 5px; background: #2fb36b; }
  .cell.low i, .dot.low { background: #3f6fd8; }
  .cell.high i, .dot.high { background: #f5b301; }
  .aux { cursor: pointer; }
  .care { margin-top: 10px; }
  .advice { margin-top: 10px; padding: 10px 12px; border-radius: 10px; font-size: .9em; background: rgba(245,179,1,.15); border-left: 3px solid #f5b301; }
  .endline.sub { margin: 0 0 0 26px; }
  .seg { display: flex; border: 1px solid var(--divider-color); border-radius: 10px; overflow: hidden; }
  .seg button { flex: 1; padding: 8px 6px; border: none; background: var(--card-background-color, none); color: var(--primary-text-color);
    font: inherit; font-size: .9em; cursor: pointer; }
  .seg button.active { background: #2fb36b; color: #fff; font-weight: 600; cursor: default; }
  .slider { display: flex; align-items: center; gap: 10px; }
  .slider input { flex: 1; accent-color: #2fb36b; }
  .chip-btn:disabled { opacity: .4; cursor: default; }
  .muted { color: var(--secondary-text-color); padding: 10px 0; }
`;

if (!customElements.get("ev-charge-card")) {
  customElements.define("ev-charge-card", EvChargeCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "ev-charge-card",
    name: tr(i18nLang(null), "card_name"),
    description: tr(i18nLang(null), "card_desc"),
    preview: true,
  });
  console.info(`%c EV-CHARGE-CARD %c ${CARD_VERSION} `, "background:#3f6fd8;color:#fff", "background:#222;color:#fff");
}
