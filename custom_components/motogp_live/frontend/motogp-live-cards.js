/*
 * MotoGP Live – cartes de tableau de bord.
 * Chargées automatiquement par l'intégration motogp_live (aucune ressource à ajouter).
 *
 *   custom:motogp-circuit-card     Grand Prix à venir / en cours : tracé, piste, compte à rebours, séances
 *   custom:motogp-standings-card   Classement : podium avec photos, pilotes suivis, classement complet
 *   custom:motogp-calendar-card    Prochaines manches de la saison
 */

const CARDS_VERSION = "0.1.3";

/* ------------------------------------------------------------------ outils */

const esc = (v) =>
  String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

const flagUrl = (iso, w = 80) => (iso ? `https://flagcdn.com/w${w}/${String(iso).toLowerCase()}.png` : "");

const LIVE_CODES = ["RAC", "SPR"];

function lang(hass) {
  return (hass && hass.locale && hass.locale.language) || (hass && hass.language) || "fr";
}

function tz(hass) {
  // Respecte le réglage « fuseau du serveur / du navigateur » de l'utilisateur
  const choice = hass && hass.locale && hass.locale.time_zone;
  if (choice === "local" || choice === "browser") return undefined;
  return (hass && hass.config && hass.config.time_zone) || undefined;
}

function fmt(hass, date, opts) {
  try {
    return new Intl.DateTimeFormat(lang(hass), { timeZone: tz(hass), ...opts }).format(date);
  } catch (e) {
    return new Intl.DateTimeFormat("fr", opts).format(date);
  }
}

const time = (hass, d) => fmt(hass, d, { hour: "2-digit", minute: "2-digit" });
const dayShort = (hass, d) => fmt(hass, d, { weekday: "short", day: "numeric" });
const dayLong = (hass, d) => fmt(hass, d, { weekday: "long", day: "numeric", month: "long" });

function dateRange(hass, a, b) {
  const same = fmt(hass, a, { month: "numeric" }) === fmt(hass, b, { month: "numeric" });
  if (same) return `${fmt(hass, a, { day: "numeric" })}–${fmt(hass, b, { day: "numeric", month: "short" })}`;
  return `${fmt(hass, a, { day: "numeric", month: "short" })} – ${fmt(hass, b, { day: "numeric", month: "short" })}`;
}

function countdown(target, now = new Date()) {
  let s = Math.max(0, Math.floor((target - now) / 1000));
  const d = Math.floor(s / 86400);
  s -= d * 86400;
  const h = Math.floor(s / 3600);
  s -= h * 3600;
  return { d, h, m: Math.floor(s / 60) };
}

function splitName(full) {
  const parts = String(full || "").trim().split(/\s+/);
  if (parts.length < 2) return { first: "", last: parts[0] || "" };
  return { first: parts.slice(0, -1).join(" "), last: parts[parts.length - 1] };
}

function fireMoreInfo(node, entityId) {
  if (!entityId) return;
  node.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId }, bubbles: true, composed: true }));
}

function stateOf(hass, id) {
  return hass && hass.states ? hass.states[id] : undefined;
}

/* ------------------------------------------------------------------ styles communs */

const BASE_CSS = `
  :host {
    --mgp-accent: var(--motogp-accent-color, #e10600);
    --mgp-text: var(--primary-text-color);
    --mgp-muted: var(--secondary-text-color);
    --mgp-surface: color-mix(in srgb, var(--primary-text-color) 5%, transparent);
    --mgp-surface-2: color-mix(in srgb, var(--primary-text-color) 9%, transparent);
    --mgp-line: var(--divider-color, color-mix(in srgb, var(--primary-text-color) 12%, transparent));
    display: block;
  }
  ha-card { overflow: hidden; container-type: inline-size; }
  .clickable { cursor: pointer; }
  .clickable:focus-visible { outline: 2px solid var(--mgp-accent); outline-offset: -2px; }
  .eyebrow {
    font-size: 11px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase;
    color: var(--mgp-muted);
  }
  .pill {
    display: inline-flex; align-items: center; gap: 4px;
    font-size: 11px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase;
    padding: 2px 8px; border-radius: 999px; background: var(--mgp-surface-2); color: var(--mgp-text);
  }
  .pill.accent { background: var(--mgp-accent); color: #fff; }
  .pill.live { background: #16a34a; color: #fff; }
  .pill.live::before {
    content: ""; width: 6px; height: 6px; border-radius: 50%; background: #fff;
    animation: blink 1.2s infinite;
  }
  @keyframes blink { 50% { opacity: .25; } }
  .flag { width: 28px; height: 19px; object-fit: cover; border-radius: 3px; flex: none;
    box-shadow: 0 0 0 1px color-mix(in srgb, var(--primary-text-color) 15%, transparent); }
  .tabular { font-variant-numeric: tabular-nums; }
  .empty { padding: 24px 16px; text-align: center; color: var(--mgp-muted); }
  .chev { transition: transform .2s; color: var(--mgp-muted); --mdc-icon-size: 20px; }
  .open .chev { transform: rotate(180deg); }
  .footer { display: flex; justify-content: center; padding: 4px 0 10px; }
  .btn {
    font: inherit; font-size: 13px; font-weight: 600; color: var(--mgp-accent);
    background: none; border: 0; padding: 6px 12px; border-radius: 8px; cursor: pointer;
  }
  .btn:hover { background: var(--mgp-surface); }
`;

/* ------------------------------------------------------------------ base des cartes */

