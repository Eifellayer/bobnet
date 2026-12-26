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
const BEREICHE = { alles: "sieht alles", technik: "sieht nur Ausgewähltes" };
const SVGNS = "http://www.w3.org/2000/svg";
const inhalt = document.getElementById("inhalt");
let stand = null;
let zeichnung = 0, gezeichnet = 0, arbeitet = 0;
let strom = null, nachfuehren = null;  // was die offene Seite von selbst mitbekommt, siehe „Mitlaufen“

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
  k.disabled = true; arbeitet++;
  try { await tun(); } catch (f) { melden(f.message, null, true); } finally { k.disabled = false; arbeitet--; }
}

async function rufen(aktion, daten = {}, signal = undefined) {
  if (window.bobnetBeispiel) return window.bobnetBeispiel(aktion, daten);
  let antwort;
  try {
    antwort = await fetch(`api/${aktion}`, { method: "POST", headers: { "content-type": "application/json", "x-bobnet": "1" }, body: JSON.stringify(daten), signal });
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

/* --- Bilder ------------------------------------------------------------------------------------ */

const BILDZEICHEN = "M4 6.5h16v11H4zM4 15l4.5-4 3.5 3 3-2.5 5 4M9 9.6v.1";
const DIREKT = ["image/png", "image/jpeg", "image/webp", "image/gif"];

/** Handyfotos sind oft riesig oder in einem Format, das nur das Handy kennt. Dann rechnet der Browser sie vorher um. */
async function passend(datei) {
  if (DIREKT.includes(datei.type) && datei.size < 3e6) return datei;
  let bild;
  try { bild = await createImageBitmap(datei, { imageOrientation: "from-image" }); } catch {
    throw new Error(/hei[cf]/i.test(datei.type + datei.name) ? "Dein Browser kann dieses Fotoformat (HEIC) nicht lesen. Mach einen Screenshot vom Foto und nimm den, oder stell die Kamera auf JPEG um."
      : `„${datei.name || "Diese Datei"}“ ist kein Bild, das dein Browser lesen kann.`); }
  const f = Math.min(1, 2200 / Math.max(bild.width, bild.height)), flaeche = el("canvas", { width: Math.round(bild.width * f), height: Math.round(bild.height * f) });
  flaeche.getContext("2d").drawImage(bild, 0, 0, flaeche.width, flaeche.height);
  return new Promise((fertig) => flaeche.toBlob(fertig, "image/jpeg", 0.9));
}

async function hochladen(pfad, datei, was = "") {
  const formular = new FormData();
  formular.append("pfad", pfad); formular.append("was", was); formular.append("bild", await passend(datei), "bild");
  let antwort;
  try { antwort = await fetch("api/bild_hochladen", { method: "POST", headers: { "x-bobnet": "1" }, body: formular }); } catch { throw new Error("Das Bild kam nicht an. Ist die Verbindung da?"); }
  const werte = await antwort.json().catch(() => ({ fehler: "Das Bild kam nicht an. Vielleicht ist es zu groß." }));
  if (!antwort.ok) throw new Error(werte.fehler);
  return werte;
}

const bilderAus = (daten) => [...(daten?.files || [])].filter((d) => d.type.startsWith("image/"));
/** Bilder annehmen: über den Knopf, aus der Zwischenablage oder hineingezogen. */
function annehmen(bereich, nimm) {
  bereich.addEventListener("paste", (e) => { const b = bilderAus(e.clipboardData); if (b.length) { e.preventDefault(); nimm(b); } });
  bereich.addEventListener("dragover", (e) => { if ([...(e.dataTransfer?.types || [])].includes("Files")) { e.preventDefault(); bereich.classList.add("ziel"); } });
  bereich.addEventListener("dragleave", (e) => { if (!bereich.contains(e.relatedTarget)) bereich.classList.remove("ziel"); });
  bereich.addEventListener("drop", (e) => { bereich.classList.remove("ziel"); const b = bilderAus(e.dataTransfer); if (b.length) { e.preventDefault(); nimm(b); } });
}
function bildknopf(text, nimm, art = "") {
  const feld = el("input", { type: "file", accept: "image/*", multiple: true, hidden: true, onchange: () => { nimm([...feld.files]); feld.value = ""; } });
  return [feld, el("button", { type: "button", class: `knopf ${art}`, onclick: () => feld.click() }, bildchen(BILDZEICHEN), text)];
}

const bildort = (id) => `bild/${id}`;
function grossZeigen(b) {
  const d = el("dialog", { class: "gross", "aria-label": b.was || "Bild", onclose: () => d.remove(), onclick: (e) => { if (e.target === d || e.target.tagName === "IMG") d.close(); } },
    el("img", { src: bildort(b.id), alt: b.was || "Bild ohne Beschreibung" }), el("p", {}, b.was || "", b.titel && [" ", el("a", { href: wegZu(b.pfad), onclick: () => d.close() }, b.titel)]),
    el("form", { method: "dialog" }, el("button", { class: "knopf" }, "Schließen")));
  document.body.append(d);
  d.showModal();
}
const bildkarte = (b, ...fuss) => el("figure", { class: "bildkarte" }, el("button", { type: "button", class: "bildflaeche", "aria-label": `Groß ansehen: ${b.was || "Bild"}`, onclick: () => grossZeigen(b) },
  el("img", { src: bildort(b.id), alt: b.was || "", loading: "lazy" })), el("figcaption", {}, fuss));

/** Die Bilder einer Notiz, mit Beschreibung, Löschen und dem Platz für neue. */
function bildteil(n, fest, neu) {
  const da = n.bilder.filter((b) => b.da);
  if (!da.length && fest) return null;
  const nimm = async (dateien) => {
    try { for (const [i, d] of dateien.entries()) { melden(dateien.length > 1 ? `Bild ${i + 1} von ${dateien.length} wird übertragen …` : "Bild wird übertragen …"); await hochladen(n.pfad, d); }
      melden(dateien.length > 1 ? "Bilder gespeichert." : "Bild gespeichert."); } catch (f) { melden(f.message, null, true); }
    await neu("lesen");
  };
  const karten = da.map((b) => {
    const text = el("span", {}, b.was || "Noch ohne Beschreibung"), fuss = el("div", { class: "bildfuss" }, text, el("div", { class: "fussreihe" },
      !fest && textknopf(b.was ? "Ändern" : "Beschreiben", async () => { const feld = el("input", { class: "feld", wert: b.was, maxlength: 300, "aria-label": "Was ist zu sehen?", placeholder: "Was ist zu sehen?" });
        fuss.replaceChildren(el("form", { class: "knopfreihe", onsubmit: (e) => { e.preventDefault(); beschaeftigt(e.submitter, async () => { await aendern("bild_beschreiben", { pfad: n.pfad, id: b.id, was: feld.value }, "Beschreibung gespeichert."); await neu("lesen"); }); } }, feld, el("button", { class: "knopf du" }, "Speichern"))); feld.focus(); }),
      textknopf("Löschen", async () => { if (await fragen("Bild löschen?", "Das Bild ist dann sofort und endgültig weg. Nur in älteren Sicherungen von Home Assistant kann es noch stecken.", "Löschen", "weg")) { await rufen("bild_loeschen", { pfad: n.pfad, id: b.id }); melden("Bild gelöscht."); await neu("lesen"); } })));
    return bildkarte(b, fuss);
  });
  const teil = el("section", { class: "bildteil" }, karten.length ? el("div", { class: "bilder" }, karten) : null, !fest && el("div", { class: "knopfreihe" }, bildknopf(da.length ? "Noch ein Bild" : "Bild dazu", nimm)));
  if (!fest) annehmen(teil, nimm);
  return teil;
}

async function bilder() {
  const [d] = await Promise.all([rufen("bilder"), ueberblick()]);
  return [titelzeile("Bilder", d.bilder.length ? `${viele(d.bilder.length, "Bild", "Bilder")} aus deinen Notizen. Deine KIs finden sie über die Beschreibung.` : ""),
    d.bilder.length ? el("div", { class: "bilder wand" }, d.bilder.map((b) => bildkarte(b, el("a", { href: wegZu(b.pfad) }, b.titel), b.was && el("span", { class: "klein" }, b.was))))
      : el("p", { class: "leer" }, "Noch keine Bilder. Häng auf der Startseite oder in einer Notiz ein Bild an, zum Beispiel ein Bildschirmfoto oder das Typenschild eines Geräts.")];
}

/* --- Mehreres zurücknehmen ------------------------------------------------------------------------- */

/** Zeigt zuerst, was sich ändert, und nimmt dann alles auf einmal zurück. Mit „punkt“ in der Wahl geht es ganz auf einen Sicherungspunkt zurück. */
async function zuruecknehmen(wahl, titel) {
  const v = await rufen("vorschau", wahl), ganz = Boolean(wahl.punkt), knopftext = ganz ? "Zurücksetzen" : "Zurücknehmen";
  if (!v.notizen.length && ganz) { melden("Seit diesem Sicherungspunkt hat sich an den Notizen nichts geändert."); return; }
  if (!v.notizen.length) { melden(v.offen.length ? "Das geht nicht mehr: An diesen Notizen wurde danach weitergeschrieben." : "Hier gibt es nichts mehr zurückzunehmen."); return; }
  const gruppe = (kopf, liste) => (liste.length ? [el("h3", {}, `${kopf} (${liste.length})`), el("ul", {}, liste.slice(0, 40).map((t) => el("li", {}, t)), liste.length > 40 && el("li", {}, `und ${liste.length - 40} weitere`))] : null);
  const nach = (w) => v.notizen.filter((n) => n.was === w).map((n) => n.titel);
  const ja = await new Promise((fertig) => {
    const d = el("dialog", { class: "vorschau", "aria-label": titel, onclose: () => { d.remove(); fertig(d.returnValue === "ja"); } }, el("h2", {}, titel),
      ganz ? [el("p", {}, "Damit verlierst du alles, was seitdem eingetragen wurde: ", Object.entries(v.je).map(([wer, n], i) => [i ? ", " : "", `${viele(n, "Änderung", "Änderungen")} `, el("strong", {}, wer === "Besitzer" ? "von dir" : `von ${wer}`)]), "."),
        el("p", { class: "klein" }, "Im Blog kannst du das Zurücksetzen wieder aufheben. Willst du nur die Einträge einer KI oder eines Tages loswerden, geht das im Blog einzeln.")]
        : el("p", {}, `Das nimmt ${viele(v.anzahl, "Änderung", "Änderungen")} zurück. Danach kannst du es dir immer noch anders überlegen.`),
      el("p", { class: "klein" }, wahl.wer !== "Besitzer" && !(ganz && Object.keys(v.je).every((w) => w === "Besitzer")) && "Deine KIs erfahren beim nächsten Mal, welche ihrer Einträge weg sind. ", "Der alte Text bleibt im Blog nachlesbar."),
      el("div", { class: "rolle" }, gruppe("Verschwindet", nach("verschwindet")), gruppe("Kommt wieder", nach("kommt wieder")), gruppe("Bekommt den Stand von vorher", nach("bekommt den Stand von vorher")),
        v.offen.length ? [gruppe("Bleibt, wie es ist", v.offen.map((o) => o.was.replace(/^[^:]*: /, ""))), el("p", { class: "klein" }, "Daran hat danach noch jemand weitergeschrieben. Das ginge sonst verloren.")] : null),
      el("form", { method: "dialog", class: "knopfreihe" }, el("button", { class: ganz ? "knopf weg" : "knopf du", value: "ja" }, knopftext), el("button", { class: "knopf", value: "" }, "Abbrechen")));
    document.body.append(d);
    d.showModal();
  });
  if (!ja) return;
  if (ganz) { await aendern("zuruecksetzen", { punkt: wahl.punkt, marke: v.marke }, "Zurückgesetzt."); await zeigen(); return; }
  await aendern("zuruecknehmen", { ...wahl, marke: v.marke }, `${viele(v.anzahl, "Änderung", "Änderungen")} zurückgenommen.`);
  await zeigen();
}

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
  ["bilder", "Bilder"], ["kis", "KIs"], ["mehr", "Mehr", "M5 7h14M5 12h14M5 17h14"],
];

const zuKlaeren = () => (stand ? stand.eingang.length + stand.dazu.length + stand.faellig.length + stand.nachfragen.length : 0);
const zahl = (k) => (k === "klaeren" && zuKlaeren() ? el("span", { class: "zahl" }, zuKlaeren()) : null);
/** Nur die Zahl an „Zu klären“ erneuern. Der Rest der Leiste bleibt stehen, sonst ginge Getipptes im Suchfeld verloren. */
function zahlErneuern() {
  for (const a of document.querySelectorAll('.wege a[href="#/klaeren"],#leiste a[href="#/klaeren"]')) { a.querySelector(".zahl")?.remove(); a.append(zahl("klaeren") || ""); }
}

function rahmen(bereich) {
  const jetzt = (k, hier) => (k === hier ? "page" : null);
  document.getElementById("kopf").replaceChildren(
    el("a", { class: "marke", href: "#/start" }, sv("svg", { viewBox: "0 0 32 32", "aria-hidden": "true" },
      sv("path", { d: "M7 23 13 9l12 5-6 11z", fill: "none", stroke: "#8d97cf", "stroke-width": "1.6" }),
      sv("circle", { cx: 7, cy: 23, r: 3.4, fill: "#6a9cf0" }), sv("circle", { cx: 13, cy: 9, r: 3.4, fill: "#e8615a" }),
      sv("circle", { cx: 25, cy: 14, r: 4.6, fill: "#f2c230" }), sv("circle", { cx: 19, cy: 25, r: 2.6, fill: "#e8615a" })), "BobNet"),
    el("nav", { class: "wege", "aria-label": "Hauptbereiche" }, WEGE.map(([k, name]) => el("a", { href: `#/${k}`, "aria-current": jetzt(k, ["auswertung", "systemlast"].includes(bereich) ? "mehr" : bereich) }, name, zahl(k)))),
    el("form", { class: "kopfsuche", role: "search", onsubmit: (e) => { e.preventDefault(); const q = e.target.q.value.trim(); if (q) gehe(`#/notizen/suche/${encodeURIComponent(q)}`); } },
      el("input", { name: "q", type: "search", placeholder: "Notizen durchsuchen", "aria-label": "Notizen durchsuchen" })));
  const unten = ["kis", "auswertung", "systemlast", "bilder"].includes(bereich) ? "mehr" : bereich;
  document.getElementById("leiste").replaceChildren(...WEGE.filter((w) => w[2]).map(([k, name, d]) => el("a", { href: `#/${k}`, "aria-current": jetzt(k, unten) }, bildchen(d), name, zahl(k))));
}

const titelzeile = (titel, text, ...rest) => el("div", { class: "titelzeile" }, el("div", {}, el("h1", {}, titel), text && el("p", {}, text)), rest);

/* --- Start ------------------------------------------------------------------------------------- */

function merkfeld(nachher, gehoertZu = null, frage = "") {
  // Eine knappe Antwort wie „44“ findet später niemand wieder, deshalb steht dann die Frage davor.
  const mitFrage = (t) => (!frage || !t || (frage.toLowerCase().match(/[\p{L}\d]{4,}/gu) || []).some((w) => t.toLowerCase().includes(w)) ? t : `${frage}: ${t}`);
  const text = el("textarea", { name: "text", placeholder: gehoertZu ? "Was gehört noch dazu?" : frage ? "Deine Antwort …" : "Merk dir …", "aria-label": "Neuer Eintrag", rows: 1, required: true,
    onkeydown: (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) e.target.form.requestSubmit(); } });
  const tag = el("input", { type: "date", name: "ablauf", "aria-label": "Gilt bis", hidden: true });
  const streifen = el("div", { class: "streifen", hidden: true });
  let dateien = [], bereit = Promise.resolve();
  // Gleich beim Auswählen umrechnen: Was nicht geht, soll der Besitzer sofort hören und nicht erst nach dem Merken.
  const nimm = (neue) => { text.required = false; bereit = bereit.then(async () => { for (const d of neue) try { dateien = [...dateien, await passend(d)].slice(0, 12); } catch (f) { melden(f.message, null, true); } finally { malen(); } }); };
  const malen = () => { streifen.hidden = !dateien.length; text.required = !dateien.length;
    streifen.replaceChildren(...dateien.map((d) => { const bild = el("img", { alt: d.name || "Bild", src: URL.createObjectURL(d), onload: () => URL.revokeObjectURL(bild.src) });
      return el("button", { type: "button", title: "Wieder herausnehmen", "aria-label": `${d.name || "Bild"} wieder herausnehmen`, onclick: () => { dateien = dateien.filter((x) => x !== d); malen(); } }, bild); })); };
  const art = el("select", { name: "art", "aria-label": "Art des Eintrags", onchange: () => { tag.hidden = art.value !== "termin"; tag.required = !tag.hidden; } },
    Object.entries(ART_EINZELN).filter(([k]) => k !== "haus").map(([k, v]) => el("option", { value: k, selected: k === "wissen" }, v)));
  const form = el("form", { class: "merken", onsubmit: (e) => {
    e.preventDefault();
    beschaeftigt(e.submitter || e.target.querySelector("button.du"), async () => {
      await bereit;
      if (!dateien.length && !text.value.trim()) return;
      const heute = HEUTE().toLocaleDateString("de-DE", { day: "numeric", month: "long", year: "numeric" });
      const n = await aendern("merken", { text: mitFrage(text.value.trim()) || `Bild vom ${heute}`, art: art.value, ablauf: tag.value || null, gehoert_zu: gehoertZu }, dateien.length ? "Gemerkt, Bilder folgen …" : "Gemerkt. Alle KIs können es ab jetzt nachlesen.");
      try { for (const d of dateien) await hochladen(n.pfad, d); if (dateien.length) melden("Gemerkt, mit Bild."); } catch (f) { melden(`Der Text ist gemerkt, aber: ${f.message}`, null, true); }
      await nachher(n);
    });
  } }, text, streifen, el("div", { class: "wahl" }, art, tag, bildknopf("Bild dazu", nimm)), el("button", { class: "knopf du" }, "Merken"));
  annehmen(form, nimm);
  return form;
}

