"use strict";
/* Oberfläche von BobNet. Alle Texte kommen per textContent in die Seite, nie als HTML:
   Notizen können von KIs oder aus fremden Quellen stammen. */

const ARTEN = {
  vorliebe: "Vorlieben", geraet: "Geräte und Technik", loesung: "Gelöste Probleme", wissen: "Wissen", version: "Versionen und Preise",
  projekt: "Projekte", termin: "Termine", entscheidung: "Entscheidungen", haus: "Dein Haus",
};
const ART_EINZELN = {
  vorliebe: "Vorliebe", geraet: "Gerät oder Technik", loesung: "Gelöstes Problem", wissen: "Wissen", version: "Version oder Preis",
  projekt: "Projekt", termin: "Termin", entscheidung: "Entscheidung", haus: "Aus Home Assistant",
};
const RECHTE = { lesen: "darf nur lesen", eingang: "darf vorschlagen, du gibst frei", schreiben: "darf lesen und schreiben" };
const SVGNS = "http://www.w3.org/2000/svg";
const inhalt = document.getElementById("inhalt");
let stand = null;
let zeichnung = 0;

/* --- Bausteine --------------------------------------------------------------------------------- */

function fuellen(knoten, angaben, kinder) {
  for (const [k, v] of Object.entries(angaben || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith("on")) knoten.addEventListener(k.slice(2), v);
    else if (k === "class") knoten.setAttribute("class", v);
    else if (k === "wert") knoten.value = v;
    else knoten.setAttribute(k, v === true ? "" : v);
  }
  for (const kind of kinder.flat(3)) if (kind !== null && kind !== undefined && kind !== false) knoten.append(kind);
  return knoten;
}
const el = (name, angaben, ...kinder) => fuellen(document.createElement(name), angaben, kinder);
const sv = (name, angaben, ...kinder) => fuellen(document.createElementNS(SVGNS, name), angaben, kinder);
const bildchen = (d) => sv("svg", { viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", "stroke-width": "1.9", "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true" }, sv("path", { d }));
const knopf = (text, tun, art = "") => el("button", { type: "button", class: `knopf ${art}`, onclick: (e) => beschaeftigt(e.currentTarget, tun) }, text);
const textknopf = (text, tun) => el("button", { type: "button", class: "textknopf", onclick: (e) => beschaeftigt(e.currentTarget, tun) }, text);

async function beschaeftigt(k, tun) {
  k.disabled = true;
  try { await tun(); } catch (f) { melden(f.message, null, true); } finally { k.disabled = false; }
}

async function rufen(aktion, daten = {}) {
  if (window.bobnetBeispiel) return window.bobnetBeispiel(aktion, daten);
  let antwort;
  try {
    antwort = await fetch(`api/${aktion}`, { method: "POST", headers: { "content-type": "application/json", "x-bobnet": "1" }, body: JSON.stringify(daten) });
  } catch {
    throw new Error("BobNet antwortet nicht. Läuft die App in Home Assistant?");
  }
  const werte = await antwort.json().catch(() => ({ fehler: "BobNet hat unverständlich geantwortet. Lade die Seite neu." }));
  if (!antwort.ok) throw new Error(werte.fehler || "Das hat nicht geklappt.");
  return werte;
}

let meldungsuhr;
function melden(text, zurueck = null, fehler = false) {
  const ort = document.getElementById("melder");
  clearTimeout(meldungsuhr);
  ort.replaceChildren(el("div", { class: `meldung ${fehler ? "fehler" : ""}` }, text, zurueck && textknopf("Rückgängig", async () => {
    await rufen("rueckgaengig", { id: zurueck });
    melden("Zurückgenommen.");
    await zeigen();
  })));
  meldungsuhr = setTimeout(() => ort.replaceChildren(), fehler ? 9000 : 7000);
}

/** Führt eine Änderung aus und bietet danach an, sie zurückzunehmen. */
async function aendern(aktion, daten, text) {
  const ergebnis = await rufen(aktion, daten);
  const { ereignisse } = await rufen("verlauf", { anzahl: 1 });
  melden(text, ereignisse[0]?.id);
  return ergebnis;
}

function fragen(titel, text, ja, art = "du") {
  return new Promise((fertig) => {
    const d = el("dialog", { "aria-label": titel, onclose: () => { d.remove(); fertig(d.returnValue === "ja"); } },
      el("h2", {}, titel), el("p", {}, text),
      el("form", { method: "dialog", class: "knopfreihe" }, el("button", { class: `knopf ${art}`, value: "ja" }, ja), el("button", { class: "knopf", value: "" }, "Abbrechen")));
    document.body.append(d);
    d.showModal();
  });
}

const HEUTE = () => new Date();
function datum(text) {
  const m = /^(\d{4})-(\d\d)-(\d\d)/.exec(text || "");
  return m ? new Date(+m[1], +m[2] - 1, +m[3]) : null;
}
function schoen(text) {
  const d = datum(text);
  return d ? d.toLocaleDateString("de-DE", { day: "numeric", month: "long", year: d.getFullYear() === HEUTE().getFullYear() ? undefined : "numeric" }) : text || "";
}
function seitZeit(sekunden) {
  if (!sekunden) return "noch nie";
  const s = Date.now() / 1000 - sekunden;
  if (s < 90) return "gerade eben";
  if (s < 5400) return `vor ${Math.round(s / 60)} Minuten`;
  if (s < 129600) return `vor ${Math.round(s / 3600)} Stunden`;
  return `vor ${Math.round(s / 86400)} Tagen`;
}
const gross = (t) => t.slice(0, 1).toUpperCase() + t.slice(1);
const viele = (n, eins, mehr) => `${n.toLocaleString("de-DE")} ${n === 1 ? eins : mehr}`;
const wegZu = (pfad) => `#/notiz/${encodeURIComponent(pfad)}`;
const wegThema = (t) => `#/notizen/thema/${encodeURIComponent(t)}`;
const werklasse = (wer) => (["Du", "Besitzer", ""].includes(wer) ? "du" : wer === "Home Assistant" ? "haus" : wer === "Der Speicher" ? "pflege" : "ki");
const wername = (wer) => (["Besitzer", ""].includes(wer) ? "Du" : wer);
const wappen = (wer) => el("span", { class: `wappen ${werklasse(wer)}`, "aria-hidden": "true" }, { "Der Speicher": "B", "Home Assistant": "H", ChatGPT: "G" }[wer] || wername(wer).slice(0, 1).toUpperCase());

/* --- Text mit anklickbaren Links --------------------------------------------------------------- */

function mitLinks(text, links, benutzt) {
  const aus = [];
  const muster = /(\*\*[^*\n]+\*\*)|(`[^`\n]+`)|\[\[([^\]|]+)(?:\|([^\]]+))?\]\]|\[([^\]\n]+)\]\((https:\/\/[^\s)]+)\)|(https:\/\/[^\s<>")]+)|(?<![\w*])\*([^*\n]+)\*(?!\w)/g;
  let ab = 0;
  const roh = (t) => aus.push(...begriffe(t, links, benutzt));
  for (const m of text.matchAll(muster)) {
    roh(text.slice(ab, m.index));
    if (m[1]) aus.push(el("strong", {}, begriffe(m[1].slice(2, -2), links, benutzt)));
    else if (m[2]) {
      const wort = m[2].slice(1, -1), ziel = links.get(wort.toLowerCase());
      aus.push(ziel?.pfad ? el("a", { href: wegZu(ziel.pfad) }, el("code", {}, wort)) : el("code", {}, wort));
    } else if (m[3]) aus.push(el("a", { href: wegThema(m[3]) }, m[4] || m[3]));
    else if (m[5]) aus.push(el("a", { href: m[6], target: "_blank", rel: "noopener noreferrer" }, m[5]));
    else if (m[7]) aus.push(el("a", { href: m[7], target: "_blank", rel: "noopener noreferrer" }, m[7]));
    else aus.push(el("em", {}, m[8]));
    ab = m.index + m[0].length;
  }
  roh(text.slice(ab));
  return aus;
}

/** Wie im Lexikon: Beim ersten Vorkommen wird ein bekannter Begriff zum Link. */
function begriffe(text, links, benutzt) {
  if (!links.size || !text) return [text];
  const offen = [...links.keys()].filter((k) => !benutzt.has(k)).sort((a, b) => b.length - a.length);
  if (!offen.length) return [text];
  const muster = new RegExp(`(?<![\\p{L}\\d_.])(?:${offen.map((k) => k.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})(?![\\p{L}\\d_])`, "giu");
  const aus = [];
  let ab = 0;
  for (const m of text.matchAll(muster)) {
    const k = m[0].toLowerCase(), ziel = links.get(k);
    if (!ziel || benutzt.has(k)) continue;
    benutzt.add(k);
    aus.push(text.slice(ab, m.index), el("a", { href: ziel.pfad ? wegZu(ziel.pfad) : wegThema(ziel.thema) }, m[0]));
    ab = m.index + m[0].length;
  }
  aus.push(text.slice(ab));
  return aus;
}

function setzen(text, liste = []) {
  const links = new Map(liste.map((l) => [l.text.toLowerCase(), l])), benutzt = new Set();
  const aus = [];
  let absatz = [], listen = [];
  const m = (t) => mitLinks(t, links, benutzt);
  const absatzZu = () => { if (absatz.length) aus.push(el("p", {}, absatz.flatMap((z, i) => (i ? [el("br"), ...m(z)] : m(z))))); absatz = []; };
  const listenZu = () => { listen = []; };
  for (const zeile of text.split("\n")) {
    const punkt = /^(\s*)(?:[-*]|(\d+)[.)])\s+(.*)$/.exec(zeile), kopf = /^(#{1,4})\s+(.*)$/.exec(zeile);
    if (punkt) {
      absatzZu();
      const tiefe = Math.min(3, Math.floor(punkt[1].length / 2));
      while (listen.length > tiefe + 1) listen.pop();
      if (listen.length < tiefe + 1 || !listen.length) {
        const neu = el(punkt[2] ? "ol" : "ul");
        (listen.length ? listen.at(-1).lastElementChild || listen.at(-1) : { append: (k) => aus.push(k) }).append(neu);
        listen.push(neu);
      }
      listen.at(-1).append(el("li", {}, m(punkt[3])));
    } else if (kopf) {
      absatzZu(); listenZu();
      aus.push(el(`h${Math.min(4, kopf[1].length + 1)}`, {}, m(kopf[2])));
    } else if (!zeile.trim()) { absatzZu(); listenZu(); } else { listenZu(); absatz.push(zeile); }
  }
  absatzZu();
  return aus;
}

/* --- Rahmen ------------------------------------------------------------------------------------ */

const WEGE = [
  ["start", "Start", "M4 11.5 12 4l8 7.5M6.5 10v9.5h11V10"],
  ["blog", "Blog", "M5 5h14v10.5H11L7 19v-3.5H5z"],
  ["notizen", "Notizen", "M6 4h9.5a2.5 2.5 0 0 1 2.5 2.5V20H8.5A2.5 2.5 0 0 1 6 17.5zM6 17.5A2.5 2.5 0 0 1 8.5 15H18"],
  ["klaeren", "Zu klären", "M12 20a8 8 0 1 0 0-16 8 8 0 0 0 0 16M9.8 9.6a2.3 2.3 0 1 1 3.2 2.2c-.7.3-1 .8-1 1.6M12 16.4v.1"],
  ["kis", "KIs"], ["auswertung", "Auswertung"], ["mehr", "Mehr", "M5 7h14M5 12h14M5 17h14"],
];

function rahmen(bereich) {
  const offen = stand ? stand.eingang.length + stand.faellig.length + stand.nachfragen.length : 0;
  const zahl = (k) => (k === "klaeren" && offen ? el("span", { class: "zahl" }, offen) : null);
  const jetzt = (k, hier) => (k === hier ? "page" : null);
  document.getElementById("kopf").replaceChildren(
    el("a", { class: "marke", href: "#/start" }, sv("svg", { viewBox: "0 0 32 32", "aria-hidden": "true" },
      sv("path", { d: "M7 23 13 9l12 5-6 11z", fill: "none", stroke: "#8d97cf", "stroke-width": "1.6" }),
      sv("circle", { cx: 7, cy: 23, r: 3.4, fill: "#6a9cf0" }), sv("circle", { cx: 13, cy: 9, r: 3.4, fill: "#e8615a" }),
      sv("circle", { cx: 25, cy: 14, r: 4.6, fill: "#f2c230" }), sv("circle", { cx: 19, cy: 25, r: 2.6, fill: "#e8615a" })), "BobNet"),
    el("nav", { class: "wege", "aria-label": "Hauptbereiche" }, WEGE.map(([k, name]) => el("a", { href: `#/${k}`, "aria-current": jetzt(k, bereich) }, name, zahl(k)))),
    el("form", { class: "kopfsuche", role: "search", onsubmit: (e) => { e.preventDefault(); const q = e.target.q.value.trim(); if (q) gehe(`#/notizen/suche/${encodeURIComponent(q)}`); } },
      el("input", { name: "q", type: "search", placeholder: "Notizen durchsuchen", "aria-label": "Notizen durchsuchen" })));
  const unten = ["kis", "auswertung"].includes(bereich) ? "mehr" : bereich;
  document.getElementById("leiste").replaceChildren(...WEGE.filter((w) => w[2]).map(([k, name, d]) => el("a", { href: `#/${k}`, "aria-current": jetzt(k, unten) }, bildchen(d), name, zahl(k))));
}

const titelzeile = (titel, text, ...rest) => el("div", { class: "titelzeile" }, el("div", {}, el("h1", {}, titel), text && el("p", {}, text)), rest);

/* --- Start ------------------------------------------------------------------------------------- */

function merkfeld(nachher, gehoertZu = null) {
  const text = el("textarea", { name: "text", placeholder: gehoertZu ? "Was gehört noch dazu?" : "Merk dir …", "aria-label": "Neuer Eintrag", rows: 1, required: true,
    onkeydown: (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) e.target.form.requestSubmit(); } });
  const tag = el("input", { type: "date", name: "ablauf", "aria-label": "Gilt bis", hidden: true });
  const art = el("select", { name: "art", "aria-label": "Art des Eintrags", onchange: () => { tag.hidden = art.value !== "termin"; tag.required = !tag.hidden; } },
    Object.entries(ART_EINZELN).filter(([k]) => k !== "haus").map(([k, v]) => el("option", { value: k, selected: k === "wissen" }, v)));
  return el("form", { class: "merken", onsubmit: (e) => {
    e.preventDefault();
    beschaeftigt(e.submitter || e.target.querySelector("button"), async () => {
      const n = await aendern("merken", { text: text.value, art: art.value, ablauf: tag.value || null, gehoert_zu: gehoertZu }, "Gemerkt. Alle KIs können es ab jetzt nachlesen.");
      await nachher(n);
    });
  } }, text, el("div", { class: "wahl" }, art, tag), el("button", { class: "knopf du" }, "Merken"));
}

function sternkarte(karte, neuer = null) {
  const breite = Math.max(300, Math.min(inhalt.clientWidth - 40, 1100)), schmal = breite < 620;
  const gruppen = Object.keys(ARTEN).map((art) => ({ art, notizen: [] })), je = Object.fromEntries(gruppen.map((g) => [g.art, g]));
  karte.notizen.forEach((n, i) => (je[n[2]] || je.wissen).notizen.push(i));
  const spalten = schmal ? 2 : 5, reihen = Math.ceil(gruppen.length / spalten), zelle = breite / spalten;
  const groesste = Math.max(1, ...gruppen.map((g) => g.notizen.length));
  const abstand = Math.min(schmal ? 15 : 23, (zelle * 0.42) / Math.sqrt(groesste)), r = Math.max(2.2, Math.min(7.5, abstand * 0.36));
  const radius = (n) => abstand * Math.sqrt(n) + r;
  const hoehen = Array.from({ length: reihen }, (_, z) => Math.max(52, ...gruppen.slice(z * spalten, (z + 1) * spalten).map((g) => 2 * radius(g.notizen.length))) + 52);
  const orte = [], blase = el("div", { class: "hinweisblase", hidden: true });
  let oben = 0;
  const bilder = gruppen.map((g, i) => {
    const z = Math.floor(i / spalten), s = i % spalten;
    if (s === 0 && i) oben += hoehen[z - 1];
    const inReihe = Math.min(spalten, gruppen.length - z * spalten), x = (s + 0.5) * (breite / inReihe), y = oben + 34 + (hoehen[z] - 52) / 2;
    g.notizen.forEach((nr, k) => { const w = k * 2.39996 + i, a = abstand * Math.sqrt(k); orte[nr] = [x + Math.cos(w) * a, y + Math.sin(w) * a]; });
    return { ...g, x, y, i, fuss: oben + 18 };
  });
  const hoehe = oben + hoehen.at(-1);
  const zeigen_ = (nr) => { const n = karte.notizen[nr], [x, y] = orte[nr];
    blase.replaceChildren(el("b", {}, n[1]), `${ART_EINZELN[n[2]] || "Notiz"} von ${n[2] === "haus" ? "Home Assistant" : wername(n[3]) === "Du" ? "dir" : n[3]}${n[2] === "haus" ? "" : n[4] === "lang" ? ", Langzeit" : ", Kurzzeit"}`);
    blase.hidden = false; const f = svg.clientWidth / breite;
    blase.style.left = `${Math.max(0, Math.min(x * f - 60, svg.clientWidth - 220))}px`; blase.style.top = `${y * f + 14}px`; };
  const farbe = (n) => (n[2] === "haus" ? "#6a9cf0" : werklasse(n[3]) === "du" ? "#f2c230" : "#e8615a");
  const svg = sv("svg", { viewBox: `0 0 ${breite} ${hoehe}`, role: "group", "aria-label": `Sternkarte mit ${karte.notizen.length} Notizen` },
    karte.linien.filter(([a, b]) => orte[a] && orte[b]).map(([a, b]) => sv("line", { class: "linie", x1: orte[a][0], y1: orte[a][1], x2: orte[b][0], y2: orte[b][1] })),
    bilder.map((g) => sv("g", { class: "gruppe", style: `animation-delay:${g.i * 60}ms` },
      sv("a", { href: `#/notizen/art/${g.art}` }, sv("text", { class: "bild", x: g.x, y: g.fuss, "text-anchor": "middle" }, ARTEN[g.art], sv("tspan", { class: "n", dx: 6 }, g.notizen.length))),
      g.notizen.map((nr) => { const n = karte.notizen[nr], [x, y] = orte[nr], voll = n[2] === "haus" || n[4] === "lang";
        return sv("g", { class: "stern", tabindex: g.notizen.length > 40 ? null : 0, role: "link", "aria-label": n[1], onpointerenter: () => zeigen_(nr), onfocus: () => zeigen_(nr), onpointerleave: () => { blase.hidden = true; }, onblur: () => { blase.hidden = true; },
          onclick: () => { gehe(wegZu(n[0])); }, onkeydown: (e) => { if (e.key === "Enter") gehe(wegZu(n[0])); } },
          n[0] === neuer && sv("circle", { class: "ring", cx: x, cy: y, r: 4 }),
          sv("circle", { class: "punkt", cx: x, cy: y, r: voll ? r : r - 0.8, fill: voll ? farbe(n) : "#1c2145", stroke: voll ? "#1c2145" : farbe(n), "stroke-width": voll ? 1 : 2.2 }),
          sv("circle", { class: "treffer", cx: x, cy: y, r: Math.max(r + 2, abstand * 0.62) })); }))));
  const punkt = (f, hohl) => sv("svg", { viewBox: "0 0 12 12", "aria-hidden": "true" }, sv("circle", { cx: 6, cy: 6, r: hohl ? 4 : 5, fill: hohl ? "none" : f, stroke: f, "stroke-width": hohl ? 2 : 0 }));
  return el("div", { class: "karte" }, svg, blase, el("div", { class: "legende" },
    el("span", {}, punkt("#f2c230"), "von dir"), el("span", {}, punkt("#e8615a"), "von einer KI"), el("span", {}, punkt("#6a9cf0"), "aus Home Assistant"),
    el("span", {}, punkt("#c5cbed"), "Langzeit"), el("span", {}, punkt("#c5cbed", true), "Kurzzeit, verfällt ungenutzt")));
}

async function start(neuer = null) {
  const [, karte] = await Promise.all([ueberblick(), rufen("karte")]);
  const offen = [[stand.eingang.length, "Eintrag wartet auf deine Freigabe.", "Einträge warten auf deine Freigabe."], [stand.faellig.length, "Notiz könnte veraltet sein.", "Notizen könnten veraltet sein."],
    [stand.nachfragen.length, "alte Notiz hat lange niemand gebraucht.", "alte Notizen hat lange niemand gebraucht."]].filter((o) => o[0]);
  return [
    el("section", { class: "himmel" }, el("h1", { hidden: true }, "BobNet"), merkfeld(async (n) => { await zeichnen(() => start(n.pfad)); inhalt.querySelector("textarea")?.focus(); }), sternkarte(karte, neuer)),
    el("div", { class: "zweispaltig" },
      el("section", { class: "abschnitt" }, el("h2", {}, "Neu im Blog"), blogliste(stand.ereignisse.slice(0, 6), false),
        el("p", { style: "margin-top:1rem" }, el("a", { href: "#/blog" }, "Den ganzen Blog lesen"))),
      el("div", { class: "startrechts" },
        offen.length ? el("section", { class: "abschnitt wartet" }, offen.map(([n, eins, mehr]) => el("p", {}, viele(n, eins, mehr))), el("a", { class: "knopf", href: "#/klaeren" }, "Jetzt klären")) : null,
        !stand.kis.length ? el("section", { class: "abschnitt wartet" }, el("p", {}, "Noch ist keine KI verbunden."), el("a", { class: "knopf du", href: "#/kis" }, "KI verbinden")) : null,
        el("section", { class: "abschnitt" }, el("h2", {}, "Wer kümmert sich worum?"),
          stand.projekte.length ? el("ul", { class: "projekte" }, stand.projekte.map((p) => el("li", {}, el("a", { href: wegZu(p.pfad) }, el("strong", {}, p.projekt)), el("p", {}, (p.themen || []).slice(0, 5).join(", ")),
            p.gerade && el("p", { class: "klein" }, `Gerade: ${p.gerade}`)))) : el("p", { class: "leer" }, "Hier stehen deine Projekte, sobald sie sich gemeldet haben.")))),
  ];
}

/* --- Blog -------------------------------------------------------------------------------------- */

function blogliste(ereignisse, mitTagen = true) {
  if (!ereignisse.length) return el("p", { class: "leer" }, "Noch nichts passiert. Sobald du oder eine KI etwas einträgt, steht es hier.");
  let letzter = "";
  const heute = HEUTE().toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit", year: "numeric" });
  return el("div", {}, ereignisse.flatMap((e) => {
    const [tag, uhr] = e.zeit.split(" "), aus = [];
    if (mitTagen && tag !== letzter) { letzter = tag; const [t, m, j] = tag.split(".");
      aus.push(el("h2", { class: "tag" }, tag === heute ? "Heute" : new Date(+j, +m - 1, +t).toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long" }))); }
    const stelle = el("div");
    const titel = /„(.*)“/.exec(e.satz), davor = titel ? e.satz.slice(0, titel.index + 1) : e.satz, danach = titel ? e.satz.slice(titel.index + 1 + titel[1].length) : "";
    aus.push(el("article", { class: "eintrag" }, wappen(e.wer), el("div", {},
      el("p", {}, davor, titel && (e.pfad ? el("a", { href: wegZu(e.pfad) }, titel[1]) : titel[1]), danach),
      el("div", { class: "fuss" }, el("span", {}, tag === heute ? `${uhr} Uhr` : mitTagen ? `${uhr} Uhr` : `${tag.slice(0, 6)} ${uhr}`),
        textknopf("Was genau?", async () => { if (stelle.childElementCount) stelle.replaceChildren(); else stelle.append(await unterschied(e.id)); }),
        textknopf("Rückgängig", async () => { await aendern("rueckgaengig", { id: e.id }, "Zurückgenommen."); await zeigen(); })), stelle)));
    return aus;
  }));
}

async function unterschied(id) {
  const { zeilen } = await rufen("unterschied", { id });
  return el("div", { class: "aenderung" }, zeilen.length ? zeilen.map((z) => el(z.neu ? "ins" : "del", {}, z.text)) : "Am Text selbst hat sich nichts geändert, nur an Einordnung, Datum oder Verweisen.");
}

async function blog() {
  await ueberblick();
  let anzahl = 40;
  const ort = el("div");
  const laden = async () => { const { ereignisse } = await rufen("verlauf", { anzahl });
    ort.replaceChildren(blogliste(ereignisse), ereignisse.length >= anzahl ? knopf("Ältere Einträge zeigen", async () => { anzahl += 80; await laden(); }) : ""); };
  await laden();
  return [titelzeile("Blog", "Alles, was du und deine KIs hier eintragen, der Reihe nach. Jeden Schritt kannst du zurücknehmen."), ort];
}

/* --- Notizen wie ein Lexikon --------------------------------------------------------------------- */

function register(karte, art, wert) {
  const zahl = {};
  for (const n of karte.notizen) zahl[n[2]] = (zahl[n[2]] || 0) + 1;
  const hier = (a, w) => (a === art && w === wert ? "page" : null);
  return el("nav", { class: "register", "aria-label": "Register" },
    el("h3", {}, "Bereiche"), el("ul", {}, el("li", {}, el("a", { href: "#/notizen", "aria-current": art ? null : "page" }, "Alles von A bis Z", el("span", {}, karte.notizen.length - (zahl.haus || 0)))),
      Object.entries(ARTEN).filter(([k]) => zahl[k]).map(([k, v]) => el("li", {}, el("a", { href: `#/notizen/art/${k}`, "aria-current": hier("art", k) }, el("span", {}, v), el("span", {}, zahl[k]))))),
    karte.themen.length ? [el("h3", {}, "Themen"), el("ul", {}, karte.themen.slice(0, 18).map((t) => el("li", {}, el("a", { href: wegThema(t.name), "aria-current": hier("thema", t.name) }, el("span", {}, gross(t.name)), el("span", {}, t.anzahl)))))] : null,
    el("h3", {}, "Abgelegt"), el("ul", {}, el("li", {}, el("a", { href: "#/notizen/archiv", "aria-current": art === "archiv" ? "page" : null }, el("span", {}, "Archiv"), el("span", {}, stand.archiv)))));
}

const zeile = (n) => el("li", {}, el("a", { href: wegZu(n.pfad) }, n.titel), el("p", {}, n.kurz),
  el("p", { class: "klein" }, [n.wer === "Home Assistant" ? "aus Home Assistant" : `von ${wername(n.wer) === "Du" ? "dir" : n.wer}`, n.projekt && `Projekt ${n.projekt}`, schoen(n.stand), n.zustand.startsWith("veraltet") && "vielleicht veraltet",
    n.sicherheit === "vermutung" && "nur eine Vermutung", n.archiv_grund, n.zustand === "archiviert" && n.verfaellt && `wird am ${schoen(n.verfaellt)} gelöscht`].filter(Boolean).join(", ")));

async function notizen(art, wert) {
  const [, karte] = await Promise.all([ueberblick(), rufen("karte")]);
  const daten = art === "suche" ? rufen("suchen", { frage: wert }) : rufen("liste", art === "archiv" ? { wahl: "archiv" } : art === "thema" ? { thema: wert } : art === "art" ? (wert === "haus" ? { wahl: "haus" } : { art: wert }) : {});
  const { notizen: gefunden } = await daten;
  const titel = { suche: `Suche nach „${wert}“`, art: ARTEN[wert], thema: `Thema: ${gross(wert || "")}`, archiv: "Archiv" }[art] || "Alle Notizen";
  const text = { archiv: "Abgelaufen, ersetzt oder lange nicht gebraucht. Kurzzeitnotizen werden hier nach einiger Zeit gelöscht, Langzeit nie von allein.",
    suche: gefunden.length ? viele(gefunden.length, "Treffer", "Treffer") : "", art: wert === "haus" ? "Kommt automatisch aus Home Assistant und wird stündlich abgeglichen." : "" }[art];
  let liste;
  if (!gefunden.length) liste = el("p", { class: "leer" }, art === "suche" ? "Dazu steht hier nichts. Versuch ein anderes Wort, oder trag es selbst ein." : "Hier ist noch nichts.");
  else if (art === "suche" || art === "archiv") liste = el("ul", { class: "treffer" }, gefunden.map(zeile));
  else {
    const je = new Map(), vergleich = new Intl.Collator("de");
    for (const n of gefunden.sort((a, b) => vergleich.compare(a.titel, b.titel))) { const b = n.titel.normalize("NFD")[0].toUpperCase(), k = /[A-Z]/.test(b) ? b : "0–9"; je.set(k, [...(je.get(k) || []), n]); }
    liste = [...je].map(([b, ns]) => (je.size > 3 && gefunden.length > 12 ? el("section", { class: "fach" }, el("h2", { class: "buchstabe" }, b), el("ul", { class: "treffer" }, ns.map(zeile))) : el("ul", { class: "treffer" }, ns.map(zeile))));
  }
  const eigene = karte.notizen.filter((n) => n[2] !== "haus");
  return [titelzeile(titel, text, eigene.length > 3 && !art ? knopf("Zufällige Notiz", () => { gehe(wegZu(eigene[Math.floor(Math.random() * eigene.length)][0])); }) : null),
    el("div", { class: "lexikon" }, register(karte, art, wert), el("div", {}, el("form", { class: "suchfeld", role: "search", onsubmit: (e) => { e.preventDefault(); if (e.target.q.value.trim()) gehe(`#/notizen/suche/${encodeURIComponent(e.target.q.value.trim())}`); } },
      el("input", { class: "feld", name: "q", type: "search", "aria-label": "Notizen durchsuchen", placeholder: "Wonach suchst du?", wert: art === "suche" ? wert : "" }), el("button", { class: "knopf du" }, "Suchen")), liste))];
}

async function notiz(pfad, ansicht = "lesen") {
  const [n] = await Promise.all([rufen("notiz", { pfad }), stand ? null : ueberblick()]);
  const archiviert = n.zustand === "archiviert", haus = n.art === "haus", eingang = pfad.startsWith("01-Eingang/");
  const neu = (v) => zeichnen(() => notiz(n.pfad, v));
  const reiter = el("div", { class: "reiter", role: "tablist" }, [["lesen", "Lesen"], !haus && !archiviert && !eingang && ["bearbeiten", "Bearbeiten"], ["verlauf", "Verlauf"]].filter(Boolean)
    .map(([k, t]) => el("button", { type: "button", role: "tab", "aria-selected": String(k === ansicht), onclick: () => neu(k) }, t)));
  const kopf = el("header", {}, el("h1", {}, n.titel), reiter);
  if (ansicht === "bearbeiten") return [el("article", { class: "artikel" }, kopf, bearbeiten(n, () => neu("lesen")))];
  if (ansicht === "verlauf") { const { ereignisse } = await rufen("verlauf", { pfad: n.pfad });
    return [el("article", { class: "artikel" }, kopf, el("div", {}, el("p", { class: "klein" }, "Jede Fassung dieser Notiz, die neueste zuerst."), blogliste(ereignisse)))]; }

  const tat = (text, aktion, daten, meldung, art, wohin) => knopf(text, async () => { const e = await aendern(aktion, { pfad: n.pfad, version: n.version, ...daten }, meldung);
    if (wohin) gehe(wohin); else if (e.pfad && e.pfad !== n.pfad) gehe(wegZu(e.pfad)); else await neu("lesen"); }, art);
  const knoepfe = haus ? [] : eingang ? [tat("Freigeben", "uebernehmen", {}, "Freigegeben.", "du"), tat("Ablehnen", "ablehnen", {}, "Abgelehnt.", "", "#/klaeren")] : archiviert ? [tat("Zurückholen", "zurueckholen", {}, "Wieder da.", "du"),
    knopf("Löschen", async () => { if (await fragen("Notiz löschen?", `„${n.titel}“ verschwindet aus dem Archiv. Über den Blog kannst du das noch zurücknehmen.`, "Löschen", "weg")) { await aendern("loeschen", { pfad: n.pfad }, "Gelöscht."); gehe("#/notizen/archiv"); } }, "weg")]
    : [n.zustand.startsWith("veraltet") && tat("Stimmt noch", "bestaetigen", {}, "Als aktuell bestätigt.", "du"),
      !n.eigenes && (n.dauer === "kurz" ? tat("Für immer behalten", "behalten", { dauerhaft: true }, "Bleibt jetzt in der Langzeit.") : tat("Darf verfallen", "behalten", { dauerhaft: false }, "Verfällt, wenn es niemand mehr braucht.")),
      tat("Ins Archiv", "archivieren", {}, "Ins Archiv gelegt.", "", "#/notizen")];
  const zeilen = [["Art", ART_EINZELN[n.art] || n.art],
    ["Eingetragen von", haus ? "Home Assistant, automatisch" : `${wername(n.wer) === "Du" ? "dir" : n.wer}${n.projekt ? `, Projekt ${n.projekt}` : ""}`],
    !haus && ["Quelle", mitLinks(n.quelle || "nicht angegeben", new Map(), new Set())], ["Stand", schoen(n.stand)],
    n.sicherheit === "vermutung" && ["Wie sicher?", "Nur eine Vermutung"], n.zustand.startsWith("veraltet") && ["Achtung", "Könnte veraltet sein. Bitte kurz prüfen."], archiviert && ["Im Archiv, weil", n.archiv_grund],
    n.ablauf && ["Gilt bis", schoen(n.ablauf)],
    !haus && !eingang && ["Bleibt", n.verfaellt ? `${archiviert ? "im Archiv bis" : n.art === "termin" ? "bis" : "bis"} ${schoen(n.verfaellt)}${n.art === "termin" ? "" : ", länger, wenn es jemand öffnet"}` : `für immer${n.langzeit_grund ? `. ${gross(n.langzeit_grund)}` : ""}`],
    n.nutzung.anzahl > 0 && ["Geöffnet", n.nutzung.anzahl === 1 ? "einmal" : `${n.nutzung.anzahl} Mal`]].filter(Boolean);
  const verweis = (titel, liste) => (liste.length ? el("section", {}, el("h3", {}, titel), el("ul", {}, liste.map((v) => el("li", {}, el("a", { href: wegZu(v.pfad) }, v.titel))))) : null);
  const zusatz = el("div");
  return [el("article", { class: "artikel" }, kopf,
    el("div", { class: "text" }, n.warnung && el("p", { class: "fall warnung" }, n.warnung), n.kurz && !n.inhalt.replace(/\s+/g, " ").startsWith(n.kurz.slice(0, 60)) ? el("p", { class: "auftakt" }, n.kurz) : null, setzen(n.inhalt, n.links),
      haus && el("p", {}, knopf("Eigene Notiz dazu schreiben", () => zusatz.replaceChildren(el("div", { class: "himmel", style: "margin:1rem 0 0" }, merkfeld((neue) => { gehe(wegZu(neue.pfad)); }, [n.pfad]))))), zusatz,
      el("div", { class: "verweise" }, verweis("Gehört zusammen", n.verwandt), verweis("Wird erwähnt in", n.erwaehnt),
        n.schlagworte.length ? el("section", {}, el("h3", {}, "Themen"), el("div", { class: "marken" }, n.schlagworte.map((s) => el("a", { href: wegThema(s) }, gross(s))))) : null)),
    el("aside", { class: "steckbrief", "aria-label": "Angaben zur Notiz" }, el("dl", {}, zeilen.map(([a, b]) => el("div", {}, el("dt", {}, a), el("dd", {}, b)))), knoepfe.filter(Boolean).length ? el("div", { class: "knopfreihe" }, knoepfe) : null))];
}

function bearbeiten(n, zurueck) {
  const tag = el("input", { class: "feld", type: "date", name: "ablauf", wert: n.ablauf }), tagfeld = el("div", { hidden: n.art !== "termin" }, el("label", { class: "zeile" }, "Gilt bis", tag));
  const art = el("select", { class: "feld", name: "art", id: "b-art", onchange: () => { tagfeld.hidden = art.value !== "termin"; } }, Object.entries(ART_EINZELN).filter(([k]) => k !== "haus").map(([k, v]) => el("option", { value: k, selected: k === n.art }, v)));
  const titel = el("input", { class: "feld", id: "b-titel", wert: n.titel, maxlength: 120, required: true }), text = el("textarea", { class: "feld", id: "b-text", rows: Math.min(24, 6 + n.inhalt.split("\n").length), wert: n.inhalt.trim(), required: true });
  return el("form", { class: "formular", onsubmit: (e) => { e.preventDefault(); beschaeftigt(e.submitter, async () => {
    const neu = await aendern("aendern", { pfad: n.pfad, version: n.version, inhalt: text.value, titel: titel.value, art: art.value, ablauf: art.value === "termin" ? tag.value : null }, "Gespeichert.");
    if (neu.pfad !== n.pfad) gehe(wegZu(neu.pfad)); else await zurueck(); }); } },
    el("div", { class: "nebeneinander" }, el("div", {}, el("label", { class: "zeile", for: "b-titel" }, "Titel"), titel), el("div", {}, el("label", { class: "zeile", for: "b-art" }, "Art"), art)), tagfeld,
    el("div", {}, el("label", { class: "zeile", for: "b-text" }, "Text"), text), el("p", { class: "klein" }, "Die alte Fassung bleibt im Verlauf. Namen anderer Notizen werden beim Lesen von selbst zu Links."),
    el("div", { class: "knopfreihe" }, el("button", { class: "knopf du" }, "Speichern"), knopf("Abbrechen", zurueck)));
}

/* --- Zu klären ----------------------------------------------------------------------------------- */

async function klaeren() {
  await ueberblick();
  const erledigen = (aktion, n, daten, meldung) => async () => { await aendern(aktion, { pfad: n.pfad, ...daten }, meldung); await zeigen(); };
  const fall = (n, ...knoepfe) => el("article", { class: "fall" }, el("h3", {}, el("a", { href: wegZu(n.pfad) }, n.titel)), el("p", {}, n.kurz), n.warnung && el("p", { class: "warnung" }, n.warnung),
    el("p", { class: "klein" }, `Von ${wername(n.wer) === "Du" ? "dir" : n.wer}${n.projekt ? `, Projekt ${n.projekt}` : ""}, Stand ${schoen(n.stand)}`), el("div", { class: "knopfreihe" }, knoepfe));
  const archivieren = (n) => async () => { const ganz = await rufen("notiz", { pfad: n.pfad }); await erledigen("archivieren", n, { version: ganz.version }, "Ins Archiv gelegt.")(); };
  const teile = [
    ["Wartet auf deine Freigabe", "Diese Einträge sieht noch keine KI.", stand.eingang.map((n) => fall(n, knopf("Freigeben", erledigen("uebernehmen", n, {}, "Freigegeben."), "du"), knopf("Ablehnen", erledigen("ablehnen", n, {}, "Abgelehnt."))))],
    ["Stimmt das noch?", "Länger nicht aktualisiert, könnte veraltet sein.", stand.faellig.map((n) => fall(n, knopf("Stimmt noch", erledigen("bestaetigen", n, {}, "Als aktuell bestätigt."), "du"), el("a", { class: "knopf", href: wegZu(n.pfad) }, "Ansehen"), knopf("Ins Archiv", archivieren(n))))],
    ["Kann das weg?", "Langzeitnotizen, die seit Jahren niemand geöffnet hat. Von allein wird hier nichts gelöscht.", stand.nachfragen.map((n) => fall(n, knopf("Behalten", erledigen("behalten", n, { dauerhaft: true }, "Bleibt."), "du"),
      n.zustand === "archiviert" ? knopf("Löschen", erledigen("loeschen", n, {}, "Gelöscht."), "weg") : knopf("Ins Archiv", archivieren(n))))],
  ].filter((t) => t[2].length);
  return [titelzeile("Zu klären", teile.length ? "Hier brauchen deine KIs ein Wort von dir." : ""), teile.length ? teile.map(([t, x, f]) => el("section", { class: "abschnitt" }, el("h2", {}, t), el("p", { class: "klein", style: "margin:-.5rem 0 .9rem" }, x), f)) : el("p", { class: "leer" }, "Alles geklärt. Wenn eine KI unsicher ist oder etwas verdächtig klingt, landet es hier.")];
}

/* --- KIs ----------------------------------------------------------------------------------------- */

async function kis() {
  const [d] = await Promise.all([rufen("kis"), ueberblick()]);
  const fremde = d.protokoll.filter((p) => p.ergebnis !== "ok"), nebenbei = d.protokoll.find((p) => p.aktion === "Nachgesehen");
  const nochmal = (aktion, daten, text) => async () => { await rufen(aktion, daten); melden(text); await zeigen(); };
  return [titelzeile("KIs", "Nur wer hier steht, kommt an deine Notizen. Alle anderen werden abgewiesen."),
    el("section", { class: "abschnitt" }, d.kis.length ? d.kis.map((k) => el("div", { class: `zugang ${k.gesperrt ? "gesperrt" : ""}` }, wappen(k.name),
      el("div", {}, el("strong", {}, k.name), el("p", { class: "klein" }, k.gesperrt ? "gesperrt, kommt nicht hinein" : `zuletzt hier: ${seitZeit(k.zuletzt)}`)),
      el("div", { class: "knopfreihe" }, el("select", { class: "feld", style: "width:auto", "aria-label": `Was darf ${k.name}?`, onchange: (e) => nochmal("ki_recht", { id: k.id, rolle: e.target.value }, "Geändert.")().catch((f) => melden(f.message, null, true)) }, Object.entries(RECHTE).map(([r, t]) => el("option", { value: r, selected: r === k.rolle }, t))),
        knopf(k.gesperrt ? "Entsperren" : "Sperren", nochmal("ki_sperren", { id: k.id, gesperrt: !k.gesperrt }, k.gesperrt ? `${k.name} darf wieder hinein.` : `${k.name} ist ausgesperrt.`)),
        knopf("Entfernen", async () => { if (await fragen(`${k.name} entfernen?`, "Die KI muss sich danach neu verbinden. Ihre Notizen bleiben erhalten.", "Entfernen", "weg")) await nochmal("ki_entfernen", { id: k.id }, "Entfernt.")(); }, "weg")))) : el("p", { class: "leer" }, "Noch ist keine KI verbunden.")),
    el("div", { class: "zweispaltig" }, el("section", { class: "abschnitt" }, el("h2", {}, "KI verbinden"), kopplung(d)),
      el("section", { class: "abschnitt" }, el("h2", {}, "Wurde jemand abgewiesen?"), fremde.length ? el("ul", { class: "projekte" }, fremde.slice(0, 12).map((p) => el("li", {}, el("p", {}, p.wer), el("p", { class: "klein" }, `${p.ergebnis.replace("abgewiesen: ", "")}, ${p.anzahl > 1 ? `${p.anzahl} Mal, ` : ""}${seitZeit(p.zeit)}`)))) : el("p", { class: "leer" }, "Bisher hat niemand Fremdes angeklopft."),
        nebenbei && el("p", { class: "klein" }, `Über Home Assistant hat ${seitZeit(nebenbei.zeit)} ein Programm hier nachgesehen, zum Beispiel eine KI mit Zugriff auf deinen Server.`)))];
}

function kopplung(d) {
  const ausgabe = el("div"), rolle = (id) => el("select", { class: "feld", id, style: "width:auto;margin:.4rem .6rem .4rem 0" }, Object.entries(RECHTE).map(([r, t]) => el("option", { value: r, selected: r === "schreiben" }, t)));
  const kopieren = (text) => textknopf("Kopieren", async () => { try { await navigator.clipboard.writeText(text); melden("Kopiert."); } catch { melden("Kopieren ging nicht. Markiere den Text und kopiere ihn von Hand.", null, true); } });
  const netz = { aus: ["Damit Claude und ChatGPT dich von außen erreichen, schalte in den Einstellungen dieser App „Fernzugriff“ ein und starte sie neu."], startet: ["Der Fernzugriff startet gerade. Lade die Seite in einer Minute neu."],
    anmelden: ["Der Fernzugriff braucht einmal deine Zustimmung bei Tailscale.", "Bei Tailscale zustimmen"], freigabe: ["Tailscale möchte die Freigabe nach außen (Funnel) einmal bestätigt haben.", "Freigabe bestätigen"] }[d.netz.zustand];
  const wahl = rolle("r-code"), wahl2 = rolle("r-schluessel"), name = el("input", { class: "feld", placeholder: "Name, zum Beispiel Claude am PC", "aria-label": "Name des Programms", style: "max-width:20rem" });
  return el("div", { class: "kopplung" },
    d.adresse ? el("ol", {}, el("li", {}, el("p", {}, "Trag diese Adresse in Claude oder ChatGPT als eigenen Connector ein:"), el("span", { class: "adresse" }, `${d.adresse}/mcp`), kopieren(`${d.adresse}/mcp`)),
      el("li", {}, el("p", {}, "Hol dir hier einen Code. Er gilt zehn Minuten und genau einmal."), wahl, knopf("Code erzeugen", async () => { const c = await rufen("code", { rolle: wahl.value }); ausgabe.replaceChildren(el("p", { class: "code" }, c.code)); }, "du"), ausgabe),
      el("li", {}, "Tipp den Code auf der Seite ein, die sich beim Verbinden öffnet.")) : [el("p", {}, netz?.[0]), d.netz.link && /^https:\/\/([\w-]+\.)*tailscale\.com\//.test(d.netz.link) && el("a", { class: "knopf du", href: d.netz.link, target: "_blank", rel: "noopener noreferrer", style: "margin-top:.8rem" }, netz?.[1] || "Öffnen")],
    el("details", { style: "margin-top:1.25rem" }, el("summary", {}, "Programm im Heimnetz verbinden"), el("p", { class: "klein" }, `Zum Beispiel Claude Code. Adresse: http://DEIN-HOME-ASSISTANT:${d.port}/mcp`),
      el("div", { class: "knopfreihe", style: "margin-top:.7rem" }, name, wahl2, knopf("Schlüssel erzeugen", async () => { const s = await rufen("schluessel", { name: name.value || "Programm im Heimnetz", rolle: wahl2.value });
        schluesselort.replaceChildren(el("p", {}, "Dieser Schlüssel wird nur jetzt gezeigt:"), el("span", { class: "adresse" }, s.schluessel), kopieren(s.schluessel)); })), schluesselort_()));
}
let schluesselort;
const schluesselort_ = () => (schluesselort = el("div"));

/* --- Auswertung ------------------------------------------------------------------------------------ */

let zeitraum = 168;
async function auswertung() {
  const [s] = await Promise.all([rufen("statistik", { stunden: zeitraum, letzte: 100 }), ueberblick()]);
  const heute = s.taeglich.at(-1), wert = (gross, klein) => el("div", { class: "wert" }, el("strong", {}, gross), el("span", {}, klein)), zahl = (n) => (n ?? 0).toLocaleString("de-DE");
  const groesse = (b) => (b > 1e9 ? `${(b / 1e9).toLocaleString("de-DE", { maximumFractionDigits: 1 })} GB` : b > 1e6 ? `${(b / 1e6).toLocaleString("de-DE", { maximumFractionDigits: 1 })} MB` : `${Math.max(1, Math.round((b || 0) / 1000))} KB`);
  const tokens = s.tokens_geschaetzt.an_die_kis + s.tokens_geschaetzt.von_den_kis;
  const tabelle = (kopf, zeilen, zahlen = true) => el("div", { class: "tabelle" }, el("table", {}, el("thead", {}, el("tr", {}, kopf.map((k, i) => el("th", { class: i && zahlen ? "z" : null }, k)))), el("tbody", {}, zeilen.map((z) => el("tr", {}, z.map((w, i) => el("td", { class: i && zahlen ? "z" : null }, w)))))));
  const nutzer = (je) => tabelle(["", "Gelesen", "Eingetragen", "Abgelehnt", "Tokens etwa"], Object.entries(je).sort((a, b) => b[1].aufrufe - a[1].aufrufe).map(([n, w]) => [n, zahl(w.gelesen), zahl(w.geschrieben), zahl(w.abgelehnt), zahl(w.tokens_geschaetzt)]));
  const haeufig = (titel, liste, leer) => el("section", { class: "abschnitt" }, el("h2", {}, titel), liste.length ? el("ul", { class: "projekte" }, liste.slice(0, 10).map(([t, n, h]) => el("li", {}, h ? el("a", { href: h }, t) : t, n > 1 ? el("span", { class: "klein" }, ` (${n} Mal)`) : ""))) : el("p", { class: "leer" }, leer));
  return [titelzeile("Auswertung", "Was BobNet bringt, was es kostet und wo es hakt.", el("select", { class: "feld", style: "width:auto", "aria-label": "Zeitraum", onchange: (e) => { zeitraum = +e.target.value; zeigen(); } },
      [[24, "Letzte 24 Stunden"], [168, "Letzte 7 Tage"], [720, "Letzte 30 Tage"], [2160, "Letzte 90 Tage"]].map(([w, t]) => el("option", { value: w, selected: w === zeitraum }, t)))),
    el("div", { class: "werte" }, wert(zahl(s.suche.anzahl), `Suchen, ${s.suche.ohne_treffer ? `${zahl(s.suche.ohne_treffer)} davon ohne Treffer` : "alle mit Treffer"}`),
      wert(s.suche.ms_mitte === null ? "–" : s.suche.ms_mitte < 100 ? "unter 0,1 s" : `${(s.suche.ms_mitte / 1000).toLocaleString("de-DE", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} s`, "dauert eine Suche normalerweise"),
      wert(heute && heute.notizen ? `${Math.round((heute.je_geoeffnet / heute.notizen) * 100)} %` : "–", "der Notizen wurden schon einmal geöffnet"), wert(tokens > 9999 ? `${Math.round(tokens / 1000).toLocaleString("de-DE")} Tsd.` : zahl(tokens), "Tokens Nutzungsvolumen, grob geschätzt")),
    s.taeglich.length ? el("section", { class: "abschnitt" }, el("h2", {}, "So wächst der Speicher"), saeulen(s.taeglich)) : null,
    el("div", { class: "zweispaltig" }, el("section", { class: "abschnitt" }, el("h2", {}, "Welche KI nutzt BobNet?"), Object.keys(s.je_ki).length ? nutzer(s.je_ki) : el("p", { class: "leer" }, "In diesem Zeitraum niemand."), el("h2", { style: "margin:1.75rem 0 .8rem" }, "Welches Projekt?"), Object.keys(s.je_projekt).length ? nutzer(s.je_projekt) : el("p", { class: "leer" }, "Noch keines.")),
      el("div", {}, haeufig("Gesucht, aber nicht gefunden", s.suchen_ohne_treffer.map((x) => [x.frage, x.anzahl]), "Bisher wurde alles gefunden."), haeufig("Am häufigsten geöffnet", s.oft_geoeffnet.map((x) => [x.titel || x.pfad, x.anzahl, wegZu(x.pfad)]), "Noch hat niemand eine Notiz geöffnet."))),
    el("div", { class: "zweispaltig" }, haeufig("Abgelehnt, und warum", s.ablehnungen.map((x) => [x.grund.replace(/^[^:]*: /, ""), x.anzahl]), "Es wurde nichts abgelehnt."), haeufig("Fehler", s.fehler.map((x) => [`${x.zeit}, ${x.werkzeug}: ${x.grund}`, 1]), "Keine Fehler.")),
    heute ? el("section", { class: "abschnitt" }, el("h2", {}, "Platz auf der Platte"), el("p", {}, `Notizen ${groesse(heute.bytes_notizen)}, Verlauf ${groesse(heute.bytes_verlauf)}, Suchindex ${groesse(heute.bytes_suchindex)}, Suchmodell ${groesse(heute.bytes_suchmodell)}. Frei sind noch ${groesse(heute.bytes_frei)}.`)) : null,
    el("details", {}, el("summary", {}, "Debug-Log ansehen"), el("p", { class: "klein", style: "margin-bottom:.6rem" }, `Bleibt auf deinem Gerät. Suchtexte verschwinden nach ${s.suchtexte_tage} Tagen, der Rest nach ${s.log_tage}. Notiztexte stehen nie darin.`),
      tabelle(["Wann", "Wer", "Was", "Dauer", "Ergebnis"], s.letzte.map((z) => [new Date(z.zeit * 1000).toLocaleString("de-DE", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit" }), `${z.wer}${z.projekt ? ` (${z.projekt})` : ""}`, `${z.werkzeug}${z.frage ? `: ${z.frage}` : ""}`, `${Math.round(z.ms)} ms`, z.ergebnis === "ok" ? (z.treffer === null ? "ok" : viele(z.treffer, "Treffer", "Treffer")) : z.grund]), false))];
}

function saeulen(tage) {
  const b = Math.max(300, Math.min(inhalt.clientWidth, 1100)), h = 190, links = 40, max = Math.max(4, ...tage.map((t) => t.kurzzeit + t.langzeit)), stufe = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000].find((s) => max / s <= 4) || 5000, oben = Math.ceil(max / stufe) * stufe;
  const y = (w) => h - (w / oben) * (h - 12), schritt = (b - links) / Math.max(tage.length, 7), breit = Math.min(24, schritt * 0.7), blase = el("div", { class: "hinweisblase", hidden: true });
  const form = (x, y0, y1, rund) => { const r = rund ? Math.min(4, (y0 - y1) / 2) : 0; return `M${x} ${y0}V${y1 + r}q0 ${-r} ${r} ${-r}h${breit - 2 * r}q${r} 0 ${r} ${r}V${y0}z`; };
  const svg = sv("svg", { viewBox: `0 0 ${b} ${h + 26}`, role: "group", "aria-label": "Zahl der Notizen je Tag" },
    Array.from({ length: oben / stufe + 1 }, (_, i) => i * stufe).map((w) => [sv("line", { x1: links, x2: b, y1: y(w), y2: y(w), stroke: "var(--linie)" }), sv("text", { x: links - 8, y: y(w) + 4, "text-anchor": "end" }, w)]),
    tage.map((t, i) => { const x = links + i * schritt + (schritt - breit) / 2, mitte = y(t.langzeit), ende = y(t.langzeit + t.kurzzeit);
      const auf = () => { blase.replaceChildren(el("b", {}, viele(t.langzeit + t.kurzzeit, "Notiz", "Notizen")), `${schoen(t.tag)}: ${t.langzeit} Langzeit, ${t.kurzzeit} Kurzzeit, ${t.archiv} im Archiv`); blase.hidden = false; const f = svg.clientWidth / b; blase.style.left = `${Math.min(x * f, svg.clientWidth - 230)}px`; blase.style.top = `${Math.max(0, ende * f - 74)}px`; };
      return sv("g", { class: "saeule", tabindex: 0, role: "img", "aria-label": `${schoen(t.tag)}: ${t.langzeit + t.kurzzeit} Notizen`, onpointerenter: auf, onfocus: auf, onpointerleave: () => { blase.hidden = true; }, onblur: () => { blase.hidden = true; } },
        sv("path", { d: `M${links + i * schritt} 0h${schritt}v${h}h${-schritt}z`, fill: "transparent" }), t.langzeit > 0 && sv("path", { d: form(x, h, mitte, !t.kurzzeit), fill: "var(--lang)" }), t.kurzzeit > 0 && sv("path", { d: form(x, mitte - (t.langzeit ? 2 : 0), ende, true), fill: "var(--kurz)" }),
        (i === 0 || i === tage.length - 1 || (tage.length <= 8)) && sv("text", { x: x + breit / 2, y: h + 19, "text-anchor": "middle" }, datum(t.tag).toLocaleDateString("de-DE", { day: "numeric", month: "numeric" }))); }));
  const feld = (f) => sv("svg", { viewBox: "0 0 12 12", "aria-hidden": "true" }, sv("rect", { width: 12, height: 12, rx: 3, fill: f }));
  return el("div", { class: "diagramm" }, svg, blase, el("div", { class: "legende" }, el("span", {}, feld("var(--lang)"), "Langzeit"), el("span", {}, feld("var(--kurz)"), "Kurzzeit")));
}

/* --- Mehr ------------------------------------------------------------------------------------------- */

async function mehr() {
  const [{ punkte }, regeln] = await Promise.all([rufen("verlauf", { anzahl: 1 }), rufen("regeln"), ueberblick()]);
  const h = stand.haus, name = el("input", { class: "feld", placeholder: "Name, zum Beispiel: Vor dem Testbetrieb", "aria-label": "Name des Sicherungspunkts", style: "max-width:22rem" });
  const regel = (k, titel, text) => { const feld = el("textarea", { class: "feld", rows: 12, "aria-label": titel, wert: regeln[k] });
    return el("details", {}, el("summary", {}, titel), el("p", { class: "klein", style: "margin-bottom:.6rem" }, text), feld, el("p", { style: "margin-top:.7rem" }, knopf("Regeln speichern", async () => { await aendern("regeln_setzen", { name: k, text: feld.value }, "Regeln gespeichert."); }, "du"))); };
  return [titelzeile("Mehr"), el("section", { class: "abschnitt nurmobil" }, el("div", { class: "knopfreihe" }, el("a", { class: "knopf", href: "#/kis" }, "KIs"), el("a", { class: "knopf", href: "#/auswertung" }, "Auswertung"), el("a", { class: "knopf", href: "#/notizen/archiv" }, "Archiv"))),
    el("section", { class: "abschnitt" }, el("h2", {}, "Regeln für deine KIs"), el("p", { style: "margin-bottom:.5rem" }, "Jede KI liest sie, ändern kannst nur du."), regel("Regeln", "Die ganze Liste", "Liest jede KI einmal pro Gespräch."), regel("Kurzregeln", "Die Kurzfassung", "Für kleinere KIs, geht bei jeder Verbindung mit.")),
    el("section", { class: "abschnitt" }, el("h2", {}, "Sicherungspunkte"), el("p", { style: "margin-bottom:.8rem" }, "Ein Sicherungspunkt merkt sich den ganzen Speicher. Du kannst jederzeit dorthin zurück, und auch das lässt sich wieder zurücknehmen."),
      el("div", { class: "knopfreihe" }, name, knopf("Sicherungspunkt setzen", async () => { await rufen("punkt", { name: name.value }); melden("Sicherungspunkt gesetzt."); await zeigen(); }, "du")),
      punkte.length ? el("ul", { class: "projekte", style: "margin-top:.8rem" }, punkte.map((p) => el("li", { class: "knopfreihe", style: "justify-content:space-between" }, el("span", {}, el("strong", {}, p.name), el("span", { class: "klein" }, ` ${p.zeit} Uhr`)),
        knopf("Hierhin zurück", async () => { if (await fragen("Speicher zurücksetzen?", `Alles, was nach „${p.name}“ eingetragen wurde, verschwindet aus den Notizen. Im Blog kannst du das zurücknehmen.`, "Zurücksetzen")) { await aendern("zuruecksetzen", { id: p.id }, "Zurückgesetzt."); await zeigen(); } })))) : null),
    el("section", { class: "abschnitt" }, el("h2", {}, "Daten aus Home Assistant"), el("p", {}, { aus: "Ausgeschaltet. In den Einstellungen der App kannst du „Gerätedaten übernehmen“ einschalten.", wartet: "Wird gerade gelesen …", ok: `${viele(h.notizen, "Notiz", "Notizen")} über Räume, Geräte und Automationen, zuletzt abgeglichen am ${h.zeit} Uhr.`, fehler: `Letzter Abgleich nicht geklappt: ${h.meldung}` }[h.zustand]),
      el("p", { class: "klein", style: "margin:.3rem 0 .8rem" }, "BobNet liest nur. Messwerte, Anwesenheit, Kamerabilder und Zugangsdaten bleiben draußen."), h.zustand !== "aus" && knopf("Jetzt abgleichen", async () => { await rufen("haus_jetzt"); melden("Home Assistant wird neu gelesen. Das dauert ein paar Sekunden."); setTimeout(zeigen, 6000); })),
    el("section", { class: "abschnitt" }, el("h2", {}, "Über diese Installation"), el("p", {}, { aktiv: "Die Suche versteht Bedeutung, nicht nur einzelne Wörter.", laedt: "Das Suchmodell wird noch geladen. Bis dahin findet die Suche nur genaue Wörter.", fehler: `Das Suchmodell ließ sich nicht laden, die Suche nach Wörtern läuft: ${stand.suche.meldung}`, aus: "Die Suche findet Wörter, das Suchmodell ist ausgeschaltet." }[stand.suche.zustand]), el("p", { class: "klein" }, `BobNet ${stand.version}. Schrift: Atkinson Hyperlegible Next, Lizenz OFL.`))];
}

/* Die Vorschau hat keine eigene Adresse, dort merkt sich die Seite den Ort selbst. */
let ortVorschau = "";
const weg = () => (window.bobnetBeispiel ? ortVorschau : location.hash);
function gehe(ziel) {
  if (window.bobnetBeispiel) { ortVorschau = ziel; angekommen(); } else location.hash = ziel;
}

/* --- Wegweiser ----------------------------------------------------------------------------------------- */

async function ueberblick() { stand = await rufen("ueberblick"); return stand; }

async function zeichnen(seite) {
  const nr = ++zeichnung;
  try {
    const teile = (await seite()).flat(3).filter(Boolean);
    if (nr !== zeichnung) return;
    rahmen(weg().split("/")[1]?.replace("notiz", "notizen").replace("notizenen", "notizen") || "start");
    inhalt.replaceChildren(...teile);
  } catch (f) {
    if (nr !== zeichnung) return;
    rahmen("");
    inhalt.replaceChildren(el("h1", {}, "Das hat nicht geklappt"), el("p", { class: "leer" }, f.message), knopf("Noch einmal versuchen", zeigen), " ", el("a", { class: "knopf", href: "#/start" }, "Zur Startseite"));
  }
}

const SEITEN = { start: () => start(), blog, notizen, notiz, klaeren, kis, auswertung, mehr };
async function zeigen() {
  const [, name = "start", ...rest] = weg().split("/");
  const teile = rest.map((t) => { try { return decodeURIComponent(t); } catch { return t; } });
  await zeichnen(() => (SEITEN[name] || SEITEN.start)(...teile));
}

async function angekommen() { await zeigen(); scrollTo(0, 0); inhalt.focus({ preventScroll: true }); }
if (window.bobnetBeispiel) addEventListener("click", (e) => { const a = e.target.closest?.('a[href^="#/"]'); if (a) { e.preventDefault(); gehe(a.getAttribute("href")); } });
else addEventListener("hashchange", angekommen);
let breiteVorher = innerWidth, groessenuhr;
addEventListener("resize", () => { clearTimeout(groessenuhr); groessenuhr = setTimeout(() => { if (Math.abs(innerWidth - breiteVorher) > 60 && !inhalt.querySelector("textarea:focus,input:focus")) { breiteVorher = innerWidth; zeigen(); } }, 250); });
zeigen();