class MotoGPCardBase extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._expanded = false;
    this._open = new Set();
  }

  setConfig(config) {
    if (!config) throw new Error("Configuration invalide");
    this._config = { categorie: "motogp", affichage: "complet", on_click: "deplier", ...config };
    this._expanded = this._config.affichage !== "compact";
    this._sig = null;
    this._render();
  }

  get _cat() {
    return this._config.categorie || "motogp";
  }

  _entityIds() {
    return [];
  }

  set hass(hass) {
    this._hass = hass;
    const sig = this._entityIds().map((id) => hass.states[id]).concat([hass.locale, hass.themes && hass.themes.darkMode]);
    if (this._sig && sig.length === this._sig.length && sig.every((v, i) => v === this._sig[i])) return;
    this._sig = sig;
    this._render();
  }

  connectedCallback() {
    // Compte à rebours et séance « en direct » : rafraîchissement chaque minute
    this._timer = setInterval(() => this._render(), 60000);
  }

  disconnectedCallback() {
    clearInterval(this._timer);
  }

  getCardSize() {
    return this._expanded ? 8 : 2;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  _handleClick(entityId, toggle) {
    const action = this._config.on_click;
    if (action === "aucun") return;
    if (action === "plus_d_infos") return fireMoreInfo(this, entityId);
    toggle();
    this._render();
  }

  _bind() {
    this.shadowRoot.querySelectorAll("[data-action]").forEach((el) => {
      const run = (ev) => {
        ev.stopPropagation();
        const [kind, arg] = el.dataset.action.split(":");
        if (kind === "card") {
          this._handleClick(arg, () => (this._expanded = !this._expanded));
        } else if (kind === "row") {
          this._handleClick(el.dataset.entity, () => (this._open.has(arg) ? this._open.delete(arg) : this._open.add(arg)));
        } else if (kind === "toggle") {
          this._open.has(arg) ? this._open.delete(arg) : this._open.add(arg);
          this._render();
        } else if (kind === "all") {
          this._showAll = !this._showAll;
          this._render();
        }
      };
      el.addEventListener("click", run);
      el.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          run(ev);
        }
      });
    });
  }

  _render() {
    if (!this._config || !this._hass) return;
    this.shadowRoot.innerHTML = `<style>${BASE_CSS}${this.constructor.css || ""}</style>${this._html()}`;
    this._bind();
  }
}

/* ================================================================== CARTE CIRCUIT */

class MotoGPCircuitCard extends MotoGPCardBase {
  static getStubConfig() {
    return { categorie: "motogp", affichage: "complet" };
  }

  static getConfigElement() {
    return document.createElement("motogp-circuit-card-editor");
  }

  _entityIds() {
    return [`sensor.${this._cat}_prochain_gp`, `sensor.${this._cat}_manches_restantes`, `image.${this._cat}_trace_circuit`];
  }

  getCardSize() {
    return this._expanded ? 9 : 2;
  }

  static css = `
    .hero {
      position: relative; color: #fff; padding: 16px; min-height: 150px;
      background: linear-gradient(135deg, #15151e 0%, #2b2b36 60%, var(--mgp-accent) 160%);
      display: grid; grid-template-columns: 1fr; gap: 8px;
    }
    .hero .bg { position: absolute; inset: 0; background-size: cover; background-position: center; opacity: .35; }
    .hero .shade { position: absolute; inset: 0; background: linear-gradient(90deg, rgba(10,10,16,.92) 0%, rgba(10,10,16,.55) 60%, rgba(10,10,16,.35) 100%); }
    .hero > *:not(.bg):not(.shade) { position: relative; }
    .hero .top { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }
    .hero .pill { background: rgba(255,255,255,.16); color: #fff; }
    .hero .pill.accent { background: var(--mgp-accent); }
    .hero .pill.live { background: #16a34a; }
    .title { display: flex; align-items: center; gap: 10px; margin-top: 4px; }
    .title .flag { width: 40px; height: 27px; box-shadow: 0 0 0 1px rgba(255,255,255,.25); }
    .title h2 { margin: 0; font-size: 24px; line-height: 1.1; font-weight: 800; letter-spacing: -.01em; text-transform: uppercase; }
    .sub { font-size: 14px; opacity: .85; }
    .trace-wrap { display: flex; align-items: center; justify-content: center; height: 210px; padding: 6px 4px 2px; }
    .trace { width: 100%; height: 100%; object-fit: contain; }
    .trace.white { filter: brightness(0) invert(1) drop-shadow(0 2px 6px rgba(0,0,0,.6)); }
    .count { display: flex; gap: 6px; margin-top: 6px; }
    .count div { background: rgba(255,255,255,.12); border-radius: 8px; padding: 4px 8px; text-align: center; min-width: 44px; }
    .count b { display: block; font-size: 22px; line-height: 1.1; }
    .count span { font-size: 10px; letter-spacing: .08em; text-transform: uppercase; opacity: .75; }
    .stats { display: grid; grid-template-columns: repeat(2, 1fr); border-bottom: 1px solid var(--mgp-line); }
    .stat { padding: 10px 12px; border-top: 1px solid var(--mgp-line); }
    .stat:nth-child(odd) { border-right: 1px solid var(--mgp-line); }
    .stat b { display: block; font-size: 18px; color: var(--mgp-text); }
    .stat small { color: var(--mgp-muted); font-size: 12px; }
    .sessions { padding: 4px 0 8px; }
    .day { padding: 10px 16px 4px; }
    .sess { display: grid; grid-template-columns: 54px 1fr auto; gap: 10px; align-items: center; padding: 7px 16px; }
    .sess .t { font-weight: 700; color: var(--mgp-text); }
    .sess .n { color: var(--mgp-text); }
    .sess.main .n { font-weight: 800; }
    .sess.main { border-left: 3px solid var(--mgp-accent); padding-left: 13px; }
    .sess.done { opacity: .45; }
    .sess.done .n { text-decoration: line-through; }
    .note { padding: 12px 16px; color: var(--mgp-muted); font-size: 13px; }
    .toggle { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 12px 16px; }
    .toggle:hover { background: var(--mgp-surface); }
    .toggle .hint { color: var(--mgp-text); font-size: 14px; margin-top: 2px; }
    /* compact */
    .compact { display: flex; align-items: center; gap: 12px; padding: 12px 14px; }
    .compact .grow { flex: 1; min-width: 0; }
    .compact .name { font-weight: 800; text-transform: uppercase; color: var(--mgp-text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .compact .meta { font-size: 13px; color: var(--mgp-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .compact .right { text-align: right; flex: none; }
    .compact .big { font-size: 22px; font-weight: 800; color: var(--mgp-accent); line-height: 1; }
    .compact .mini-trace { width: 56px; height: 40px; object-fit: contain; flex: none; }
    .compact .mini-trace.white { filter: brightness(0); opacity: .7; }
    .dark .compact .mini-trace.white { filter: brightness(0) invert(1); opacity: .85; }
    @container (min-width: 520px) {
      .hero { grid-template-columns: 1fr 1.1fr; align-items: center; padding: 20px; min-height: 230px; }
      .trace-wrap { height: 230px; }
      .title h2 { font-size: 30px; }
      .stats { grid-template-columns: repeat(4, 1fr); }
      .stat:nth-child(odd) { border-right: 0; }
      .stat:not(:last-child) { border-right: 1px solid var(--mgp-line); }
      .sessions { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); }
    }
  `;