/** „neue“ sind die Pfade, deren Stern gerade erst dazukommt. */
function sternkarte(karte, neue = []) {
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
        const kommt = neue.indexOf(n[0]), tief = Math.min(170, y - 6), von = x < breite / 2 ? 1 : -1;
        return sv("g", { class: `stern ${kommt >= 0 ? "ankunft" : ""}`, style: kommt >= 0 && `--wann:${Math.min(kommt, 8) * 0.35}s;--weg:${von * tief * 1.5}px,${-tief}px`, "data-pfad": n[0], tabindex: g.notizen.length > 40 ? null : 0, role: "link", "aria-label": n[1], onpointerenter: () => zeigen_(nr), onfocus: () => zeigen_(nr), onpointerleave: () => { blase.hidden = true; }, onblur: () => { blase.hidden = true; },
          onclick: () => { gehe(wegZu(n[0])); }, onkeydown: (e) => { if (e.key === "Enter") gehe(wegZu(n[0])); } },
          kommt >= 0 && [kommt < 8 && sv("path", { class: "schnuppe", d: `M${x} ${y - 1.6}L${x + von * 66} ${y - 44}L${x} ${y + 1.6}z` }), sv("circle", { class: "ring", cx: x, cy: y, r: 4 })],
          sv("circle", { class: "punkt", cx: x, cy: y, r: voll ? r : r - 0.8, fill: voll ? farbe(n) : "#1c2145", stroke: voll ? "#1c2145" : farbe(n), "stroke-width": voll ? 1 : 2.2 }),
          sv("circle", { class: "treffer", cx: x, cy: y, r: Math.max(r + 2, abstand * 0.62) })); }))));
  const punkt = (f, hohl) => sv("svg", { viewBox: "0 0 12 12", "aria-hidden": "true" }, sv("circle", { cx: 6, cy: 6, r: hohl ? 4 : 5, fill: hohl ? "none" : f, stroke: f, "stroke-width": hohl ? 2 : 0 }));
  return el("div", { class: "karte" }, svg, blase, el("div", { class: "legende" },
    el("span", {}, punkt("#f2c230"), "von dir"), el("span", {}, punkt("#e8615a"), "von einer KI"), el("span", {}, punkt("#6a9cf0"), "aus Home Assistant"),
    el("span", {}, punkt("#c5cbed"), "Langzeit"), el("span", {}, punkt("#c5cbed", true), "Kurzzeit, verfällt ungenutzt")));
}

function wartendes() {
  const offen = [[stand.eingang.length, "Eintrag wartet auf deine Freigabe.", "Einträge warten auf deine Freigabe."], [stand.dazu.length, "Notiz enthält etwas, das du so nicht gesagt hast.", "Notizen enthalten etwas, das du so nicht gesagt hast."],
    [stand.faellig.length, "Notiz könnte veraltet sein.", "Notizen könnten veraltet sein."],
    [stand.nachfragen.length, "alte Notiz hat lange niemand gebraucht.", "alte Notizen hat lange niemand gebraucht."]].filter((o) => o[0]);
  return [offen.length ? el("section", { class: "abschnitt wartet" }, offen.map(([n, eins, mehr]) => el("p", {}, viele(n, eins, mehr))), el("a", { class: "knopf", href: "#/klaeren" }, "Jetzt klären")) : "",
    !stand.kis.length ? el("section", { class: "abschnitt wartet" }, el("p", {}, "Noch ist keine KI verbunden."), el("a", { class: "knopf du", href: "#/kis" }, "KI verbinden")) : ""];
}

/** Das kleine Log: jede Zeile ein Handgriff, auch Nachsehen und Suchen. Im Blog steht nur, was sich geändert hat. */
function logzeilen(anzahl) {
  const heute = HEUTE().toDateString();
  return strom.log.slice(0, anzahl).map((z) => { const d = new Date(z.zeit * 1000), uhr = d.toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
    return el("li", { "data-nr": z.id, class: `art-${z.art}` }, el("time", { datetime: d.toISOString() }, d.toDateString() === heute ? uhr : `${d.toLocaleDateString("de-DE", { day: "numeric", month: "numeric" })} ${uhr}`),
      el("span", {}, el("strong", {}, z.wer), ` ${z.vor}`, z.titel && [" „", z.pfad ? el("a", { href: wegZu(z.pfad) }, z.titel) : z.titel, "“"], z.nach, z.projekt && [" ", el("span", { class: "wo" }, `(${z.projekt})`)])); });
}

