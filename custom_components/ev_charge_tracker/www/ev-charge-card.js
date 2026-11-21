/*
 * Carte « Suivi de recharge VE » — servie par l'intégration ev_charge_tracker.
 * type: custom:ev-charge-card
 * entity: binary_sensor.<nom>_en_charge   (obligatoire)
 * title: Ma voiture   (facultatif — par défaut : nom affiché de l'intégration)
 * image: /local/x.png  (facultatif — par défaut : photo choisie dans l'intégration)
 * show_history: true   (facultatif)
 * confirm: true        (facultatif — demander confirmation avant d'arrêter la charge)
 */
const DOMAIN = "ev_charge_tracker";
const CARD_VERSION = "1.3.0";

const SOURCES = [
  { key: "solaire", label: "src_solaire", icon: "mdi:solar-power-variant", color: "#f5b301" },
  { key: "batterie", label: "src_batterie", icon: "mdi:home-battery", color: "#2fb36b" },
  { key: "reseau", label: "src_reseau", icon: "mdi:transmission-tower", color: "#3f6fd8" },
];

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
    plan: "Programmer une heure de fin",
    card_desc: "Session en cours ou dernière charge, répartition solaire / batteries / réseau, coût et historique.",
    card_name: "Suivi de recharge VE",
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
    plan: "Schedule an end time",
    card_desc: "Current or last charging session, solar / battery / grid split, cost and history.",
    card_name: "EV charge tracker",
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
    this._error = null;
    this._images = {};
    this.shadowRoot.addEventListener("click", (ev) => this._onClick(ev));
    this.shadowRoot.addEventListener("input", (ev) => this._onInput(ev, false));
    this.shadowRoot.addEventListener("change", (ev) => this._onInput(ev, true));
  }

  setConfig(config) {
    if (!config || !config.entity) {
      throw new Error(tr(i18nLang(this._hass), "missing_entity"));
    }
    this._config = { show_history: true, confirm: true, ...config };
    this._lastSig = "";
    if (this._hass) this._render();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._confirm || this._editEnd) return; // ne pas redessiner pendant une saisie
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
      ids.push(`end:${m.attributes.end_time || ""}`);
    }
    return ids.map((id) => (id && this._hass.states[id] ? this._hass.states[id].state : "")).join("|");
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
        this._switch(action);
        return;
      }
      this._confirm = action;
      this._endTime = "";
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
      const d = new Date(Date.now() + Number(quick.dataset.quick) * 60000);
      d.setMinutes(Math.ceil(d.getMinutes() / 5) * 5, 0, 0);
      this._endTime = `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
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
      this._endTime = this._endTimeValue() || "";
      this._armTimer();
      this._render();
      return;
    }
    if (ev.target.closest("[data-save-end]")) {
      const endTime = this._endTime;
      this._closePanels(false);
      this._applyEndTime(endTime);
      return;
    }
    if (ev.target.closest("[data-drop-end]")) {
      this._applyEndTime("");
      return;
    }
    const info = ev.target.closest("[data-info]");
    if (info) {
      const e = new Event("hass-more-info", { bubbles: true, composed: true });
      e.detail = { entityId: info.dataset.info };
      this.dispatchEvent(e);
    }
  }

  _onInput(ev, rerender) {
    const t = ev.target;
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
    if (render) {
      this._lastSig = "";
      this._render();
    }
  }

  async _confirmAction(action, endTime) {
    try {
      if (action === "on") {
        if (endTime) {
          await this._service("set_end_time", { end_time: endTime });
        } else if (this._main && this._main.attributes.end_time) {
          await this._service("cancel_end_time", {});
        }
      }
      this._switch(action);
    } catch (err) {
      this._error = String(err && err.message ? err.message : err);
    }
    this._render();
  }

  async _applyEndTime(endTime) {
    try {
      await this._service(endTime ? "set_end_time" : "cancel_end_time", endTime ? { end_time: endTime } : {});
      this._error = null;
    } catch (err) {
      this._error = String(err && err.message ? err.message : err);
    }
    this._render();
  }

  _service(service, data) {
    return this._hass.callService(DOMAIN, service, { entity_id: this._config.entity, ...data });
  }

  _switch(action) {
    const sw = this._main && this._main.attributes.plug_switch_entity;
    if (!sw || !action) return;
    this._hass.callService("switch", action === "on" ? "turn_on" : "turn_off", { entity_id: sw });
  }

  _endTimeValue() {
    const iso = this._main && this._main.attributes.end_time;
    if (!iso) return null;
    const d = new Date(iso);
    return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
  }

  _endTimeLabel(hhmm) {
    if (!hhmm) return "";
    const [h, m] = hhmm.split(":").map(Number);
    const now = new Date();
    const tomorrow = h * 60 + m <= now.getHours() * 60 + now.getMinutes();
    const time = this._lang.startsWith("fr") ? hhmm.replace(":", " h ") : hhmm;
    return `${time}${tomorrow ? this._t("tomorrow") : ""}`;
  }

  _timePicker() {
    const v = this._endTime;
    const chip = (attr, label, active) =>
      `<button class="chip-btn ${active ? "active" : ""}" ${attr}>${label}</button>`;
    return `<div class="endtime">
      <div class="endtime-title"><ha-icon icon="mdi:clock-end"></ha-icon>${this._t("end_time")} <span class="soft">${this._t("optional")}</span></div>
      <div class="chips">
        ${chip("data-noend", this._t("normal_end"), !v)}
        ${chip('data-quick="60"', "+1 h", false)}
        ${chip('data-quick="120"', "+2 h", false)}
        ${chip('data-quick="240"', "+4 h", false)}
        <input class="time-input" type="time" step="300" data-endtime value="${v}">
      </div>
      <div class="hint">${v ? this._t("cut_at", { t: this._endTimeLabel(v) }) : this._t("full_charge")}</div>
    </div>`;
  }

  _renderControl(sw, live, title) {
    if (!sw) return "";
    const on = sw.state === "on";
    const unavailable = ["unavailable", "unknown"].includes(sw.state);
    const error = this._error ? `<div class="error">${this._error}</div>` : "";

    if (this._confirm) {
      const stop = this._confirm === "off";
      const question = stop
        ? live
          ? this._t("q_stop_live", { name: title })
          : this._t("q_stop", { name: title })
        : this._t("q_start", { name: title });
      return `<div class="confirm ${stop ? "stop" : "start"}">
        <div class="confirm-head"><ha-icon icon="mdi:help-circle-outline"></ha-icon><span class="confirm-text">${question}</span></div>
        ${stop ? "" : this._timePicker()}
        <div class="confirm-actions">
          <button class="btn ghost" data-cancel>${this._t("cancel")}</button>
          <button class="btn ${stop ? "stop" : "start"}" data-confirm>${stop ? this._t("yes_stop") : this._t("yes_start")}</button>
        </div>
      </div>${error}`;
    }

    if (this._editEnd) {
      return `<div class="confirm start">
        ${this._timePicker()}
        <div class="confirm-actions">
          <button class="btn ghost" data-cancel>${this._t("cancel")}</button>
          <button class="btn start" data-save-end>${this._t("validate")}</button>
        </div>
      </div>${error}`;
    }

    const label = on ? (live ? this._t("btn_stop_live") : this._t("btn_stop")) : this._t("btn_start");
    const icon = on ? "mdi:stop-circle-outline" : "mdi:play-circle-outline";
    const end = this._endTimeValue();
    const endLine = on && !unavailable
      ? end
        ? `<div class="endline"><ha-icon icon="mdi:clock-end"></ha-icon>
            <span>${this._t("planned")} <b>${this._endTimeLabel(end)}</b></span>
            <button class="link" data-edit-end>${this._t("edit")}</button>
            <button class="link" data-drop-end>${this._t("remove")}</button></div>`
        : `<div class="endline"><button class="link" data-edit-end><ha-icon icon="mdi:clock-plus-outline"></ha-icon>${this._t("plan")}</button></div>`
      : "";
    return `<button class="control ${on ? "stop" : "start"}" data-ask="${on ? "off" : "on"}" ${unavailable ? "disabled" : ""}>
      <ha-icon icon="${unavailable ? "mdi:power-plug-off-outline" : icon}"></ha-icon>
      <span>${unavailable ? this._t("unavailable") : label}</span>
    </button>${endLine}${error}`;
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
      this.shadowRoot.innerHTML = `<ha-card><div class="warn">${this._t("not_found", { id: this._config.entity })}</div></ha-card>`;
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

    let status = { text: this._t("st_idle"), cls: "idle", icon: "mdi:power-plug-off-outline" };
    if (live) status = { text: this._t("st_live"), cls: "live", icon: "mdi:battery-charging" };
    else if (plugged) status = { text: this._t("st_ready"), cls: "ready", icon: "mdi:power-plug-outline" };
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

    const hist = this._renderHistory();

    this.shadowRoot.innerHTML = `
      <style>${STYLE}</style>
      <ha-card>
        <div class="head">
          ${image ? `<img class="vehicle ${live ? "charging" : ""}" src="${image}" alt="">` : ""}
          <div class="head-info">
            <div class="title">${title}</div>
            <div class="pill ${status.cls}" data-info="${this._config.entity}">
              <ha-icon icon="${status.icon}"></ha-icon>${status.text}
            </div>
            <div class="power" ${a.plug_power_entity ? `data-info="${a.plug_power_entity}"` : ""}>
              <span class="power-val">${power === null ? "—" : Math.round(power)}</span><span class="power-unit">W</span>
            </div>
          </div>
        </div>
        ${this._renderControl(sw, live, title)}
        ${liveBar}

        <div class="section">
          <div class="section-title">${live ? this._t("live_title") : this._t("last_title")}</div>
          <div class="facts">
            <div class="fact" data-info="${this._id("session_debut")}"><span>${this._t("start")}</span><b>${this._date(this._id("session_debut"))}</b></div>
            <div class="fact" data-info="${this._id("session_fin")}"><span>${this._t("end")}</span><b>${live ? this._t("ongoing") : this._date(this._id("session_fin"))}</b></div>
            <div class="fact" data-info="${this._id("session_duree")}"><span>${this._t("duration")}</span><b>${this._duration(this._num(this._id("session_duree")))}</b></div>
            <div class="fact" data-info="${this._id("session_energie")}"><span>${this._t("energy")}</span><b>${this._fmt(this._num(this._id("session_energie")), 2)} kWh</b></div>
          </div>
          <div class="split">
            ${this._donut(session)}
            <div class="legend">${this._legend(session)}</div>
          </div>
          <div class="money">
            <div class="chip cost" data-info="${this._id("session_cout")}"><ha-icon icon="mdi:cash-minus"></ha-icon><span>${this._t("cost")}</span><b>${this._money(this._num(this._id("session_cout")))}</b></div>
            <div class="chip save" data-info="${this._id("session_economie")}"><ha-icon icon="mdi:piggy-bank-outline"></ha-icon><span>${this._t("saved")}</span><b>${this._money(this._num(this._id("session_economie")))}</b></div>
          </div>
        </div>
        ${hist}
      </ha-card>`;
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
      <div class="section-title">${this._t("history")}</div>
      <div class="tabs">${tabs}</div>
      ${body}
    </div>`;
  }
}

const STYLE = `
  ha-card { padding: 16px; overflow: hidden; }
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