  _gp() {
    const st = stateOf(this._hass, `sensor.${this._cat}_prochain_gp`);
    if (!st || ["unknown", "unavailable"].includes(st.state)) return null;
    return st;
  }

  _html() {
    const st = this._gp();
    if (!st) return `<ha-card><div class="empty">Aucun Grand Prix à venir pour le moment.</div></ha-card>`;
    const dark = this._hass.themes && this._hass.themes.darkMode ? "dark" : "";
    return `<ha-card class="${dark}">${this._expanded ? this._full(st) : this._compact(st)}</ha-card>`;
  }

  _status(a) {
    const now = new Date();
    const sessions = (a.sessions || []).map((s) => ({ ...s, d: new Date(s.debut), f: new Date(s.fin) }));
    const live = sessions.find((s) => s.d <= now && now <= s.f);
    const next = sessions.find((s) => s.d > now);
    return { now, sessions, live, next };
  }

  _traceSrc(a) {
    const img = stateOf(this._hass, `image.${this._cat}_trace_circuit`);
    if (img && img.state !== "unavailable" && img.attributes.entity_picture) return img.attributes.entity_picture;
    return a.trace;
  }

  _traceClass() {
    return this._config.trace === "original" ? "" : "white";
  }

  _compact(st) {
    const a = st.attributes;
    const h = this._hass;
    const { live, next } = this._status(a);
    const debut = new Date(a.debut);
    let right;
    if (live) right = `<span class="pill live">En direct</span><div class="meta">${esc(live.nom)}</div>`;
    else if (a.en_cours && next) right = `<div class="big tabular">${time(h, next.d)}</div><div class="meta">${esc(next.nom)} · ${dayShort(h, next.d)}</div>`;
    else {
      const c = countdown(debut);
      right = `<div class="big tabular">J-${c.d}</div><div class="meta">${dateRange(h, debut, new Date(a.fin))}</div>`;
    }
    const flag = a.drapeau || flagUrl(a.pays_iso);
    const trace = this._config.trace_compact !== false && a.trace
      ? `<img class="mini-trace ${this._traceClass()}" src="${esc(this._traceSrc(a))}" alt="" loading="lazy">` : "";
    return `
      <div class="compact clickable" tabindex="0" role="button" data-action="card:${esc(st.entity_id)}">
        ${flag ? `<img class="flag" src="${esc(flag)}" alt="${esc(a.pays_iso || "")}">` : ""}
        <div class="grow">
          <div class="eyebrow">Manche ${esc(a.manche)}</div>
          <div class="name">${esc(st.state)}</div>
          <div class="meta">${esc(a.circuit || "")}</div>
        </div>
        ${trace}
        <div class="right">${right}</div>
      </div>`;
  }