async function start(neue = []) {
  let karte, bild, anzahl = 9;
  const blogteil = el("div"), wartet = el("div", { class: "durch" }), log = el("ol", { class: "log" });
  nachfuehren = async ({ zeilen, notizenNeu }) => {
    einreihen(log, logzeilen(anzahl));
    if (notizenNeu) {
      const alt = karte, neu = fortschreiben(alt, await rufen("karte")), kannte = new Set(alt.notizen.map((n) => n[0]));
      const dazu = neu.notizen.map((n) => n[0]).filter((p) => !kannte.has(p)), fokus = bild.contains(document.activeElement) && document.activeElement.dataset.pfad;
      const frisch = sternkarte(neu, dazu);
      frisch.classList.add("ruhig"); bild.replaceWith(frisch); [karte, bild] = [neu, frisch];
      if (fokus) bild.querySelector(`[data-pfad="${CSS.escape(fokus)}"]`)?.focus({ preventScroll: true });
      blogNachfuehren(blogteil, () => blogliste(stand.ereignisse.slice(0, 6), false));
      const jetzt = wartendes();
      if (wartet.textContent !== jetzt.map((k) => k.textContent || "").join("")) wartet.replaceChildren(...jetzt);
      zeilen = zeilen.filter((z) => !dazu.includes(z.pfad));
    }
    for (const z of zeilen.slice(0, 6)) blinken(bild, z);
  };
  [, karte] = await Promise.all([ueberblick(), rufen("karte"), strom || rufen("neues").then((s) => { strom ||= s; })]);
  bild = sternkarte(karte, neue);
  blogteil.append(blogliste(stand.ereignisse.slice(0, 6), false));
  wartet.append(...wartendes());
  log.append(...logzeilen(anzahl));
  const mehr = textknopf("Mehr zeigen", () => { const lang = anzahl === 9; anzahl = lang ? 40 : 9; log.replaceChildren(...logzeilen(anzahl)); mehr.textContent = lang ? "Weniger zeigen" : "Mehr zeigen"; });
  return [
    el("section", { class: "himmel" }, el("h1", { hidden: true }, "BobNet"), merkfeld(async (n) => { await zeichnen(() => start([n.pfad])); inhalt.querySelector("textarea")?.focus(); }), bild),
    el("div", { class: "zweispaltig" },
      el("section", { class: "abschnitt" }, el("h2", {}, "Neu im Blog"), blogteil,
        el("p", { style: "margin-top:1rem" }, el("a", { href: "#/blog" }, "Den ganzen Blog lesen"))),
      el("div", { class: "startrechts" }, wartet,
        el("section", { class: "abschnitt live" }, el("h2", {}, "Live-Log", el("span", { class: "puls", title: "Läuft von selbst mit" })), el("p", { class: "klein getrennt" }, "Gerade keine Verbindung zu BobNet. Ich versuche es weiter."),
          strom.log.length ? null : el("p", { class: "leer" }, "Noch ist nichts passiert. Sobald eine KI etwas nachsieht oder einträgt, steht es hier."), log, strom.log.length > 9 && mehr))),
  ];
}

/* --- Blog -------------------------------------------------------------------------------------- */

const gesehen = new Set();  // Schritte, die der Besitzer schon vor sich hatte, klappen nicht wieder zu

function blogliste(ereignisse, mitTagen = true, ganzeTage = false) {
  if (!ereignisse.length) return el("p", { class: "leer" }, "Noch nichts passiert. Sobald du oder eine KI etwas einträgt, steht es hier.");
  let letzter = "", reihe = 0;
  const versteckt = [], RUHIG = 4;
  const heute = HEUTE().toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit", year: "numeric" });
  return el("div", {}, ereignisse.flatMap((e, i) => {
    const [tag, uhr] = e.zeit.split(" "), aus = [], vor = ereignisse[i - 1], nach = ereignisse[i + 1];
    const zusammen = (a, b) => a && b && a.wer === b.wer && (!mitTagen || a.zeit.split(" ")[0] === b.zeit.split(" ")[0]);
    reihe = zusammen(vor, e) ? reihe + 1 : 1;
    if (mitTagen && tag !== letzter) { letzter = tag; const [t, m, j] = tag.split(".");
      const name = tag === heute ? "Heute" : new Date(+j, +m - 1, +t).toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long" });
      aus.push(el("div", { class: "tagzeile" }, el("h2", { class: "tag" }, name), ganzeTage && textknopf("Ganzen Tag zurücknehmen", () => zuruecknehmen({ tag: `${j}-${m}-${t}` }, `${name === "Heute" ? "Alles von heute" : `Alles vom ${name}`} zurücknehmen?`)))); }
    const stelle = el("div");
    const titel = /„(.*)“/.exec(e.satz), davor = titel ? e.satz.slice(0, titel.index + 1) : e.satz, danach = titel ? e.satz.slice(titel.index + 1 + titel[1].length) : "";
    aus.push(el("article", { class: "eintrag", "data-nr": e.id }, wappen(e.wer), el("div", {},
      el("p", {}, davor, titel && (e.pfad ? el("a", { href: wegZu(e.pfad) }, titel[1]) : titel[1]), danach),
      el("div", { class: "fuss" }, el("span", {}, tag === heute ? `${uhr} Uhr` : mitTagen ? `${uhr} Uhr` : `${tag.slice(0, 6)} ${uhr}`),
        textknopf("Was genau?", async () => { if (stelle.childElementCount) stelle.replaceChildren(); else stelle.append(await unterschied(e.id)); }),
        textknopf("Rückgängig", async () => { await aendern("rueckgaengig", { id: e.id }, "Zurückgenommen."); await zeigen(); })), stelle)));
    // Schreibt jemand viel am Stück, genügen die ersten paar. Der Rest kommt auf Wunsch.
    if (reihe > RUHIG && !gesehen.has(e.id)) { aus.at(-1).hidden = true; versteckt.push(aus.at(-1)); }
    if (!zusammen(e, nach) && versteckt.length) { const rest = versteckt.splice(0);
      if (rest.length === 1) rest[0].hidden = false;
      else { const mehr = el("p", { class: "weitere" }, textknopf(`${rest.length} weitere Schritte von ${e.wer === "Du" ? "dir" : e.wer} zeigen`, () => { rest.forEach((r) => { r.hidden = false; gesehen.add(r.dataset.nr); }); mehr.remove(); })); aus.push(mehr); } }
    return aus;
  }));
}

async function unterschied(id) {
  const { zeilen } = await rufen("unterschied", { id });
  return el("div", { class: "aenderung" }, zeilen.length ? zeilen.map((z) => el(z.neu ? "ins" : "del", {}, z.text)) : "Am Text selbst hat sich nichts geändert, nur an Einordnung, Datum oder Verweisen.");
}

function blogNachfuehren(ort, bauen) {
  for (const k of ort.querySelectorAll(".eintrag:not([hidden])")) gesehen.add(k.dataset.nr);
  einreihen(ort, [bauen()].flat());
}

async function blog(wer = "") {
  let anzahl = 40;
  const ort = el("div"), je = {};
  const laden = async () => { const { ereignisse } = await rufen("verlauf", wer ? { anzahl, wer } : { anzahl });
    blogNachfuehren(ort, () => [blogliste(ereignisse, true, !wer), ereignisse.length >= anzahl ? knopf("Ältere Einträge zeigen", async () => { anzahl += 80; await laden(); }) : ""]); };
  nachfuehren = async ({ ereignisse }) => {
    if (!ereignisse.some((e) => !wer || e.wer === wername(wer))) return;
    // Wer weiter unten liest, dem soll der Text nicht unter den Augen wegrutschen.
    if (scrollY > 260) hinweis("Es gibt neue Einträge.", "Nach oben", async () => { hinweis(); scrollTo({ top: 0, behavior: bewegt() ? "smooth" : "auto" }); await laden(); });
    else await laden();
  };
  const [, { tage }] = await Promise.all([ueberblick(), rufen("tage")]);
  for (const t of tage) for (const [w, n] of Object.entries(t.je)) je[w] = (je[w] || 0) + n;
  const wahl = el("select", { class: "feld", style: "width:auto", "aria-label": "Von wem?", onchange: () => gehe(wahl.value ? `#/blog/${encodeURIComponent(wahl.value)}` : "#/blog") },
    el("option", { value: "" }, "Von allen"), Object.entries(je).sort((a, b) => b[1] - a[1]).map(([w, n]) => el("option", { value: w, selected: w === wer }, `${w === "Besitzer" ? "Von dir" : `Von ${w}`} (${n})`)));
  await laden();
  return [titelzeile("Blog", "Alles, was du und deine KIs hier eintragen, der Reihe nach. Jeden Schritt kannst du zurücknehmen, auch das Zurücknehmen.",
    el("div", { class: "knopfreihe" }, wahl, wer && wer !== "Besitzer" && je[wer] && knopf(`Alles von ${wer} zurücknehmen`, () => zuruecknehmen({ wer }, `Alles von ${wer} zurücknehmen?`)))), ort];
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
  nachfuehren = ({ ereignisse }) => { if (ereignisse.some((e) => e.wer !== "Du")) hinweis("Bei deinen Notizen hat sich etwas geändert.", "Anzeigen", zeigen); };
  const [, karte] = await Promise.all([ueberblick(), rufen("karte")]);
  const daten = art === "suche" ? rufen("suchen", { frage: wert }) : rufen("liste", art === "archiv" ? { wahl: "archiv" } : art === "thema" ? { thema: wert } : art === "art" ? (wert === "haus" ? { wahl: "haus" } : { art: wert }) : {});
  const { notizen: gefunden } = await daten;
  const titel = { suche: `Suche nach „${wert}“`, art: ARTEN[wert], thema: `Thema: ${gross(wert || "")}`, archiv: "Archiv" }[art] || "Alle Notizen";
  const text = { archiv: "Abgelaufen, ersetzt oder lange nicht gebraucht. Kurzzeitnotizen werden hier nach einiger Zeit gelöscht, Langzeit nie von allein.",
    art: wert === "haus" ? "Kommt automatisch aus Home Assistant und wird stündlich abgeglichen." : "" }[art];
  let liste;
  if (!gefunden.length) liste = el("p", { class: "leer" }, art === "suche" ? "Dazu steht hier nichts. Versuch ein anderes Wort, oder trag es selbst ein." : "Hier ist noch nichts.");
  else if (art === "suche") { const gut = gefunden.filter((n) => n.passt), rest = gefunden.filter((n) => !n.passt).slice(0, gut.length ? 6 : 12);
    liste = [gut.length ? el("ul", { class: "treffer" }, gut.map(zeile)) : el("p", { class: "leer" }, "Genau dazu steht hier nichts."), rest.length ? el("section", { class: "aehnlich" }, el("h2", {}, gut.length ? "Vielleicht auch" : "Vielleicht hilft das weiter"), el("ul", { class: "treffer" }, rest.map(zeile))) : null]; }
  else if (art === "archiv") liste = el("ul", { class: "treffer" }, gefunden.map(zeile));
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

const dazu = (n) => (n.nicht_gesagt.length ? el("p", { class: "dazu" }, el("strong", {}, "Das kam von der KI dazu: "), n.nicht_gesagt.join(", ")) : null);

async function notiz(pfad, ansicht = "lesen") {
  nachfuehren = ({ ereignisse }) => { const e = ansicht !== "bearbeiten" && ereignisse.find((x) => x.pfad === pfad && x.wer !== "Du");
    if (e) hinweis(`${e.wer} hat diese Notiz gerade geändert.`, "Neu laden", () => zeichnen(() => notiz(pfad, ansicht))); };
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
      n.vertraulich ? tat("Nicht mehr verbergen", "vertraulich", { ja: false }, "Wieder für alle KIs sichtbar.") : n.fuer_technik && tat("Vor fremden KIs verbergen", "vertraulich", { ja: true }, "Verborgen. Claude und ChatGPT sehen sie weiter."),
      tat("Ins Archiv", "archivieren", {}, "Ins Archiv gelegt.", "", "#/notizen")];
  const zeilen = [["Art", ART_EINZELN[n.art] || n.art],
    ["Eingetragen von", haus ? "Home Assistant, automatisch" : `${wername(n.wer) === "Du" ? "dir" : n.wer}${n.projekt ? `, Projekt ${n.projekt}` : ""}`],
    !haus && ["Quelle", mitLinks(n.quelle || "nicht angegeben", new Map(), new Set())], ["Stand", schoen(n.stand)],
    n.sicherheit === "vermutung" && ["Wie sicher?", "Nur eine Vermutung"], n.zustand.startsWith("veraltet") && ["Achtung", "Könnte veraltet sein. Bitte kurz prüfen."], archiviert && ["Im Archiv, weil", n.archiv_grund],
    n.ablauf && ["Gilt bis", schoen(n.ablauf)],
    !haus && !eingang && ["Bleibt", n.verfaellt ? `${archiviert ? "im Archiv bis" : n.art === "termin" ? "bis" : "bis"} ${schoen(n.verfaellt)}${n.art === "termin" ? "" : ", länger, wenn es jemand öffnet"}` : `für immer${n.langzeit_grund ? `. ${gross(n.langzeit_grund)}` : ""}`],
    n.vertraulich && ["Verborgen", "KIs, die nur Ausgewähltes sehen, finden diese Notiz nicht."],
    n.nutzung.anzahl > 0 && ["Geöffnet", n.nutzung.anzahl === 1 ? "einmal" : `${n.nutzung.anzahl} Mal`]].filter(Boolean);
  const verweis = (titel, liste) => (liste.length ? el("section", {}, el("h3", {}, titel), el("ul", {}, liste.map((v) => el("li", {}, el("a", { href: wegZu(v.pfad) }, v.titel))))) : null);
  const zusatz = el("div");
  return [el("article", { class: "artikel" }, kopf,
    el("div", { class: "text" }, n.warnung && el("p", { class: "fall warnung" }, n.warnung), n.kurz && !n.inhalt.replace(/\s+/g, " ").startsWith(n.kurz.slice(0, 60)) ? el("p", { class: "auftakt" }, n.kurz) : null, setzen(n.inhalt, n.links),
      dazu(n), n.nicht_gesagt.length && !archiviert && !eingang ? el("div", { class: "knopfreihe" }, tat("Stimmt", "bestaetigen", {}, "Gut, bleibt so stehen.", "du"), knopf("Stimmt nicht, ändern", () => neu("bearbeiten"))) : null,
      bildteil(n, haus || archiviert || eingang, neu),
      haus && el("p", {}, knopf("Eigene Notiz dazu schreiben", () => zusatz.replaceChildren(el("div", { class: "himmel", style: "margin:1rem 0 0" }, merkfeld((neue) => { gehe(wegZu(neue.pfad)); }, [n.pfad]))))), zusatz,
      el("div", { class: "verweise" }, verweis("Gehört zusammen", n.verwandt), verweis("Wird erwähnt in", n.erwaehnt),
        n.schlagworte.length ? el("section", {}, el("h3", {}, "Themen"), el("div", { class: "marken" }, n.schlagworte.map((s) => el("a", { href: wegThema(s) }, gross(s))))) : null)),
    el("aside", { class: "steckbrief", "aria-label": "Angaben zur Notiz" }, el("dl", {}, zeilen.map(([a, b]) => el("div", {}, el("dt", {}, a), el("dd", {}, b)))), knoepfe.filter(Boolean).length ? el("div", { class: "knopfreihe" }, knoepfe) : null))];
}