  _full(st) {
    const a = st.attributes;
    const h = this._hass;
    const total = stateOf(h, `sensor.${this._cat}_manches_restantes`);
    const totalTxt = total && total.attributes.total_manches ? `/${total.attributes.total_manches}` : "";
    const debut = new Date(a.debut);
    const fin = new Date(a.fin);
    const { now, sessions, live } = this._status(a);
    const flag = a.drapeau || flagUrl(a.pays_iso);
    const bg = this._config.image_fond !== false && a.image_fond ? `<div class="bg" style="background-image:url('${esc(a.image_fond)}')"></div>` : "";
    const place = [a.ville, a.pays].filter(Boolean).join(", ");

    let status;
    if (live) status = `<span class="pill live">${esc(live.nom)} en direct</span>`;
    else if (a.en_cours) status = `<span class="pill live">Week-end en cours</span>`;
    else {
      const c = countdown(debut, now);
      status = `<div class="count tabular"><div><b>${c.d}</b><span>jours</span></div><div><b>${c.h}</b><span>h</span></div><div><b>${c.m}</b><span>min</span></div></div>`;
    }

    const trace = a.trace || a.trace_detaille;
    const useInfo = this._config.trace === "detaille" && a.trace_detaille;
    const traceHtml = trace
      ? `<div class="trace-wrap"><img class="trace ${useInfo ? "" : this._traceClass()}" src="${esc(useInfo ? a.trace_detaille : this._traceSrc(a))}" alt="Tracé du circuit"></div>`
      : "";

    const collapsible = this._config.affichage === "compact" || this._config.on_click === "plus_d_infos";
    const hero = `
      <div class="hero ${collapsible ? "clickable" : ""}" ${collapsible ? `tabindex="0" role="button" data-action="card:${esc(st.entity_id)}"` : ""}>
        ${bg}<div class="shade"></div>
        <div>
          <div class="top">
            <span class="pill accent">Manche ${esc(a.manche)}${totalTxt}</span>
            <span class="pill">${dateRange(h, debut, fin)} ${fmt(h, fin, { year: "numeric" })}</span>
          </div>
          <div class="title">${flag ? `<img class="flag" src="${esc(flag)}" alt="">` : ""}<h2>${esc(st.state)}</h2></div>
          <div class="sub">${esc(a.circuit || "")}${place ? ` · ${esc(place)}` : ""}</div>
          ${status}
        </div>
        ${traceHtml}
      </div>`;

    const stats = [];
    if (a.longueur_m) stats.push([`${(a.longueur_m / 1000).toLocaleString(lang(h), { minimumFractionDigits: 3 })} km`, "Longueur"]);
    if (a.virages_gauche != null || a.virages_droite != null)
      stats.push([`${(a.virages_gauche || 0) + (a.virages_droite || 0)}`, `Virages · ${a.virages_gauche || 0} G / ${a.virages_droite || 0} D`]);
    if (a.ligne_droite_m) stats.push([`${Number(a.ligne_droite_m).toLocaleString(lang(h))} m`, "Plus longue ligne droite"]);
    if (a.largeur_m) stats.push([`${a.largeur_m} m`, "Largeur"]);
    else if (a.construit_en) stats.push([`${a.construit_en}`, "Construit en"]);
    const statsHtml = this._config.caracteristiques !== false && stats.length
      ? `<div class="stats">${stats.map(([v, l]) => `<div class="stat"><b class="tabular">${esc(v)}</b><small>${esc(l)}</small></div>`).join("")}</div>`
      : "";

    let sessHtml = "";
    const mode = this._config.seances === false || this._config.seances === "masque" ? "masque"
      : this._config.seances === true || this._config.seances === "deplie" ? "deplie" : "replie";
    if (mode !== "masque") {
      if (!sessions.length) sessHtml = `<div class="note">Horaires des séances pas encore publiés.</div>`;
      else if (mode === "replie" && !this._open.has("seances")) {
        const nxt = live || sessions.find((x) => x.d > now);
        const hint = nxt ? `${live ? "En direct" : "Prochaine"} : ${esc(nxt.nom)} · ${dayShort(h, nxt.d)} ${time(h, nxt.d)}` : "Toutes les séances sont terminées";
        sessHtml = `<div class="toggle clickable" tabindex="0" role="button" data-action="toggle:seances">
          <div><div class="eyebrow">Horaires des séances</div><div class="hint">${hint}</div></div>
          <ha-icon class="chev" icon="mdi:chevron-down"></ha-icon></div>`;
      } else {
        const byDay = new Map();
        sessions.forEach((s) => {
          const k = fmt(h, s.d, { year: "numeric", month: "numeric", day: "numeric" });
          if (!byDay.has(k)) byDay.set(k, []);
          byDay.get(k).push(s);
        });
        sessHtml = `<div class="sessions">${[...byDay.values()]
          .map(
            (list) => `<div><div class="day eyebrow">${esc(dayLong(h, list[0].d))}</div>${list
              .map((s) => {
                const isLive = s.d <= now && now <= s.f;
                const cls = [LIVE_CODES.includes(s.code) ? "main" : "", s.f < now ? "done" : ""].join(" ");
                return `<div class="sess ${cls}"><span class="t tabular">${time(h, s.d)}</span><span class="n">${esc(s.nom)}</span>${
                  isLive ? `<span class="pill live">Direct</span>` : ""
                }</div>`;
              })
              .join("")}</div>`
          )
          .join("")}</div>`;
        if (mode === "replie")
          sessHtml = `<div class="toggle open clickable" tabindex="0" role="button" data-action="toggle:seances">
            <div class="eyebrow">Horaires des séances</div><ha-icon class="chev" icon="mdi:chevron-down"></ha-icon></div>` + sessHtml;
      }
    }
    return hero + statsHtml + sessHtml;
  }
}

/* ================================================================== CARTE CLASSEMENT */

class MotoGPStandingsCard extends MotoGPCardBase {
  static getStubConfig() {
    return { categorie: "motogp", affichage: "complet", nationalites: ["FR"], pilotes: [] };
  }

  static getConfigElement() {
    return document.createElement("motogp-standings-card-editor");
  }

  _entityIds() {
    return [`sensor.${this._cat}_classement_pilotes`, `sensor.${this._cat}_prochain_gp`];
  }

  getCardSize() {
    return this._expanded ? 8 : 4;
  }

  static css = `
    .head { display: flex; flex-direction: column; gap: 2px; padding: 14px 16px 6px; }
    .head h3 { margin: 0; font-size: 18px; font-weight: 800; text-transform: uppercase; color: var(--mgp-text); }
    .podium { display: grid; grid-template-columns: 1fr 1.15fr 1fr; align-items: end; gap: 8px; padding: 8px 12px 0; max-width: 560px; margin: 0 auto; }
    .step { display: flex; flex-direction: column; align-items: center; text-align: center; min-width: 0; }
    .avatar {
      position: relative; border-radius: 50%; overflow: hidden; flex: none;
      background: linear-gradient(160deg, var(--team, #555) 0%, color-mix(in srgb, var(--team, #555) 30%, #000) 100%);
      box-shadow: 0 0 0 3px var(--ha-card-background, var(--card-background-color, #fff)), 0 0 0 5px var(--team, #888), 0 0 0 6px var(--mgp-line);
      display: flex; align-items: flex-end; justify-content: center;
    }
    .avatar img { width: 100%; height: 100%; object-fit: cover; object-position: top; }
    .avatar ha-icon { color: #fff; margin-bottom: 18%; }
    .step .avatar { width: 72px; height: 72px; margin: 6px 0 10px; }
    .step.p1 .avatar { width: 96px; height: 96px; }
    .step .nm { font-size: 12px; color: var(--mgp-muted); line-height: 1.1; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .step .ln { font-size: 15px; font-weight: 800; text-transform: uppercase; color: var(--mgp-text); line-height: 1.15; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .step .pts { font-size: 13px; color: var(--mgp-muted); margin: 2px 0 6px; }
    .block {
      width: 100%; border-radius: 10px 10px 0 0; color: #fff; font-weight: 900; font-size: 22px;
      display: flex; align-items: flex-start; justify-content: center; padding-top: 6px;
      background: var(--team, #666);
      background-image: linear-gradient(180deg, rgba(255,255,255,.18), rgba(0,0,0,.15));
    }
    .p1 .block { height: 64px; } .p2 .block { height: 46px; } .p3 .block { height: 34px; }
    .rows { border-top: 1px solid var(--mgp-line); }
    .row { display: grid; grid-template-columns: 30px 40px 1fr auto; gap: 10px; align-items: center; padding: 8px 16px; border-bottom: 1px solid var(--mgp-line); }
    .row:last-child { border-bottom: 0; }
    .row .pos { font-size: 18px; font-weight: 900; color: var(--mgp-text); text-align: center; }
    .row .avatar { width: 40px; height: 40px; box-shadow: 0 0 0 2px var(--team, #888), 0 0 0 3px var(--mgp-line); }
    .row .who { min-width: 0; }
    .row .who .ln { font-weight: 800; color: var(--mgp-text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; display: flex; align-items: center; gap: 6px; }
    .row .who .ln .flag { width: 18px; height: 12px; }
    .row .who small { display: block; color: var(--mgp-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; border-left: 3px solid var(--team, #888); padding-left: 6px; margin-top: 2px; }
    .row .score { text-align: right; }
    .row .score b { display: block; font-size: 17px; color: var(--mgp-text); }
    .row .score small { color: var(--mgp-muted); }
    .row.fav { background: var(--mgp-surface); }
    .details { grid-column: 1 / -1; display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; padding-top: 6px; }
    .details div { background: var(--mgp-surface-2); border-radius: 8px; padding: 6px; text-align: center; }
    .details b { display: block; color: var(--mgp-text); font-size: 16px; }
    .details small { color: var(--mgp-muted); font-size: 11px; }
    .sep { padding: 10px 16px 4px; }
    @container (min-width: 520px) {
      .podium { padding: 8px 24px 0; gap: 14px; }
      .step .avatar { width: 92px; height: 92px; }
      .step.p1 .avatar { width: 120px; height: 120px; }
      .step .ln { font-size: 18px; }
    }
  `;

  _rows() {
    const st = stateOf(this._hass, `sensor.${this._cat}_classement_pilotes`);
    return { st, rows: (st && st.attributes.classement) || [] };
  }

  _photo(r) {
    if (r.photo) return r.photo;
    const s = stateOf(this._hass, `sensor.${this._cat}_pilote_${r.numero}`);
    return s && s.attributes.entity_picture;
  }

  _team(r) {
    const c = r.couleur_equipe;
    return c && /^#?[0-9a-f]{3,8}$/i.test(c) ? (c.startsWith("#") ? c : `#${c}`) : "var(--mgp-accent)";
  }

  _avatar(r) {
    const p = this._photo(r);
    return `<div class="avatar" style="--team:${this._team(r)}">${
      p ? `<img src="${esc(p)}" alt="${esc(r.pilote)}" loading="lazy">` : `<ha-icon icon="mdi:racing-helmet"></ha-icon>`
    }</div>`;
  }

  _riderEntity(r) {
    return `sensor.${this._cat}_pilote_${r.numero}`;
  }

  _podium(rows) {
    const order = [rows[1], rows[0], rows[2]];
    const cls = ["p2", "p1", "p3"];
    return `<div class="podium">${order
      .map((r, i) => {
        if (!r) return "<div></div>";
        const n = splitName(r.pilote);
        return `<div class="step ${cls[i]} clickable" tabindex="0" role="button" data-action="row:${esc(r.numero)}" data-entity="${esc(this._riderEntity(r))}" style="--team:${this._team(r)}">
          ${this._avatar(r)}
          <div class="nm">${esc(n.first)}</div>
          <div class="ln">${esc(n.last)}</div>
          <div class="pts tabular">${esc(r.points)} pts</div>
          <div class="block">${esc(r.position)}</div>
        </div>`;
      })
      .join("")}</div>${rows.slice(0, 3).filter((r) => this._open.has(String(r.numero))).map((r) => `<div class="row">${this._details(r)}</div>`).join("")}`;
  }