function bearbeiten(n, zurueck) {
  const tag = el("input", { class: "feld", type: "date", name: "ablauf", wert: n.ablauf }), tagfeld = el("div", { hidden: n.art !== "termin" }, el("label", { class: "zeile" }, "Gilt bis", tag));
  const art = el("select", { class: "feld", name: "art", id: "b-art", onchange: () => { tagfeld.hidden = art.value !== "termin"; } }, Object.entries(ART_EINZELN).filter(([k]) => k !== "haus").map(([k, v]) => el("option", { value: k, selected: k === n.art }, v)));
  const titel = el("input", { class: "feld", id: "b-titel", wert: n.titel, maxlength: 120, required: true }), text = el("textarea", { class: "feld", id: "b-text", rows: Math.min(24, 6 + n.inhalt.split("\n").length), wert: n.inhalt.trim(), required: true });
  // Die Kurzfassung lesen die KIs zuerst. Steckt sie nicht ohnehin im Text, muss sie sich auch ändern lassen.
  const kurz = n.kurz && !n.inhalt.replace(/\s+/g, " ").includes(n.kurz) ? el("input", { class: "feld", id: "b-kurz", wert: n.kurz, maxlength: 300, required: true }) : null;
  return el("form", { class: "formular", onsubmit: (e) => { e.preventDefault(); beschaeftigt(e.submitter, async () => {
    const neu = await aendern("aendern", { pfad: n.pfad, version: n.version, inhalt: text.value, titel: titel.value, kurz: kurz?.value, art: art.value, ablauf: art.value === "termin" ? tag.value : null }, "Gespeichert.");
    if (neu.pfad !== n.pfad) gehe(wegZu(neu.pfad)); else await zurueck(); }); } },
    el("div", { class: "nebeneinander" }, el("div", {}, el("label", { class: "zeile", for: "b-titel" }, "Titel"), titel), el("div", {}, el("label", { class: "zeile", for: "b-art" }, "Art"), art)), tagfeld,
    dazu(n), kurz && el("div", {}, el("label", { class: "zeile", for: "b-kurz" }, "In einem Satz (das lesen die KIs zuerst)"), kurz),
    el("div", {}, el("label", { class: "zeile", for: "b-text" }, "Text"), text), el("p", { class: "klein" }, "Die alte Fassung bleibt im Verlauf. Namen anderer Notizen werden beim Lesen von selbst zu Links."),
    el("div", { class: "knopfreihe" }, el("button", { class: "knopf du" }, "Speichern"), knopf("Abbrechen", zurueck)));
}

/* --- Zu klären ----------------------------------------------------------------------------------- */