  _details(r) {
    const items = [
      [r.victoires, "Victoires"],
      [r.podiums, "Podiums"],
      [r.victoires_sprint, "Vict. sprint"],
      [r.podiums_sprint, "Podiums sprint"],
    ];
    return `<div class="details">${items.map(([v, l]) => `<div><b class="tabular">${esc(v ?? 0)}</b><small>${l}</small></div>`).join("")}</div>`;
  }

  _row(r, fav) {
    const open = this._open.has(String(r.numero));
    const gap = r.ecart_leader ? `-${r.ecart_leader}` : "";
    return `<div class="row ${fav ? "fav" : ""} clickable ${open ? "open" : ""}" tabindex="0" role="button" data-action="row:${esc(r.numero)}" data-entity="${esc(this._riderEntity(r))}" style="--team:${this._team(r)}">
      <div class="pos tabular">${esc(r.position)}</div>
      ${this._avatar(r)}
      <div class="who"><div class="ln">${r.pays ? `<img class="flag" src="${flagUrl(r.pays, 40)}" alt="${esc(r.pays)}">` : ""}${esc(r.pilote)} <span style="color:var(--mgp-muted);font-weight:600">#${esc(r.numero)}</span></div><small>${esc(r.equipe || "")}</small></div>
      <div class="score"><b class="tabular">${esc(r.points)}</b><small class="tabular">${esc(gap)}</small></div>
      ${open ? this._details(r) : ""}
    </div>`;
  }

  _html() {
    const { st, rows } = this._rows();
    if (!st || !rows.length) return `<ha-card><div class="empty">Classement indisponible.</div></ha-card>`;
    const a = st.attributes;
    const nat = (this._config.nationalites || ["FR"]).map((x) => String(x).toUpperCase());
    const picked = this._config.pilotes || [];
    const podium = this._config.podium !== false && this._expanded;
    const start = podium ? 3 : 0;
    const top = podium ? [] : rows.slice(0, 3);
    const favs = rows.slice(3).filter((r) => nat.includes(String(r.pays || "").toUpperCase()) || picked.includes(r.pilote));
    let list = [...top, ...favs].sort((x, y) => (x.position || 99) - (y.position || 99));
    if (this._showAll) list = rows.slice(start);
    const favSet = new Set(favs.map((r) => r.numero));

    const gp = stateOf(this._hass, `sensor.${this._cat}_prochain_gp`);
    const title = a.saison_precedente ? `Classement final ${a.saison}` : `Championnat ${a.saison}`;
    const subtitle =
      a.saison_precedente && gp && gp.attributes.debut
        ? `Saison ${gp.attributes.saison} : départ le ${fmt(this._hass, new Date(gp.attributes.debut), { day: "numeric", month: "long" })}`
        : "Pilotes";

    return `<ha-card>
      <div class="head clickable" tabindex="0" role="button" data-action="card:${esc(st.entity_id)}">
        <h3>${esc(title)}</h3><span class="eyebrow">${esc(subtitle)}</span>
      </div>
      ${podium ? this._podium(rows) : ""}
      ${list.length ? `<div class="rows">${list.map((r) => this._row(r, favSet.has(r.numero) && !this._showAll ? true : false)).join("")}</div>` : ""}
      ${this._config.bouton_tout !== false ? `<div class="footer"><button class="btn" data-action="all">${this._showAll ? "Réduire" : `Classement complet (${rows.length})`}</button></div>` : ""}
    </ha-card>`;
  }
}

/* ================================================================== CARTE CALENDRIER */

class MotoGPCalendarCard extends MotoGPCardBase {
  static getStubConfig() {
    return { categorie: "motogp", nombre: 5 };
  }

  static getConfigElement() {
    return document.createElement("motogp-calendar-card-editor");
  }

  _entityIds() {
    return [`sensor.${this._cat}_manches_restantes`, `sensor.${this._cat}_prochain_gp`];
  }

  getCardSize() {
    return 2 + (this._config.nombre || 5);
  }

  static css = `
    .head { display: flex; flex-direction: column; gap: 2px; padding: 14px 16px 8px; }
    .head h3 { margin: 0; font-size: 18px; font-weight: 800; text-transform: uppercase; color: var(--mgp-text); }
    .gp { display: grid; grid-template-columns: 34px 28px 1fr auto 20px; gap: 10px; align-items: center; padding: 10px 16px; border-top: 1px solid var(--mgp-line); }
    .gp .rd { font-weight: 900; color: var(--mgp-muted); text-align: center; font-size: 13px; background: var(--mgp-surface-2); border-radius: 6px; padding: 3px 0; }
    .gp .nm { font-weight: 800; text-transform: uppercase; color: var(--mgp-text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .gp .ci { font-size: 13px; color: var(--mgp-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .gp .dt { text-align: right; font-weight: 700; color: var(--mgp-text); white-space: nowrap; }
    .gp .dt small { display: block; font-weight: 500; color: var(--mgp-muted); }
    .gp.next { background: linear-gradient(90deg, color-mix(in srgb, var(--mgp-accent) 14%, transparent), transparent 70%); border-left: 4px solid var(--mgp-accent); padding-left: 12px; }
    .gp.next .rd { background: var(--mgp-accent); color: #fff; }
    .gp.past { opacity: .5; }
    .more { grid-column: 1 / -1; display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
    .more div { background: var(--mgp-surface); border-radius: 8px; padding: 6px 8px; }
    .more b { color: var(--mgp-text); }
    .more small { display: block; color: var(--mgp-muted); font-size: 11px; text-transform: uppercase; letter-spacing: .06em; }
    @container (max-width: 360px) { .gp { grid-template-columns: 28px 24px 1fr auto 16px; gap: 8px; padding: 10px 12px; } .gp .ci { display: none; } }
    @container (min-width: 560px) { .more { grid-template-columns: repeat(4, 1fr); } }
  `;

  _html() {
    const h = this._hass;
    const st = stateOf(h, `sensor.${this._cat}_manches_restantes`);
    const cal = (st && st.attributes.calendrier) || [];
    if (!cal.length) return `<ha-card><div class="empty">Calendrier indisponible.</div></ha-card>`;
    const now = new Date();
    const upcoming = cal.filter((g) => new Date(g.fin) > now);
    const past = this._config.afficher_passes ? cal.filter((g) => new Date(g.fin) <= now).slice(-2) : [];
    const n = this._expanded ? this._config.nombre || 5 : 3;
    const list = this._showAll ? [...past, ...upcoming] : [...past, ...upcoming.slice(0, n)];
    const nextGp = stateOf(h, `sensor.${this._cat}_prochain_gp`);
    const nextKey = upcoming[0] && String(upcoming[0].manche);

    const rows = list
      .map((g) => {
        const key = String(g.manche);
        const d1 = new Date(g.debut);
        const d2 = new Date(g.fin);
        const isNext = key === nextKey;
        const isPast = d2 <= now;
        const live = d1 <= now && now <= d2;
        const open = this._open.has(key);
        let sub = fmt(h, d2, { year: "numeric" });
        if (live) sub = `<span class="pill live">En cours</span>`;
        else if (isNext) sub = `J-${countdown(d1, now).d}`;
        let more = "";
        if (open) {
          const items = [];
          const sess = isNext && nextGp ? nextGp.attributes.sessions || [] : [];
          const rac = g.course ? new Date(g.course) : null;
          const spr = g.sprint ? new Date(g.sprint) : null;
          if (spr) items.push([`${dayShort(h, spr)} · ${time(h, spr)}`, "Sprint"]);
          if (rac) items.push([`${dayShort(h, rac)} · ${time(h, rac)}`, "Course"]);
          const q2 = sess.find((s) => s.code === "Q2");
          if (q2) items.unshift([`${dayShort(h, new Date(q2.debut))} · ${time(h, new Date(q2.debut))}`, "Qualifications"]);
          if (g.ville || g.pays) items.push([[g.ville, g.pays].filter(Boolean).join(", "), "Lieu"]);
          if (!rac && !spr) items.push(["Pas encore publiés", "Horaires"]);
          more = `<div class="more">${items.map(([v, l]) => `<div><small>${esc(l)}</small><b>${esc(v)}</b></div>`).join("")}</div>`;
        }
        const entity = `calendar.${this._cat}_grands_prix`;
        return `<div class="gp ${isNext ? "next" : ""} ${isPast ? "past" : ""} ${open ? "open" : ""} clickable" tabindex="0" role="button" data-action="row:${esc(key)}" data-entity="${esc(entity)}">
          <div class="rd tabular">${esc(g.manche)}</div>
          ${g.pays_iso ? `<img class="flag" src="${flagUrl(g.pays_iso)}" alt="${esc(g.pays_iso)}">` : "<span></span>"}
          <div style="min-width:0"><div class="nm">${esc(g.nom)}</div><div class="ci">${esc(g.circuit || "")}</div></div>
          <div class="dt tabular">${dateRange(h, d1, d2)}<small>${sub}</small></div>
          <ha-icon class="chev" icon="mdi:chevron-down"></ha-icon>
          ${more}
        </div>`;
      })
      .join("");

    const remaining = upcoming.length - list.filter((g) => new Date(g.fin) > now).length;
    return `<ha-card>
      <div class="head clickable" tabindex="0" role="button" data-action="card:${esc(st.entity_id)}">
        <h3>Calendrier ${esc(st.attributes.saison || "")}</h3>
        <span class="eyebrow">${esc(st.state)} manches restantes sur ${esc(st.attributes.total_manches || cal.length)}</span>
      </div>
      ${rows}
      ${remaining > 0 || this._showAll ? `<div class="footer"><button class="btn" data-action="all">${this._showAll ? "Réduire" : `Voir toute la saison (+${remaining})`}</button></div>` : ""}
    </ha-card>`;
  }
}

/* ================================================================== ÉDITEURS VISUELS */

const COMMON_SCHEMA = [
  {
    name: "categorie",
    selector: { select: { mode: "dropdown", options: [
      { value: "motogp", label: "MotoGP" }, { value: "moto2", label: "Moto2" }, { value: "moto3", label: "Moto3" },
    ] } },
  },
  {
    type: "grid",
    name: "",
    schema: [
      { name: "affichage", selector: { select: { mode: "dropdown", options: [
        { value: "complet", label: "Complet" }, { value: "compact", label: "Simple (compact)" },
      ] } } },
      { name: "on_click", selector: { select: { mode: "dropdown", options: [
        { value: "deplier", label: "Déplier / replier" }, { value: "plus_d_infos", label: "Ouvrir la fiche de l'entité" }, { value: "aucun", label: "Rien" },
      ] } } },
    ],
  },
];