async function klaeren() {
  let davor = null;
  nachfuehren = () => { if (davor !== null && davor !== zuKlaeren()) hinweis("Hier hat sich etwas geändert.", "Anzeigen", zeigen); };
  const [{ luecken }] = await Promise.all([rufen("luecken"), ueberblick()]);
  davor = zuKlaeren();
  const luecke = (l) => { const platz = el("div"), fertig = async () => { await rufen("luecke_weg", { frage: l.frage }); await zeigen(); };
    return el("article", { class: "fall" }, el("h3", {}, `„${l.frage}“`), el("p", { class: "klein" }, `${l.wer} hat ${seitZeit(l.zeit)} danach gesucht${l.projekt ? `, Projekt ${l.projekt}` : ""}`),
      el("div", { class: "knopfreihe" }, knopf("Antwort eintragen", () => { platz.replaceChildren(el("div", { class: "himmel", style: "margin:1rem 0 0" }, merkfeld(fertig, null, l.frage))); platz.querySelector("textarea").focus(); }), knopf("Nicht wichtig", fertig)), platz); };
  const erledigen = (aktion, n, daten, meldung) => async () => { await aendern(aktion, { pfad: n.pfad, ...daten }, meldung); await zeigen(); };
  const fall = (n, ...knoepfe) => el("article", { class: "fall" }, el("h3", {}, el("a", { href: wegZu(n.pfad) }, n.titel)), el("p", {}, n.kurz), n.warnung && el("p", { class: "warnung" }, n.warnung),
    n.ersetzt?.length ? el("p", { class: "warnung" }, "Beim Freigeben wandert ins Archiv: ", n.ersetzt.map((x, i) => [i ? ", " : "", el("a", { href: wegZu(x.pfad) }, x.titel)])) : null,
    el("p", { class: "klein" }, `Von ${wername(n.wer) === "Du" ? "dir" : n.wer}${n.projekt ? `, Projekt ${n.projekt}` : ""}, Stand ${schoen(n.stand)}`), el("div", { class: "knopfreihe" }, knoepfe));
  const archivieren = (n) => async () => { const ganz = await rufen("notiz", { pfad: n.pfad }); await erledigen("archivieren", n, { version: ganz.version }, "Ins Archiv gelegt.")(); };
  const loeschen = (n) => knopf("Löschen", async () => { if (await fragen("Notiz löschen?", `„${n.titel}“ verschwindet ganz, auch was daran stimmt. Über den Blog kannst du das zurücknehmen.`, "Löschen", "weg")) await erledigen("loeschen", n, {}, "Gelöscht.")(); }, "weg");
  const teile = [
    ["Wartet auf deine Freigabe", "Diese Einträge sieht noch keine KI.", stand.eingang.map((n) => fall(n, knopf("Freigeben", erledigen("uebernehmen", n, {}, "Freigegeben."), "du"), knopf("Ablehnen", erledigen("ablehnen", n, {}, "Abgelehnt."))))],
    ["Hast du das gesagt?", "Hier hat eine KI etwas dazugeschrieben, das du ihr so nicht gesagt hast. Vielleicht stimmt es, vielleicht hat sie geraten.", stand.dazu.map((n) => el("article", { class: "fall" }, el("h3", {}, el("a", { href: wegZu(n.pfad) }, n.titel)), dazu(n), el("p", { class: "klein" }, `Im Eintrag steht: ${n.kurz}`),
      el("div", { class: "knopfreihe" }, knopf("Stimmt", erledigen("bestaetigen", n, {}, "Gut, bleibt so stehen."), "du"), el("a", { class: "knopf", href: `${wegZu(n.pfad)}/bearbeiten` }, "Stimmt nicht, ändern"), loeschen(n))))],
    ["Stimmt das noch?", "Länger nicht aktualisiert, könnte veraltet sein.", stand.faellig.map((n) => fall(n, knopf("Stimmt noch", erledigen("bestaetigen", n, {}, "Als aktuell bestätigt."), "du"), el("a", { class: "knopf", href: wegZu(n.pfad) }, "Ansehen"), knopf("Ins Archiv", archivieren(n)), loeschen(n)))],
    ["Kann das weg?", "Langzeitnotizen, die seit Jahren niemand geöffnet hat. Von allein wird hier nichts gelöscht.", stand.nachfragen.map((n) => fall(n, knopf("Behalten", erledigen("behalten", n, { dauerhaft: true }, "Bleibt."), "du"),
      n.zustand === "archiviert" ? null : knopf("Ins Archiv", archivieren(n)), loeschen(n)))],
    ["Das wusste BobNet nicht", "Danach haben deine KIs vergeblich gesucht. Findet eine von ihnen die Antwort heraus und trägt sie ein, verschwindet die Frage hier von selbst. Kennst du die Antwort, trag sie gleich hier ein.", luecken.map(luecke)],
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
      el("div", {}, el("strong", {}, k.name), el("p", {}, k.gesperrt ? "Gesperrt, kommt nicht hinein." : `${gross(RECHTE[k.rolle])}, ${BEREICHE[k.bereich]}.`), el("p", { class: "klein" }, `Zuletzt hier: ${seitZeit(k.zuletzt)}`,
        d.spuren[k.name] ? [", ", el("a", { href: `#/blog/${encodeURIComponent(k.name)}` }, viele(d.spuren[k.name], "Änderung", "Änderungen"))] : ""),
        !k.gesperrt && k.bereich === "technik" && !d.gruppen.some((g) => g.frei) && el("p", { class: "achtung" }, `${k.name} findet noch nichts. `, textknopf("Auswählen, was sie sehen darf", () => document.getElementById("auswahl").scrollIntoView({ behavior: "smooth" })))),
      el("button", { type: "button", class: "knopf", "aria-expanded": "false", onclick: (e) => { const teil = e.currentTarget.nextElementSibling; teil.hidden = !teil.hidden; e.currentTarget.setAttribute("aria-expanded", String(!teil.hidden)); } }, "Ändern"),
      el("div", { class: "knopfreihe rechte", hidden: true }, el("select", { class: "feld", style: "width:auto", "aria-label": `Was sieht ${k.name}?`, onchange: async (e) => { const bereich = e.target.value; if (bereich === "alles" && !(await fragen(`Soll ${k.name} alles sehen?`, "Auch deine Vorlieben, Termine, Entscheidungen und eigenen Einträge. Was eine KI liest, landet bei ihrem Anbieter.", "Alles zeigen"))) { e.target.value = k.bereich; return; } await nochmal("ki_bereich", { id: k.id, bereich }, "Geändert.")().catch((f) => melden(f.message, null, true)); } }, Object.entries(BEREICHE).map(([r, t]) => el("option", { value: r, selected: r === k.bereich }, t))),
        el("select", { class: "feld", style: "width:auto", "aria-label": `Was darf ${k.name}?`, onchange: (e) => nochmal("ki_recht", { id: k.id, rolle: e.target.value }, "Geändert.")().catch((f) => melden(f.message, null, true)) }, Object.entries(RECHTE).map(([r, t]) => el("option", { value: r, selected: r === k.rolle }, t))),
        knopf(k.gesperrt ? "Entsperren" : "Sperren", nochmal("ki_sperren", { id: k.id, gesperrt: !k.gesperrt }, k.gesperrt ? `${k.name} darf wieder hinein.` : `${k.name} ist ausgesperrt.`)),
        knopf("Entfernen", async () => { if (await fragen(`${k.name} entfernen?`, "Die KI muss sich danach neu verbinden. Ihre Notizen bleiben erhalten.", "Entfernen", "weg")) await nochmal("ki_entfernen", { id: k.id }, "Entfernt.")(); }, "weg")))) : el("p", { class: "leer" }, "Noch ist keine KI verbunden.")),
    erreichbar(d), regeltreue(d),
    d.nur_nachgesehen.length ? el("section", { class: "abschnitt" }, el("h2", {}, "Nachgesehen, aber nichts eingetragen"),
      el("p", { style: "margin-bottom:.6rem;max-width:66ch" }, "Das ist oft richtig so, zum Beispiel wenn du nur etwas wissen wolltest. Fehlt dir etwas, sag der KI in dem Gespräch: „Trag das in BobNet ein.“"),
      el("ul", { class: "projekte" }, d.nur_nachgesehen.map((g) => el("li", {}, el("p", {}, el("strong", {}, g.wer), g.projekt ? ` bei „${g.projekt}“` : ""),
        el("p", { class: "klein" }, gross(seitZeit(g.zeit)), g.gesucht.length ? `, gesucht: ${g.gesucht.map((t) => `„${t.length > 70 ? `${t.slice(0, 70)} …` : t}“`).join(" und ")}` : "",
          g.abgewiesen ? ". Ein Eintrag wurde versucht, aber nicht angenommen." : ""))))) : null,
    el("div", { class: "zweispaltig" }, el("div", {}, el("section", { class: "abschnitt" }, el("h2", {}, "KI verbinden"), kopplung(d)), auswahl(d)),
      el("section", { class: "abschnitt" }, el("h2", {}, "Wurde jemand abgewiesen?"), fremde.length ? el("ul", { class: "projekte" }, fremde.slice(0, 12).map((p, i) => el("li", {}, el("p", {}, p.wer), p.wer.startsWith("Fremder Dienst (") && fremde.findIndex((q) => q.wer === p.wer) === i && el("p", { class: "klein" }, "Nur wenn du ihn gerade selbst verbinden wolltest: Trag die Adressen aus der Klammer in den Einstellungen der App bei „Erlaubte Dienste“ ein und starte BobNet neu. Sonst ist alles richtig so."), el("p", { class: "klein" }, `${p.ergebnis.replace("abgewiesen: ", "")}, ${p.anzahl > 1 ? `${p.anzahl} Mal, ` : ""}${seitZeit(p.zeit)}`)))) : el("p", { class: "leer" }, "Bisher hat niemand Fremdes angeklopft."),
        d.eingestellt.length ? el("div", { style: "margin-top:2rem" }, el("h2", {}, "Zuletzt umgestellt oder zurückgesetzt"), el("ul", { class: "projekte" }, d.eingestellt.map((p) => el("li", {}, el("p", {}, p.ziel), el("p", { class: "klein" }, `${seitZeit(p.zeit)}, Konto: ${p.wer}`)))),
          el("p", { class: "klein" }, "Warst du das nicht, stell die Rechte hier wieder um und sperr die KI. Zurückgesetztes holst du im Blog wieder.")) : null,
        nebenbei && el("p", { class: "klein" }, `Über Home Assistant hat ${seitZeit(nebenbei.zeit)} ein Programm hier nachgesehen, zum Beispiel eine KI mit Zugriff auf deinen Server.`)))];
}

/** Kommt eine KI von außen gerade durch? BobNet prüft das alle paar Minuten auf demselben Weg wie sie. */
function erreichbar(d) {
  const a = d.aussen, tage = d.netz.anmeldung_bis ? Math.floor((new Date(d.netz.anmeldung_bis) - Date.now()) / 864e5) : null;
  if (d.netz.zustand === "aus" || !d.adresse) return null;
  const [gut, text] = !a.zeit || Date.now() / 1000 - a.zeit > 1200 || !a.gesamt ? [null, "Das ließ sich gerade nicht prüfen. Vielleicht fehlt das Internet, oder BobNet ist eben erst gestartet."]
    : a.gut === a.gesamt ? [true, "Ja, alles in Ordnung."]
    : a.gut ? [false, `Nur teilweise. Tailscale hat für dein BobNet ${a.gesamt} Eingänge, und ${a.gut} davon ${a.gut === 1 ? "antwortet" : "antworten"} gerade. Meldet eine KI einen Fehler, hilft meist ein zweiter Versuch. Das liegt sehr wahrscheinlich bei Tailscale und gibt sich in der Regel von selbst.`]
    : [false, "Nein, gerade kommt von außen nichts an. BobNet versucht selbst, die Verbindung wiederherzustellen."];
  return el("section", { class: "abschnitt" }, el("h2", {}, "Kommen deine KIs von außen durch?"), el("p", { class: gut === false ? "achtung" : null, style: "max-width:66ch" }, text),
    gut !== null && el("p", { class: "klein", style: "margin-top:.4rem" }, `Zuletzt geprüft ${seitZeit(a.zeit)}.`),
    tage !== null && tage < 30 && el("p", { class: "achtung", style: "max-width:66ch" }, tage < 0 ? "Die Anmeldung bei Tailscale ist abgelaufen. " : `Die Anmeldung bei Tailscale läuft in ${viele(tage, "Tag", "Tagen")} ab. `, "Ohne sie kommen deine KIs nicht mehr durch. ",
      el("a", { href: "https://login.tailscale.com/admin/machines", target: "_blank", rel: "noopener noreferrer" }, "Bei Tailscale verlängern")));
}

/** Wer hält sich an die Regeln? Nur, was das Protokoll belegt. */
function regeltreue(d) {
  const reihen = d.kis.map((k) => [k, d.regeltreue[k.name]]).filter(([, r]) => r);
  if (!reihen.length) return null;
  const zeile = (gut, text) => el("li", { class: gut ? "gut" : "naja" }, text), von = (n, m) => (n === m ? `immer (${m} Mal)` : `${n} von ${m} Mal`);
  return el("section", { class: "abschnitt" }, el("h2", {}, "Halten sie sich an die Regeln?"),
    el("div", { class: "treue" }, reihen.map(([k, r]) => el("div", {}, el("h3", {}, k.name), el("ul", {},
      r.eintraege ? zeile(r.mit_regeln === r.eintraege, `Regeln vor dem Eintragen gelesen: ${von(r.mit_regeln, r.eintraege)}`) : null,
      r.neue ? zeile(r.mit_suche === r.neue, `Vor neuen Notizen gesucht: ${von(r.mit_suche, r.neue)}`) : null,
      r.verboten ? zeile(false, `Text abgelehnt, weil er nach einem Passwort oder einem Befehl an KIs aussah: ${viele(r.verboten, "Mal", "Mal")}`) : null,
      el("li", {}, r.nur_nachgesehen === r.gespraeche ? `${viele(r.gespraeche, "Gespräch", "Gespräche")}, bisher nur nachgesehen` : `${viele(r.gespraeche, "Gespräch", "Gespräche")}, in ${r.gespraeche - r.nur_nachgesehen} davon etwas eingetragen`))))),
    el("p", { class: "klein", style: "margin-top:.8rem;max-width:70ch" }, "Die letzten sieben Tage. Lässt eine KI einen Schritt aus, nimmt BobNet den Eintrag erst an, wenn sie ihn nachholt. Ob sie dir etwas verschweigt oder BobNet ganz vergisst, kann BobNet nicht sehen."));
}

/** Was KIs mit „sieht nur Ausgewähltes“ finden. Anfangs nichts. */
function auswahl(d) {
  const namen = { "haus:raeume": "Dein Haus: Räume und Geräte", "haus:ablaeufe": "Dein Haus: Automationen, Skripte und Apps" }, summe = el("p", { style: "margin-top:.8rem;font-weight:650" });
  const zaehlen = () => { const n = d.gruppen.filter((g) => g.frei).reduce((s, g) => s + g.anzahl, 0); summe.textContent = n ? `Fremde KIs sehen ${viele(n, "Notiz", "Notizen")}.` : "Noch nichts ausgewählt, fremde KIs sehen keine Notiz von dir."; };
  zaehlen();
  return el("section", { class: "abschnitt", id: "auswahl" }, el("h2", {}, "Auswahl für fremde KIs"), el("p", { style: "margin-bottom:.6rem;max-width:66ch" }, "Hak an, was KIs mit „sieht nur Ausgewähltes“ lesen dürfen. Was sie lesen, landet bei ihrem Anbieter. Vorlieben, Projekte, Termine, Entscheidungen und deine eigenen Einträge sind hier nie dabei."),
    el("div", { class: "auswahl" }, d.gruppen.map((g) => { const feld = el("input", { type: "checkbox", checked: g.frei, onchange: async () => { try { await rufen("freigeben", { gruppe: g.id, ja: feld.checked }); g.frei = feld.checked; zaehlen(); } catch (f) { feld.checked = g.frei; melden(f.message, null, true); } } });
      return el("label", { class: "haken" }, feld, el("span", {}, namen[g.id] || g.id, " ", el("span", { class: "klein" }, g.anzahl))); })), summe);
}