const LABELS = {
  categorie: "Catégorie",
  affichage: "Affichage",
  on_click: "Action au clic",
  trace: "Couleur du tracé",
  image_fond: "Photo du circuit en fond",
  caracteristiques: "Caractéristiques de la piste",
  seances: "Horaires des séances",
  trace_compact: "Tracé en mode simple",
  nationalites: "Toujours afficher les pilotes de ces pays",
  pilotes: "Pilotes suivis",
  podium: "Podium avec photos",
  bouton_tout: "Bouton « classement complet »",
  nombre: "Nombre de manches affichées",
  afficher_passes: "Afficher les 2 dernières manches courues",
};

class MotoGPEditorBase extends HTMLElement {
  setConfig(config) {
    this._config = config;
    this._render();
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) this._render();
    else if (this._form) this._form.hass = hass;
  }

  _schema() {
    return COMMON_SCHEMA;
  }

  _defaults() {
    return { categorie: "motogp", affichage: "complet", on_click: "deplier" };
  }

  _render() {
    if (!this._hass || !this._config) return;
    if (!this._form) {
      this._form = document.createElement("ha-form");
      this._form.computeLabel = (s) => LABELS[s.name] || s.name;
      this._form.addEventListener("value-changed", (ev) => {
        const config = { ...ev.detail.value, type: this._config.type };
        this._config = config;
        this.dispatchEvent(new CustomEvent("config-changed", { detail: { config }, bubbles: true, composed: true }));
      });
      this.appendChild(this._form);
    }
    this._form.hass = this._hass;
    this._form.schema = this._schema();
    this._form.data = { ...this._defaults(), ...this._config };
  }
}

class MotoGPCircuitEditor extends MotoGPEditorBase {
  _defaults() {
    return { ...super._defaults(), trace: "blanc", image_fond: true, caracteristiques: true, seances: "replie", trace_compact: true };
  }

  _schema() {
    return [
      ...COMMON_SCHEMA,
      { name: "trace", selector: { select: { mode: "dropdown", options: [
        { value: "blanc", label: "Blanc (recommandé)" }, { value: "original", label: "Couleurs d'origine" }, { value: "detaille", label: "Tracé annoté" },
      ] } } },
      { name: "seances", selector: { select: { mode: "dropdown", options: [
        { value: "replie", label: "Repliés (clic pour déplier)" }, { value: "deplie", label: "Toujours affichés" }, { value: "masque", label: "Masqués" },
      ] } } },
      { type: "grid", name: "", schema: [
        { name: "image_fond", selector: { boolean: {} } },
        { name: "caracteristiques", selector: { boolean: {} } },
        { name: "trace_compact", selector: { boolean: {} } },
      ] },
    ];
  }
}

class MotoGPStandingsEditor extends MotoGPEditorBase {
  _defaults() {
    return { ...super._defaults(), nationalites: ["FR"], pilotes: [], podium: true, bouton_tout: true };
  }

  _schema() {
    const cat = (this._config && this._config.categorie) || "motogp";
    const st = this._hass.states[`sensor.${cat}_classement_pilotes`];
    const rows = (st && st.attributes.classement) || [];
    const riders = rows.map((r) => ({ value: r.pilote, label: `${r.position}. ${r.pilote} (#${r.numero})` }));
    const countries = [...new Set(rows.map((r) => r.pays).filter(Boolean))].sort().map((c) => ({ value: c, label: c }));
    return [
      ...COMMON_SCHEMA,
      { name: "pilotes", selector: { select: { multiple: true, mode: "dropdown", options: riders } } },
      { name: "nationalites", selector: { select: { multiple: true, mode: "dropdown", options: countries } } },
      { type: "grid", name: "", schema: [
        { name: "podium", selector: { boolean: {} } },
        { name: "bouton_tout", selector: { boolean: {} } },
      ] },
    ];
  }
}

class MotoGPCalendarEditor extends MotoGPEditorBase {
  _defaults() {
    return { ...super._defaults(), nombre: 5, afficher_passes: false };
  }

  _schema() {
    return [
      ...COMMON_SCHEMA,
      { name: "nombre", selector: { number: { min: 1, max: 22, mode: "slider" } } },
      { name: "afficher_passes", selector: { boolean: {} } },
    ];
  }
}

/* ================================================================== enregistrement */

const define = (name, cls) => {
  if (!customElements.get(name)) customElements.define(name, cls);
};

define("motogp-circuit-card", MotoGPCircuitCard);
define("motogp-standings-card", MotoGPStandingsCard);
define("motogp-calendar-card", MotoGPCalendarCard);
define("motogp-circuit-card-editor", MotoGPCircuitEditor);
define("motogp-standings-card-editor", MotoGPStandingsEditor);
define("motogp-calendar-card-editor", MotoGPCalendarEditor);

window.customCards = window.customCards || [];
[
  ["motogp-circuit-card", "MotoGP – Circuit", "Grand Prix à venir ou en cours : tracé, piste, compte à rebours et séances."],
  ["motogp-standings-card", "MotoGP – Classement", "Podium avec photos, pilotes suivis et classement complet."],
  ["motogp-calendar-card", "MotoGP – Calendrier", "Prochaines manches de la saison."],
].forEach(([type, name, description]) => {
  if (!window.customCards.some((c) => c.type === type)) {
    window.customCards.push({ type, name, description, preview: true, documentationURL: "https://github.com/Juju-848/ha-motogp-live" });
  }
});

console.info(`%c MOTOGP-LIVE-CARDS %c ${CARDS_VERSION} `, "background:#e10600;color:#fff;font-weight:700", "background:#15151e;color:#fff");