function kopplung(d) {
  const ausgabe = el("div"), rolle = (id) => el("select", { class: "feld", id, style: "width:auto;margin:.4rem .6rem .4rem 0" }, Object.entries(RECHTE).map(([r, t]) => el("option", { value: r, selected: r === "schreiben" }, t)));
  const kopieren = (text) => textknopf("Kopieren", async () => { try { await navigator.clipboard.writeText(text); melden("Kopiert."); } catch { melden("Kopieren ging nicht. Markiere den Text und kopiere ihn von Hand.", null, true); } });
  const netz = { aus: ["Damit Claude und ChatGPT dich von außen erreichen, schalte in den Einstellungen dieser App „Fernzugriff“ ein und starte sie neu."], startet: ["Der Fernzugriff startet gerade. Lade die Seite in einer Minute neu."],
    anmelden: ["Der Fernzugriff braucht einmal deine Zustimmung bei Tailscale.", "Bei Tailscale zustimmen"], freigabe: ["Tailscale möchte die Freigabe nach außen (Funnel) einmal bestätigt haben.", "Freigabe bestätigen"] }[d.netz.zustand];
  const sicht = el("select", { class: "feld", style: "width:auto;margin:.4rem .6rem .4rem 0", "aria-label": "Was sieht sie?" }, Object.entries(BEREICHE).map(([r, t]) => el("option", { value: r, selected: r === "technik" }, t)));
  const wahl3 = rolle("r-andere"), andere = el("input", { type: "checkbox", id: "andere", onchange: () => { fremd.hidden = !andere.checked; eigen.hidden = andere.checked; } });
  wahl3.value = "lesen";
  const fremd = el("div", { hidden: true }, wahl3, sicht, el("p", { class: "klein" }, "Was sie sehen soll, hakst du unten bei „Auswahl für fremde KIs“ an."));
  const wahl = rolle("r-code"), eigen = el("span", {}, wahl), wahl2 = rolle("r-schluessel"), name = el("input", { class: "feld", placeholder: "Name, zum Beispiel Claude am PC", "aria-label": "Name des Programms", style: "max-width:20rem" });
  return el("div", { class: "kopplung" },
    d.adresse ? el("ol", {}, el("li", {}, el("p", {}, "Trag diese Adresse in der KI als eigenen Connector ein:"), el("span", { class: "adresse" }, `${d.adresse}/mcp`), kopieren(`${d.adresse}/mcp`)),
      el("li", {}, el("p", {}, "Hol dir hier einen Code. Er gilt zehn Minuten und genau einmal."),
        el("label", { class: "haken" }, andere, "Es ist eine andere KI, nicht Claude oder ChatGPT"), fremd, eigen,
        knopf("Code erzeugen", async () => { const c = await rufen("code", andere.checked ? { rolle: wahl3.value, bereich: sicht.value, andere: true } : { rolle: wahl.value }); ausgabe.replaceChildren(el("p", { class: "code" }, c.code)); }, "du"), ausgabe),
      el("li", {}, "Tipp den Code auf der Seite ein, die sich beim Verbinden öffnet.")) : [el("p", {}, netz?.[0]), d.netz.link && /^https:\/\/([\w-]+\.)*tailscale\.com\//.test(d.netz.link) && el("a", { class: "knopf du", href: d.netz.link, target: "_blank", rel: "noopener noreferrer", style: "margin-top:.8rem" }, netz?.[1] || "Öffnen")],
    el("details", { style: "margin-top:1.25rem" }, el("summary", {}, "Programm im Heimnetz verbinden"), el("p", { class: "klein" }, `Zum Beispiel Claude Code. Adresse: http://DEIN-HOME-ASSISTANT:${d.port}/mcp`),
      el("div", { class: "knopfreihe", style: "margin-top:.7rem" }, name, wahl2, knopf("Schlüssel erzeugen", async () => { const s = await rufen("schluessel", { name: name.value || "Programm im Heimnetz", rolle: wahl2.value });
        schluesselort.replaceChildren(el("p", {}, "Dieser Schlüssel wird nur jetzt gezeigt:"), el("span", { class: "adresse" }, s.schluessel), kopieren(s.schluessel)); })), schluesselort_()));
}
let schluesselort;
const schluesselort_ = () => (schluesselort = el("div"));

/* --- Auswertung ------------------------------------------------------------------------------------ */

const tabelle = (kopf, zeilen, zahlen = true) => el("div", { class: "tabelle" }, el("table", {}, el("thead", {}, el("tr", {}, kopf.map((k, i) => el("th", { class: i && zahlen ? "z" : null }, k)))), el("tbody", {}, zeilen.map((z) => el("tr", {}, z.map((w, i) => el("td", { class: i && zahlen ? "z" : null }, w)))))));

let zeitraum = 168;
async function auswertung() {
  const [s] = await Promise.all([rufen("statistik", { stunden: zeitraum, letzte: 100 }), ueberblick()]);
  const heute = s.taeglich.at(-1), wert = (gross, klein) => el("div", { class: "wert" }, el("strong", {}, gross), el("span", {}, klein)), zahl = (n) => (n ?? 0).toLocaleString("de-DE");
  const tokens = s.tokens_geschaetzt.an_die_kis + s.tokens_geschaetzt.von_den_kis;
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
    s.regeln_ausgelassen.length ? haeufig("Regeln übersprungen, BobNet hat aufgepasst", s.regeln_ausgelassen.map((x) => [`${x.wer}${x.projekt === "ohne Angabe" ? "" : `, ${x.projekt}`}: ${x.was}`, x.anzahl]), "") : null,
    el("div", { class: "zweispaltig" }, haeufig("Abgelehnt, und warum", s.ablehnungen.map((x) => [x.grund.replace(/^[^:]*: /, ""), x.anzahl]), "Es wurde nichts abgelehnt."), haeufig("Fehler", s.fehler.map((x) => [`${x.zeit}, ${x.werkzeug}: ${x.grund}`, 1]), "Keine Fehler.")),
    el("section", { class: "abschnitt" }, el("h2", {}, "Systemlast"), el("p", { style: "margin-bottom:.8rem" }, "Wie stark der Rechner ausgelastet ist und wie viel Platz BobNet braucht, steht auf einer eigenen Seite."), el("a", { class: "knopf", href: "#/systemlast" }, "Systemlast ansehen")),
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

/* --- Systemlast ------------------------------------------------------------------------------------- */

/** Rechnet mit 1024, damit hier dieselben Zahlen stehen wie in Home Assistant. */
const groesse = (b) => { if (b === null || b === undefined) return "–"; const [teil, einheit] = b >= 1024 ** 3 ? [1024 ** 3, "GB"] : b >= 1024 ** 2 ? [1024 ** 2, "MB"] : [1024, "KB"], w = Math.max(b ? 1 : 0, b / teil); return `${w.toLocaleString("de-DE", { maximumFractionDigits: einheit === "KB" || w >= 100 ? 0 : 1 })} ${einheit}`; };
const prozent = (w) => (w === null || w === undefined || Number.isNaN(w) ? "–" : w > 0 && w < 1 ? "unter 1 %" : `${Math.round(w)} %`);
const anteil = (teil, ganz) => (teil === null || teil === undefined || !ganz ? null : (teil / ganz) * 100);
const uhrzeit = (d) => `${d.getHours()}${d.getMinutes() ? `:${String(d.getMinutes()).padStart(2, "0")}` : ""} Uhr`;

/** Beschriftung der Zeitachse: Uhrzeiten, Wochentage, Tage oder Monate, je nachdem, wie viel Zeit zu sehen ist. */
function zeitmarken(von, bis) {
  const tage = (bis - von) / 86400, d = new Date(von * 1000), aus = [];
  if (tage > 100) { for (d.setDate(1), d.setHours(0, 0, 0, 0); d / 1000 < bis; d.setMonth(d.getMonth() + (tage > 200 ? 2 : 1))) aus.push([d / 1000, d.toLocaleDateString("de-DE", { month: "short" })]); return aus; }
  if (tage > 1.5) { const schritt = Math.ceil(tage / 7); for (d.setHours(12, 0, 0, 0); d / 1000 < bis; d.setDate(d.getDate() + schritt)) aus.push([d / 1000, tage > 8 ? d.toLocaleDateString("de-DE", { day: "numeric", month: "numeric" }) : d.toLocaleDateString("de-DE", { weekday: "short" })]); return aus; }
  const minuten = tage > 0.6 ? 360 : tage > 0.25 ? 180 : tage > 0.1 ? 60 : tage > 0.04 ? 30 : 15;
  for (d.setHours(0, 0, 0, 0); d / 1000 < bis; d.setMinutes(d.getMinutes() + minuten)) aus.push([d / 1000, d.getMinutes() ? `${d.getHours()}:${d.getMinutes()}` : `${d.getHours()} Uhr`]);
  return aus;
}

/** Eine Linie für den ganzen Rechner, eine für BobNet, beide in Prozent auf derselben Achse. „punkte“: [Zeit, Rechner, BobNet, Text zum Rechner, Text zu BobNet]. */
function lastlinien(name, punkte, schritt, breite) {
  const h = 132, links = 46, rechts = 7, von = punkte[0][0], bis = punkte.at(-1)[0], x = (t) => links + ((t - von) / Math.max(bis - von, 1)) * (breite - links - rechts), y = (w) => h - (Math.min(w, 100) / 100) * (h - 8);
  const wege = (i) => { const stuecke = [[]]; punkte.forEach((p, n) => { if (n && p[0] - punkte[n - 1][0] > schritt * 2.5 + 60 && stuecke.at(-1).length) stuecke.push([]); if (p[i] !== null) stuecke.at(-1).push(`${x(p[0]).toFixed(1)} ${y(p[i]).toFixed(1)}`); else if (stuecke.at(-1).length) stuecke.push([]); }); return stuecke.filter((s) => s.length > 1); };
  const farben = [null, "var(--rechner)", "var(--eigen)"], blase = el("div", { class: "hinweisblase", hidden: true }), lot = sv("g", { class: "lot", visibility: "hidden" }), marken = zeitmarken(von, bis).filter(([t]) => x(t) >= links + 12 && x(t) <= breite - 18);
  let bei = punkte.length - 1;
  const zeig = (n) => { bei = Math.max(0, Math.min(punkte.length - 1, n)); const p = punkte[bei], d = new Date(p[0] * 1000), f = svg.clientWidth / breite;
    lot.replaceChildren(sv("line", { x1: x(p[0]), x2: x(p[0]), y1: 8, y2: h }), ...[1, 2].filter((i) => p[i] !== null).map((i) => sv("circle", { cx: x(p[0]), cy: y(p[i]), r: 4.5, fill: farben[i] }))); lot.setAttribute("visibility", "visible");
    blase.replaceChildren(el("span", {}, `${d.toLocaleDateString("de-DE", { weekday: "short", day: "numeric", month: "numeric" })}, ${uhrzeit(d)}`), ...[1, 2].filter((i) => p[i] !== null).map((i) => el("span", { class: "zeile" }, el("i", { style: `background:${farben[i]}` }), el("b", {}, p[i + 2]), i === 1 ? " Rechner" : " BobNet")));
    blase.hidden = false; blase.style.left = `${Math.max(0, Math.min(x(p[0]) * f - blase.offsetWidth / 2, svg.clientWidth - blase.offsetWidth))}px`; blase.style.top = `${-blase.offsetHeight + 4}px`; };
  const zu = () => { blase.hidden = true; lot.setAttribute("visibility", "hidden"); };
  const suchen = (e) => { const r = svg.getBoundingClientRect(), t = von + (((e.clientX - r.left) * (breite / r.width) - links) / (breite - links - rechts)) * (bis - von); zeig(punkte.reduce((b, p, n) => (Math.abs(p[0] - t) < Math.abs(punkte[b][0] - t) ? n : b), 0)); };
  const letzter = punkte.at(-1), svg = sv("svg", { viewBox: `0 0 ${breite} ${h + 24}`, tabindex: 0, role: "img", "aria-label": `${name}: Verlauf in Prozent, zuletzt ${letzter[3]}, BobNet ${letzter[4]}. Mit den Pfeiltasten gehst du durch die Zeit.`,
    onpointermove: suchen, onpointerdown: suchen, onpointerleave: zu, onfocus: () => { if (svg.matches(":focus-visible")) zeig(bei); }, onblur: zu,
    onkeydown: (e) => { const n = { ArrowLeft: bei - 1, ArrowRight: bei + 1, Home: 0, End: punkte.length - 1 }[e.key]; if (n !== undefined) { e.preventDefault(); zeig(n); } } },
    [0, 50, 100].map((w) => [sv("line", { x1: links, x2: breite, y1: y(w), y2: y(w), stroke: "var(--linie)" }), sv("text", { x: links - 8, y: y(w) + 4, "text-anchor": "end" }, `${w} %`)]),
    marken.map(([t, text]) => sv("text", { x: x(t), y: h + 19, "text-anchor": "middle" }, text)),
    wege(1).map((s) => sv("path", { d: `M${s[0].split(" ")[0]} ${h}L${s.join("L")}L${s.at(-1).split(" ")[0]} ${h}z`, fill: "var(--rechner)", "fill-opacity": 0.1 })),
    [1, 2].map((i) => [wege(i).map((s) => sv("path", { d: `M${s.join("L")}`, fill: "none", stroke: farben[i], "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" })), letzter[i] !== null && sv("circle", { cx: x(bis), cy: y(letzter[i]), r: 4, fill: farben[i], stroke: "var(--grund)", "stroke-width": 2 })]), lot);
  return el("div", { class: "diagramm last" }, svg, blase);
}

/** Der eine Satz, auf den es ankommt. */
function lage(j, zuletzt) {
  const platte = anteil(j.platte, j.platte + j.platte_frei), ram = anteil(j.ram, j.ram_gesamt), cpu = zuletzt.length ? zuletzt.reduce((s, w) => s + w, 0) / zuletzt.length : j.cpu;
  const eng = [platte >= 95 ? `Die Platte ist fast voll, nur noch ${groesse(j.platte_frei)} sind frei.` : platte >= 85 && `Auf der Platte wird es langsam eng, ${groesse(j.platte_frei)} sind noch frei.`,
    ram >= 92 && "Der Arbeitsspeicher ist fast voll. Dann werden Apps langsam oder stürzen ab.", cpu >= 85 && "Der Prozessor ist seit einer Weile stark ausgelastet."].filter(Boolean);
  return el("p", { class: eng.length ? "lage achtung" : "lage" }, eng.length ? eng.join(" ") : "Alles im grünen Bereich. Der Rechner hat noch reichlich Luft.");
}

let lastStunden = 24;
async function systemlast() {
  const [erst] = await Promise.all([rufen("systemlast", { stunden: lastStunden }), ueberblick()]);
  const eigenPlatte = (s) => Object.values(s.platz).reduce((a, b) => a + b, 0), kasten = el("div");
  let s = erst, zahlen = [];
  const teile = [
    { name: "Prozessor", rechner: (p) => p.cpu, bob: (p) => p.eigen_cpu, texte: (p) => [prozent(p.cpu) + (p.cpu_spitze > p.cpu + 5 ? ` (höchstens ${prozent(p.cpu_spitze)})` : ""), prozent(p.eigen_cpu)],
      satz: (j) => ["ausgelastet", `BobNet davon ${prozent(j.eigen_cpu)}`] },
    { name: "Arbeitsspeicher", rechner: (p) => anteil(p.ram, s.jetzt.ram_gesamt), bob: (p) => anteil(p.eigen_ram, s.jetzt.ram_gesamt), texte: (p) => [groesse(p.ram), groesse(p.eigen_ram)],
      satz: (j) => [`${groesse(j.ram)} von ${groesse(j.ram_gesamt)} belegt`, `BobNet davon ${groesse(j.eigen_ram)}`] },
    { name: "Speicherplatz", rechner: (p) => anteil(p.platte, s.jetzt.platte + s.jetzt.platte_frei), bob: () => null, texte: (p) => [groesse(p.platte), ""],
      satz: (j) => [`belegt, ${groesse(j.platte_frei)} sind frei`, `BobNet davon ${groesse(eigenPlatte(s))}`] }];
  const auffrischen = (j) => zahlen.forEach((z, i) => { const [a, b] = teile[i].satz(j); z.gross.textContent = prozent(teile[i].rechner(j)); z.klein.textContent = a; z.bob.textContent = b; });
  const malen = () => {
    const spalten = matchMedia("(max-width:60rem)").matches ? 1 : 3, platz = inhalt.clientWidth - 2 * parseFloat(getComputedStyle(inhalt).paddingLeft), breite = Math.max(240, (platz - (spalten - 1) * 40) / spalten), punkte = s.punkte.map((p) => ({ ...p, zeit: Math.min(p.zeit + s.schritt / 2, s.jetzt.zeit) }));
    const schluessel = (f) => sv("svg", { viewBox: "0 0 16 12", "aria-hidden": "true" }, sv("line", { x1: 1, x2: 15, y1: 6, y2: 6, stroke: f, "stroke-width": 3, "stroke-linecap": "round" }));
    zahlen = teile.map(() => ({ gross: el("strong"), klein: el("span"), bob: el("span", { class: "bob" }) }));
    auffrischen(s.jetzt);
    const kurz = s.punkte.length < 3, seit = s.punkte.length && s.punkte[0].zeit > Date.now() / 1000 - lastStunden * 3600 + s.schritt * 2 ? new Date(s.punkte[0].zeit * 1000) : null;
    kasten.replaceChildren(...[lage(s.jetzt, s.punkte.slice(-6).map((p) => p.cpu).filter((w) => w !== null)),
      el("div", { class: "legende hell" }, el("span", {}, schluessel("var(--rechner)"), "ganzer Rechner"), el("span", {}, schluessel("var(--eigen)"), "BobNet davon")),
      el("div", { class: "lasten" }, teile.map((t, i) => el("section", {}, el("h2", {}, t.name), el("div", { class: "wert" }, zahlen[i].gross, zahlen[i].klein, zahlen[i].bob), !kurz && lastlinien(t.name, punkte.map((p) => { const [a, b] = t.texte(p); return [p.zeit, t.rechner(p), t.bob(p), a, b]; }), s.schritt, breite)))),
      kurz ? el("p", { class: "klein" }, "BobNet misst ab jetzt mit. In einer Viertelstunde siehst du hier den Verlauf.") : seit && el("p", { class: "klein" }, `BobNet misst seit dem ${seit.toLocaleDateString("de-DE", { day: "numeric", month: "long" })}, ${uhrzeit(seit)}.`),
      !kurz && el("details", {}, el("summary", {}, "Alle Zahlen als Tabelle"), tabelle(["Wann", "Prozessor", "höchstens", "Arbeitsspeicher", "Speicherplatz", "BobNet: Prozessor", "BobNet: Arbeitsspeicher"], s.punkte.slice().reverse().map((p) => { const d = new Date(p.zeit * 1000); return [`${d.toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit" })}, ${uhrzeit(d)}`, prozent(p.cpu), prozent(p.cpu_spitze), groesse(p.ram), groesse(p.platte), prozent(p.eigen_cpu), groesse(p.eigen_ram)]; })))].filter(Boolean));
  };
  malen();
  // Die Zahlen laufen mit, solange die Seite offen und sichtbar ist, die Linien ziehen alle fünf Minuten nach.
  let runde = 0, fragt = false;
  const uhr = setInterval(async () => {
    if (!kasten.isConnected) return clearInterval(uhr);
    if (document.hidden || fragt) return;
    fragt = true; runde++;
    try {
      if (runde >= 60 && !kasten.querySelector("details[open],.diagramm:hover,svg:focus")) { runde = 0; s = await rufen("systemlast", { stunden: lastStunden }); malen(); } else auffrischen((await rufen("systemlast")).jetzt);
    } catch { /* Die nächste Runde versucht es wieder. Reißt die Verbindung ganz ab, sagt es das Live-Log. */ } finally { fragt = false; }
  }, 5000);
  const wofuer = { suchmodell: ["Suchmodell", "versteht, was gemeint ist, nicht nur das genaue Wort"], suchindex: ["Suchindex", "damit die Suche schnell ist"], verlauf: ["Verlauf", "damit sich alles zurücknehmen lässt"], notizen: ["Notizen", "das eigentliche Gedächtnis"], bilder: ["Bilder", "angehängte Fotos und Bildschirmfotos"] };
  return [titelzeile("Systemlast", "Wie viel dein Home-Assistant-Rechner zu tun hat und was BobNet davon braucht.", el("select", { class: "feld", style: "width:auto", "aria-label": "Zeitraum", onchange: (e) => { lastStunden = +e.target.value; zeigen(); } },
      [[24, "Letzte 24 Stunden"], [168, "Letzte 7 Tage"], [720, "Letzte 30 Tage"], [8760, "Letzte 12 Monate"]].map(([w, t]) => el("option", { value: w, selected: w === lastStunden }, t)))),
    kasten,
    el("section", { class: "abschnitt", style: "margin-top:2.25rem;max-width:44rem" }, el("h2", {}, "Was BobNet auf der Platte braucht"), el("ul", { class: "projekte belegt" }, Object.entries(wofuer).map(([k, [name, wozu]]) => el("li", {}, el("span", {}, el("strong", {}, name), el("span", { class: "klein" }, ` ${wozu}`)), el("span", {}, groesse(s.platz[k])))))),
    el("p", { class: "klein" }, "Gemessen wird einmal pro Minute, und die Werte bleiben auf deinem Gerät. Nach drei Tagen fasst BobNet sie je Stunde zusammen, nach gut einem Jahr verschwinden sie.")];
}

async function mehr() {
  const [{ punkte }, regeln] = await Promise.all([rufen("verlauf", { anzahl: 1 }), rufen("regeln"), ueberblick()]);
  const h = stand.haus, name = el("input", { class: "feld", placeholder: "Name, zum Beispiel: Vor dem Testbetrieb", "aria-label": "Name des Sicherungspunkts", style: "max-width:22rem" });
  const regel = (k, titel, text) => { const feld = el("textarea", { class: "feld", rows: 12, "aria-label": titel, wert: regeln[k] });
    return el("details", {}, el("summary", {}, titel), el("p", { class: "klein", style: "margin-bottom:.6rem" }, text), feld, el("p", { style: "margin-top:.7rem" }, knopf("Regeln speichern", async () => { await aendern("regeln_setzen", { name: k, text: feld.value }, "Regeln gespeichert."); }, "du"))); };
  return [titelzeile("Mehr"), el("section", { class: "abschnitt nurmobil" }, el("div", { class: "knopfreihe" }, el("a", { class: "knopf", href: "#/kis" }, "KIs"), el("a", { class: "knopf", href: "#/bilder" }, "Bilder"), el("a", { class: "knopf", href: "#/notizen/archiv" }, "Archiv"))),
    el("section", { class: "abschnitt" }, el("h2", {}, "Regeln für deine KIs"), el("p", { style: "margin-bottom:.5rem" }, "Jede KI liest sie, ändern kannst nur du. Einiges setzt BobNet selbst durch: Ohne die Regeln gelesen und gesucht zu haben, kann keine KI etwas eintragen. Quelle und Sicherheit sind Pflicht, Passwörter lehnt es ab, und endgültig löschen kann keine. An anderes erinnert es im passenden Moment, der Rest liegt bei der KI. ", el("a", { href: "#/kis" }, "Wer hält sich daran?")), regel("Regeln", "Die ganze Liste", "Liest jede KI einmal pro Gespräch."), regel("Kurzregeln", "Die Kurzfassung", "Für kleinere KIs, geht bei jeder Verbindung mit.")),
    el("section", { class: "abschnitt" }, el("h2", {}, "Auswertung und Systemlast"), el("p", { style: "margin-bottom:.8rem" }, "Wer BobNet nutzt und was gesucht und nicht gefunden wurde. Dazu, wie stark der Rechner ausgelastet ist und wie viel Platz alles braucht."), el("div", { class: "knopfreihe" }, el("a", { class: "knopf", href: "#/auswertung" }, "Auswertung ansehen"), el("a", { class: "knopf", href: "#/systemlast" }, "Systemlast ansehen"))),
    el("section", { class: "abschnitt" }, el("h2", {}, "Sicherung"), el("p", {}, "Sichert Home Assistant deine Apps, ist BobNet mit allem dabei: Notizen, Bilder und der ganze Verlauf. Der Verlauf merkt sich nur, was sich ändert, und bleibt deshalb klein."),
      el("p", { style: "margin-top:.5rem" }, "Einzelne Schritte, ganze Tage oder alles von einer KI nimmst du im ", el("a", { href: "#/blog" }, "Blog"), " zurück. Auch das Zurücknehmen steht im Verlauf und lässt sich zurücknehmen.")),
    el("section", { class: "abschnitt" }, el("h2", {}, "Sicherungspunkte"), el("p", { style: "margin-bottom:.8rem" }, "Ein Sicherungspunkt merkt sich den ganzen Speicher. Du kannst jederzeit dorthin zurück, und auch das lässt sich wieder zurücknehmen."),
      el("div", { class: "knopfreihe" }, name, knopf("Sicherungspunkt setzen", async () => { await rufen("punkt", { name: name.value }); melden("Sicherungspunkt gesetzt."); await zeigen(); }, "du")),
      punkte.length ? el("ul", { class: "projekte", style: "margin-top:.8rem" }, punkte.map((p) => el("li", { class: "knopfreihe", style: "justify-content:space-between" }, el("span", {}, el("strong", {}, p.name), el("span", { class: "klein" }, ` ${p.zeit} Uhr`)),
        knopf("Hierhin zurück", () => zuruecknehmen({ punkt: p.id }, `Zurück auf „${p.name}“?`))))) : null),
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

/* --- Mitlaufen ------------------------------------------------------------------------------------------
   Ist die Seite offen, hält sie eine Anfrage bei BobNet bereit, die erst beantwortet wird, wenn etwas passiert. Danach
   führt sie nur nach, was sich geändert hat. Jede Seite legt in „nachfuehren“ fest, was das bei ihr bedeutet. */

const pause = (ms) => new Promise((f) => setTimeout(f, ms));
const bewegt = () => !matchMedia("(prefers-reduced-motion:reduce)").matches;
let neueVersion = false;

function hinweis(text = "", knopftext = "", tun = null) {
  document.getElementById("neues").replaceChildren(text ? el("div", { class: "meldung" }, text, textknopf(knopftext, tun)) : "");
}

/** Tauscht eine Liste aus: Was schon dastand, bleibt samt Aufgeklapptem erhalten und rückt sanft nach. Neues obendrüber leuchtet kurz auf. */
function einreihen(ort, teile) {
  const nummern = (k) => [...k.querySelectorAll("[data-nr]")], fokus = ort.contains(document.activeElement) ? document.activeElement : null;
  const alt = new Map(nummern(ort).map((k) => [k.dataset.nr, k])), oben = new Map([...alt].map(([nr, k]) => [nr, k.hidden ? null : k.getBoundingClientRect().top]));
  const neu = document.createDocumentFragment();
  neu.append(...teile);
  for (const k of nummern(neu)) { const da = alt.get(k.dataset.nr); if (da) { da.hidden = k.hidden; k.replaceWith(da); } }
  ort.replaceChildren(neu);
  if (fokus?.isConnected) fokus.focus({ preventScroll: true });
  if (!alt.size) return;
  const jetzt = nummern(ort), erster = jetzt.findIndex((k) => alt.has(k.dataset.nr)), sanft = "cubic-bezier(.2,.7,.2,1)", licht = "var(--achtung)";
  jetzt.slice(0, erster < 0 ? undefined : erster).filter((k) => !k.hidden).reverse().forEach((k, i) => {
    const delay = Math.min(i, 6) * 140;
    k.animate([{ opacity: 0, transform: bewegt() ? "translateY(-.8rem)" : "none" }, { opacity: 1, transform: "none" }], { duration: 480, delay, easing: sanft, fill: "backwards" });
    const an = { backgroundColor: licht, boxShadow: `-.6rem 0 ${licht},.6rem 0 ${licht}` };
    k.animate([an, { ...an, offset: 0.55 }, { backgroundColor: "transparent", boxShadow: "-.6rem 0 transparent,.6rem 0 transparent" }], { duration: 5000, delay, easing: "ease-out" });
  });
  if (bewegt()) for (const k of jetzt) { const war = oben.get(k.dataset.nr), weg_ = war === undefined || war === null || k.hidden ? 0 : war - k.getBoundingClientRect().top;
    if (Math.abs(weg_) > 1) k.animate([{ transform: `translateY(${weg_}px)` }, { transform: "none" }], { duration: 480, easing: sanft }); }
}

/** Neue Sterne kommen außen dazu, die alten bleiben an ihrem Platz. Sonst spränge bei jedem Eintrag die halbe Karte. */
function fortschreiben(alt, neu) {
  const platz = new Map(alt.notizen.map((n, i) => [n[0], i])), ordnung = neu.notizen.map((n, i) => [platz.get(n[0]) ?? alt.notizen.length + i, i]).sort((a, b) => a[0] - b[0]);
  const wohin = new Map(ordnung.map(([, i], stelle) => [i, stelle]));
  return { ...neu, notizen: ordnung.map(([, i]) => neu.notizen[i]), linien: neu.linien.map(([a, b]) => [wohin.get(a), wohin.get(b)]) };
}

/** Liest oder ändert gerade jemand eine Notiz, leuchtet ihr Stern kurz auf. */
function blinken(bild, z) {
  const stern = z.pfad && bewegt() && bild.querySelector(`[data-pfad="${CSS.escape(z.pfad)}"]`), punkt = stern && stern.querySelector(".punkt");
  if (punkt) stern.prepend(sv("circle", { class: `ring einmal ${z.art}`, cx: punkt.getAttribute("cx"), cy: punkt.getAttribute("cy"), r: 4, onanimationend: (e) => e.target.remove() }));
}

async function mitgehen(alt, neu) {
  // Erst zu Ende bringen, was der Besitzer gerade angeklickt hat.
  while (arbeitet || gezeichnet !== zeichnung) await pause(150);
  const notizenNeu = alt.notizen !== neu.notizen, kannte = new Set(alt.log.map((z) => z.id));
  let ereignisse = [];
  if (notizenNeu) { const davor = new Set(stand?.ereignisse.map((e) => e.id)); await ueberblick(); zahlErneuern(); ereignisse = stand.ereignisse.filter((e) => !davor.has(e.id)); }
  if (gezeichnet === zeichnung) await nachfuehren?.({ zeilen: neu.log.filter((z) => !kannte.has(z.id)), notizenNeu, ereignisse });
}

async function mitlaufen() {
  for (let fehler = 0; ;) {
    while (document.hidden) await new Promise((f) => document.addEventListener("visibilitychange", f, { once: true }));
    const alt = strom, ab = new AbortController(), uhr = setTimeout(() => ab.abort(), 45000), versteckt = () => document.hidden && ab.abort(), anfang = Date.now();
    document.addEventListener("visibilitychange", versteckt);
    try {
      const neu = await rufen("neues", { marke: alt?.marke || "" }, ab.signal);
      document.body.classList.remove("ohne-verbindung");
      strom = neu;
      if (alt && alt.marke !== neu.marke) await mitgehen(alt, neu);
      else if (alt && Date.now() - anfang < 2000) await pause(3000);
      if (alt && alt.version !== neu.version) { neueVersion = true; hinweisVersion(); }
      fehler = 0;
      await pause(300);
    } catch {
      strom = alt;  // sonst ginge verloren, was gerade nicht ankam
      if (!document.hidden) { fehler++; if (fehler > 1) document.body.classList.add("ohne-verbindung"); await pause(Math.min(30, 2 ** fehler) * 1000); }
    } finally { clearTimeout(uhr); document.removeEventListener("visibilitychange", versteckt); }
  }
}
const hinweisVersion = () => hinweis("BobNet wurde aktualisiert.", "Seite neu laden", () => location.reload());

/* --- Wegweiser ----------------------------------------------------------------------------------------- */

async function ueberblick() { stand = await rufen("ueberblick"); return stand; }

async function zeichnen(seite) {
  const nr = ++zeichnung;
  nachfuehren = null;
  try {
    const teile = (await seite()).flat(3).filter(Boolean);
    if (nr !== zeichnung) return;
    rahmen(weg().split("/")[1]?.replace("notiz", "notizen").replace("notizenen", "notizen") || "start");
    inhalt.replaceChildren(...teile);
    gezeichnet = nr;
    if (neueVersion) hinweisVersion(); else hinweis();
  } catch (f) {
    if (nr !== zeichnung) return;
    rahmen("");
    gezeichnet = nr;
    nachfuehren = null;
    inhalt.replaceChildren(el("h1", {}, "Das hat nicht geklappt"), el("p", { class: "leer" }, f.message), knopf("Noch einmal versuchen", zeigen), " ", el("a", { class: "knopf", href: "#/start" }, "Zur Startseite"));
  }
}

const SEITEN = { start: () => start(), blog, bilder, notizen, notiz, klaeren, kis, auswertung, systemlast, mehr };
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
zeigen().finally(() => { if (!window.bobnetBeispiel) mitlaufen(); });
