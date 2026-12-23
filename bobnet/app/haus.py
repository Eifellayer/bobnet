"""Liest Räume, Geräte, Automationen, Dashboards und Apps aus Home Assistant und macht daraus kompakte Notizen.

Läuft als eigener Prozess und Benutzer. Nur er bekommt den Zugang zu Home Assistant, und er schickt nur die unten
aufgezählten Lesebefehle. Messwerte, Anwesenheit, Standorte, Bilder und Zugangsdaten lässt er weg.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import pruefung

ADRESSE = os.environ.get("KI_HAUS_ADRESSE", "ws://supervisor/core/websocket")
LESEBEFEHLE = frozenset({
    "config/floor_registry/list", "config/area_registry/list", "config/device_registry/list", "config/entity_registry/list",
    "config_entries/get", "manifest/list", "get_states", "automation/config", "script/config", "lovelace/dashboards/list", "lovelace/config",
})
NOTIZLAENGE = 6500

BEREICHE = {
    "light": "Licht", "switch": "Schalter", "cover": "Rollo/Tor", "climate": "Heizung/Klima", "lock": "Schloss", "media_player": "Medien",
    "vacuum": "Staubsauger", "camera": "Kamera", "fan": "Lüfter", "siren": "Sirene", "humidifier": "Luftbefeuchter", "valve": "Ventil",
    "sensor": "Messwerte", "binary_sensor": "Melder", "button": "Taster", "number": "Einstellwerte", "select": "Auswahl", "event": "Ereignisse",
    "remote": "Fernbedienung", "water_heater": "Warmwasser", "lawn_mower": "Mähroboter", "alarm_control_panel": "Alarm", "text": "Text",
    "time": "Uhrzeit", "date": "Datum", "todo": "Liste", "calendar": "Kalender", "weather": "Wetter", "image": "Bild",
}
HELFER = {
    "input_boolean": "Schalter", "input_number": "Zahlen", "input_text": "Texte", "input_select": "Auswahl", "input_datetime": "Zeitpunkte",
    "input_button": "Knöpfe", "counter": "Zähler", "timer": "Kurzzeitwecker", "schedule": "Zeitpläne",
}
# Anwesenheit und Standorte bleiben draußen, ebenso Einträge ohne Bezug zum Haus.
OHNE = {"person", "device_tracker", "zone", "sun", "update", "conversation", "tts", "stt", "tag", "ai_task", "notify", "geo_location",
        "automation", "script", "scene", *HELFER}
OHNE_DETAILS = {"mobile_app", "icloud", "life360", "owntracks"}


def sauber(text: Any, laenge: int = 120) -> str:
    """Namen kommen teils von fremden Geräten. Verstecktes, Geheimes und Anweisungen fliegen heraus."""
    t = " ".join(str(text or "").split())
    t = re.sub(r"`|<(?=[A-Za-z!/])", "", "".join(z for z in t if z.isprintable() and not pruefung.verstecktes(z)))
    t = t.replace("%%", "%")
    if pruefung.geheimnis(t):
        return "(entfernt: sah aus wie ein Geheimnis)"
    if pruefung.verdaechtig(t):
        return "(entfernt: klang wie eine Anweisung)"
    return t if len(t) <= laenge else t[: laenge - 1].rstrip() + "…"


class Haus:
    """Rechnet die Rohdaten in Notizen um. Ohne Netz, damit es sich prüfen lässt."""

    def __init__(self, roh: dict[str, Any]) -> None:
        self.roh = roh
        self.etagen = {e["floor_id"]: sauber(e["name"]) for e in roh.get("etagen", [])}
        self.raeume = {a["area_id"]: a for a in roh.get("raeume", [])}
        self.geraete = {g["id"]: g for g in roh.get("geraete", []) if not g.get("disabled_by")}
        self.eintraege = [e for e in roh.get("eintraege", []) if not e.get("disabled_by")]
        self.je_kennung = {e["entity_id"]: e for e in self.eintraege} | {e["id"]: e for e in self.eintraege if e.get("id")}
        self.aus = {z["entity_id"] for z in roh.get("zustaende", []) if z.get("ausgeschaltet")}
        self.namen = {z["entity_id"]: sauber(z.get("attributes", {}).get("friendly_name") or "", 80) for z in roh.get("zustaende", [])}
        self.dienste = {m["domain"]: sauber(m.get("name"), 50) for m in roh.get("manifeste", [])}
        self.notizen: list[dict[str, Any]] = []

    # --- Bausteine ----------------------------------------------------------------------------

    def _raum(self, e: dict[str, Any]) -> str | None:
        return e.get("area_id") or (self.geraete.get(e.get("device_id") or "") or {}).get("area_id")

    def _geraet(self, kennung: str) -> str:
        g = self.geraete.get(kennung) or {}
        return sauber(g.get("name_by_user") or g.get("name") or "unbekanntes Gerät", 80)

    def _ding(self, kennung: Any) -> str:
        eintrag = self.je_kennung.get(str(kennung))
        echt = eintrag["entity_id"] if eintrag else str(kennung)
        if not re.fullmatch(r"[a-z_]+\.[a-z0-9_]+", echt):
            return sauber(kennung, 60)
        name = self.namen.get(echt) or sauber((eintrag or {}).get("name") or (eintrag or {}).get("original_name"), 80)
        return f"{name} (`{echt}`)" if name else f"`{echt}`"

    def _dinge(self, werte: Any, hoechstens: int = 6) -> str:
        liste = werte if isinstance(werte, list) else [w for w in str(werte or "").split(",") if w.strip()]
        teile = [self._ding(str(w).strip()) for w in liste[:hoechstens]]
        return ", ".join(teile) + (f" und {len(liste) - hoechstens} weitere" if len(liste) > hoechstens else "")

    def _dienst(self, domaene: str) -> str:
        return self.dienste.get(domaene) or domaene

    def _ablegen(self, kennung: str, titel: str, kurz: str, zeilen: list[str], schlagworte: list[str], gehoert_zu: list[str] | None = None) -> None:
        """Teilt lange Listen auf mehrere Notizen auf, damit eine KI nie zu viel auf einmal lesen muss."""
        teile: list[list[str]] = [[]]
        for z in zeilen:
            if teile[-1] and sum(len(x) + 1 for x in teile[-1]) + len(z) > NOTIZLAENGE:
                teile.append([])
            teile[-1].append(z)
        for i, teil in enumerate(teile, 1):
            zusatz = f" (Teil {i})" if i > 1 else ""
            self.notizen.append({
                "id": kennung + (f":{i}" if i > 1 else ""), "titel": titel[:110] + zusatz, "kurz": (kurz + zusatz)[:300],
                "inhalt": "\n".join(teil).strip() or "Keine Einträge.", "schlagworte": schlagworte,
                "gehoert_zu": [*(gehoert_zu or []), *([kennung] if i > 1 else [])]})

    # --- Räume und Geräte -----------------------------------------------------------------------

    def _geraetezeile(self, kennung: str, eintraege: list[dict[str, Any]]) -> str:
        g = self.geraete[kennung]
        angaben = " ".join(dict.fromkeys(w for w in (sauber(g.get("manufacturer"), 40), sauber(g.get("model"), 60)) if w))
        weg = sorted({self._dienst(e["platform"]) for e in eintraege if e.get("platform")})
        klammer = "; ".join(t for t in (angaben, f"über {', '.join(weg[:3])}" if weg else "") if t)
        kopf = f"- **{self._geraet(kennung)}**" + (f" ({klammer})" if klammer else "")
        rest = self._eintraege(eintraege)
        return f"{kopf}: {rest}" if rest else kopf

    def _eintraege(self, eintraege: list[dict[str, Any]]) -> str:
        gruppen: dict[str, list[str]] = defaultdict(list)
        for e in eintraege:
            domaene = e["entity_id"].split(".", 1)[0]
            if domaene in OHNE or e.get("platform") in OHNE_DETAILS or e.get("entity_category") or e.get("hidden_by"):
                continue
            gruppen[domaene].append(e["entity_id"])
        reihenfolge = list(BEREICHE)
        teile = []
        for d in sorted(gruppen, key=lambda d: reihenfolge.index(d) if d in reihenfolge else 99):
            zeigen = 3 if d in ("sensor", "binary_sensor", "button", "number", "select") else 6
            ids = ", ".join(f"`{i}`" for i in sorted(gruppen[d])[:zeigen])
            mehr = len(gruppen[d]) - zeigen
            teile.append(f"{BEREICHE.get(d, d)} {ids}" + (f" und {mehr} weitere" if mehr > 0 else ""))
        return "; ".join(teile)

    def raeume_schreiben(self) -> None:
        je_geraet: dict[str, list[dict[str, Any]]] = defaultdict(list)
        lose: dict[str | None, list[dict[str, Any]]] = defaultdict(list)
        for e in self.eintraege:
            g = self.geraete.get(e.get("device_id") or "")
            if g and (not e.get("area_id") or e["area_id"] == g.get("area_id")):
                je_geraet[g["id"]].append(e)
            elif e.get("area_id"):
                lose[e["area_id"]].append(e)
        im_raum: dict[str | None, list[str]] = defaultdict(list)
        for g in self.geraete.values():
            if g.get("entry_type") != "service" and not self._ist_app(g):
                im_raum[g.get("area_id") if g.get("area_id") in self.raeume else None].append(g["id"])
        for raum in [*self.raeume, None]:
            geraete = sorted(im_raum[raum], key=self._geraet)
            zeilen = [self._geraetezeile(g, je_geraet[g]) for g in geraete]
            if raum and (einzeln := self._eintraege(lose[raum])):
                zeilen.append(f"- Ohne eigenes Gerät: {einzeln}")
            if raum is None:
                if zeilen:
                    self._ablegen("geraete:ohne-raum", "Geräte ohne Raum", f"{len(geraete)} Geräte, die in Home Assistant keinem Raum zugeordnet sind.",
                                  zeilen, ["geräte"], ["haus"])
                continue
            a = self.raeume[raum]
            name = sauber(a["name"], 60)
            etage = self.etagen.get(a.get("floor_id") or "", "")
            beispiele = ", ".join(self._geraet(g) for g in geraete[:4])
            self._ablegen(f"raum:{raum}", f"Raum: {name}", f"{name}{f' ({etage})' if etage else ''}: {len(geraete)} Geräte"
                          + (f", zum Beispiel {beispiele}." if beispiele else "."), zeilen, ["raum", name, *([etage] if etage else [])], ["haus"])

    # --- Automationen und Skripte ---------------------------------------------------------------

    @staticmethod
    def _liste(wert: Any) -> list[Any]:
        return wert if isinstance(wert, list) else [] if wert in (None, "", {}) else [wert]

    @staticmethod
    def _dauer(wert: Any) -> str:
        if isinstance(wert, dict):
            einheiten = {"days": "Tage", "hours": "Std.", "minutes": "Min.", "seconds": "Sek.", "milliseconds": "ms"}
            return " ".join(f"{v} {einheiten.get(k, k)}" for k, v in wert.items() if v not in (0, "0", None))
        return sauber(wert, 40)

    def _wert(self, wert: Any) -> str:
        return " oder ".join(sauber(w, 40) for w in self._liste(wert)) if not isinstance(wert, dict) else "…"

    def ausloeser(self, t: Any) -> str:
        if not isinstance(t, dict):
            return sauber(t)
        art = t.get("trigger") or t.get("platform") or ""
        if "triggers" in t and not art:
            return "; ".join(self.ausloeser(x) for x in self._liste(t["triggers"]))
        dauer = f" für {self._dauer(t['for'])}" if t.get("for") else ""
        wer = self._dinge(t.get("entity_id"), 4) if t.get("entity_id") else ""
        if art == "state":
            von = f" von {self._wert(t['from'])}" if t.get("from") not in (None, "") else ""
            zu = f" auf {self._wert(t['to'])}" if t.get("to") not in (None, "") else ""
            return f"{wer} wechselt{von}{zu}{dauer}"
        if art == "numeric_state":
            grenzen = [f"{w} {sauber(t[k], 40)}" for k, w in (("above", "über"), ("below", "unter")) if t.get(k) is not None]
            return f"{wer} liegt {' und '.join(grenzen)}{dauer}"
        if art == "time":
            return f"Uhrzeit {', '.join(self._ding(x) for x in self._liste(t.get('at')) if not isinstance(x, dict)) or '…'}"
        if art == "sun":
            wann = {"sunset": "Sonnenuntergang", "sunrise": "Sonnenaufgang"}.get(str(t.get("event")), "Sonnenstand")
            return wann + (f" mit Versatz {sauber(t['offset'], 20)}" if t.get("offset") else "")
        if art == "device":
            return f"Gerät {self._geraet(str(t.get('device_id')))}: {sauber(t.get('type'), 40)} {sauber(t.get('subtype'), 40)}".rstrip()
        feste = {"webhook": "Aufruf von außen (Webhook)", "time_pattern": "regelmäßig nach Zeitplan", "zone": "Betreten oder Verlassen einer Zone",
                 "geo_location": "Standortmeldung", "homeassistant": "Start oder Stopp von Home Assistant", "tag": "NFC-Tag",
                 "calendar": "Kalendereintrag", "persistent_notification": "Benachrichtigung in Home Assistant", "conversation": "Sprachbefehl"}
        if art in feste:
            return feste[art]
        if art == "mqtt":
            return f"MQTT-Nachricht auf {sauber(t.get('topic'), 80)}"
        if art == "event":
            return f"Ereignis {self._wert(t.get('event_type'))}"
        if art == "template":
            return f"Bedingung per Vorlage: {sauber(t.get('value_template'), 160)}"
        return sauber(art, 60) + (f": {wer}" if wer else "")

    def bedingung(self, b: Any, tiefe: int = 0) -> str:
        if not isinstance(b, dict):
            return f"Vorlage: {sauber(b, 160)}"
        art = b.get("condition") or next((k for k in ("and", "or", "not") if k in b), "")
        if art in ("and", "or", "not"):
            teile = [self.bedingung(x, tiefe + 1) for x in self._liste(b.get("conditions") or b.get(art))]
            if tiefe > 2:
                return "verschachtelte Bedingung"
            return ("nicht: " if art == "not" else "") + "(" + {"and": " und ", "or": " oder "}.get(art, " und ").join(teile) + ")"
        wer = self._dinge(b.get("entity_id"), 4) if b.get("entity_id") else ""
        if art == "state":
            return f"{wer} ist {self._wert(b.get('state'))}" + (f" seit {self._dauer(b['for'])}" if b.get("for") else "")
        if art == "numeric_state":
            return f"{wer} liegt " + " und ".join(f"{w} {sauber(b[k], 40)}" for k, w in (("above", "über"), ("below", "unter")) if b.get(k) is not None)
        if art == "time":
            tage = ", ".join(map(str, self._liste(b.get("weekday"))))
            zeiten = [f"{w} {sauber(b[k], 40)}" for k, w in (("after", "nach"), ("before", "vor")) if b.get(k)]
            return " ".join([*zeiten, *([f"an {tage}"] if tage else [])]) or "Zeitfenster"
        if art == "sun":
            return "Sonnenstand"
        if art == "template":
            return f"Vorlage: {sauber(b.get('value_template'), 160)}"
        if art == "zone":
            return "Anwesenheit in einer Zone"
        if art == "trigger":
            return f"Auslöser {self._wert(b.get('id'))}"
        if art == "device":
            return f"Gerät {self._geraet(str(b.get('device_id')))}: {sauber(b.get('type'), 40)}"
        return sauber(art, 60) + (f": {wer}" if wer else "")

    def schritte(self, folge: Any, tiefe: int = 0) -> list[str]:
        ein = "  " * tiefe
        zeilen: list[str] = []
        for s in self._liste(folge):
            if not isinstance(s, dict):
                continue
            if tiefe > 3:
                return [*zeilen, f"{ein}- weitere verschachtelte Schritte"]
            name = f"{sauber(s['alias'], 100)}: " if s.get("alias") else ""
            dienst = s.get("action") or s.get("service")
            if isinstance(dienst, str):
                ziele = s.get("target") if isinstance(s.get("target"), dict) else {}
                daten = s.get("data") if isinstance(s.get("data"), dict) else {}
                wer = []
                if (e := ziele.get("entity_id") or s.get("entity_id") or daten.get("entity_id")):
                    wer.append(self._dinge(e))
                wer += [f"Gerät {self._geraet(str(g))}" for g in self._liste(ziele.get("device_id"))[:5]]
                wer += [f"Raum {sauber((self.raeume.get(str(a)) or {}).get('name') or a, 60)}" for a in self._liste(ziele.get("area_id"))[:5]]
                zeilen.append(f"{ein}- {name}{sauber(dienst, 80)}" + (f" für {', '.join(wer)}" if wer else ""))
            elif "delay" in s:
                zeilen.append(f"{ein}- {name}{self._dauer(s['delay'])} warten")
            elif "wait_template" in s or "wait_for_trigger" in s:
                worauf = "; ".join(self.ausloeser(x) for x in self._liste(s.get("wait_for_trigger"))) or sauber(s.get("wait_template"), 160)
                zeilen.append(f"{ein}- {name}Warten auf: {worauf}")
            elif "choose" in s:
                for wahl in self._liste(s["choose"]):
                    wenn = " und ".join(self.bedingung(b) for b in self._liste(wahl.get("conditions")))
                    zeilen += [f"{ein}- {name}Wenn {wenn}:", *self.schritte(wahl.get("sequence"), tiefe + 1)]
                if s.get("default"):
                    zeilen += [f"{ein}- Sonst:", *self.schritte(s["default"], tiefe + 1)]
            elif "if" in s:
                zeilen += [f"{ein}- {name}Wenn {' und '.join(self.bedingung(b) for b in self._liste(s['if']))}:", *self.schritte(s.get("then"), tiefe + 1)]
                if s.get("else"):
                    zeilen += [f"{ein}- Sonst:", *self.schritte(s["else"], tiefe + 1)]
            elif "repeat" in s:
                zeilen += [f"{ein}- {name}Wiederholen:", *self.schritte((s["repeat"] or {}).get("sequence"), tiefe + 1)]
            elif "parallel" in s or "sequence" in s:
                innen = [x for t in self._liste(s.get("parallel") or s.get("sequence")) for x in (self._liste(t.get("sequence")) if isinstance(t, dict) and "sequence" in t else [t])]
                zeilen += [f"{ein}- {name}{'Gleichzeitig' if 'parallel' in s else 'Nacheinander'}:", *self.schritte(innen, tiefe + 1)]
            elif "condition" in s or any(k in s for k in ("and", "or", "not")):
                zeilen.append(f"{ein}- {name}Nur weiter, wenn {self.bedingung(s)}")
            elif "scene" in s:
                zeilen.append(f"{ein}- {name}Szene {self._ding(s['scene'])}")
            elif "event" in s:
                zeilen.append(f"{ein}- {name}Ereignis {sauber(s['event'], 60)} auslösen")
            elif "stop" in s:
                zeilen.append(f"{ein}- {name}Abbrechen")
            elif "device_id" in s:
                zeilen.append(f"{ein}- {name}Gerät {self._geraet(str(s['device_id']))}: {sauber(s.get('type'), 40)}")
            elif "variables" not in s:
                zeilen.append(f"{ein}- {name or 'weiterer Schritt'}".rstrip(": "))
        return zeilen

    def _raeume_von(self, text: str) -> list[str]:
        zahl = Counter(r for i in re.findall(r"`([a-z_]+\.[a-z0-9_]+)`", text) if (e := self.je_kennung.get(i)) and (r := self._raum(e)) in self.raeume)
        return [f"raum:{r}" for r, _ in zahl.most_common(4)]

    def ablauf_schreiben(self, kennung: str, config: dict[str, Any], wort: str) -> None:
        name = self.namen.get(kennung) or sauber(config.get("alias"), 90) or kennung
        zweck = sauber(config.get("description"), 600)
        zeilen = [f"Zweck: {zweck or 'in Home Assistant nicht beschrieben'}", ""]
        if kennung in self.aus:
            zeilen = ["**Ausgeschaltet:** Diese Automation läuft zurzeit nicht.", "", *zeilen]
        vorlage = config.get("use_blueprint")
        ausloeser = [self.ausloeser(t) for t in self._liste(config.get("triggers") or config.get("trigger"))]
        bedingungen = [self.bedingung(b) for b in self._liste(config.get("conditions") or config.get("condition"))]
        schritte = self.schritte(config.get("actions") or config.get("action") or config.get("sequence"))
        if vorlage:
            zeilen += [f"Nutzt die Vorlage {sauber((vorlage or {}).get('path'), 100)}.", ""]
        for titel, liste in (("Startet, wenn", [f"- {t}" for t in ausloeser]), ("Nur, wenn", [f"- {b}" for b in bedingungen]), ("Dann", schritte)):
            if liste:
                gekuerzt = liste if len(liste) <= 40 else [*liste[:40], f"- und {len(liste) - 40} weitere Schritte"]
                zeilen += [f"**{titel}:**", *gekuerzt, ""]
        zeilen.append(f"Kennung: `{kennung}`" + (f", Modus {sauber(config['mode'], 20)}" if config.get("mode") else ""))
        text = "\n".join(zeilen)
        if len(text) > NOTIZLAENGE:
            zeilen = [text[:NOTIZLAENGE].rsplit("\n", 1)[0], "", "(gekürzt, vollständig in Home Assistant)"]
        kurz = f"{wort} „{name}“{' (ausgeschaltet)' if kennung in self.aus else ''}: " + (zweck.split(". ")[0].rstrip(".") + "." if zweck and not zweck.startswith("(entfernt")
                                        else f"startet bei {ausloeser[0]}." if ausloeser else "ohne Beschreibung.")
        self._ablegen(kennung, f"{wort}: {name}", re.sub(r" \(`[^`]*`\)", "", kurz), ["\n".join(zeilen)], [wort], self._raeume_von(text))

    # --- Listen ---------------------------------------------------------------------------------

    @staticmethod
    def _ist_app(g: dict[str, Any]) -> bool:
        return any(i and i[0] == "hassio" for i in g.get("identifiers") or [])

    def listen_schreiben(self) -> None:
        apps = sorted((g for g in self.geraete.values() if self._ist_app(g) and re.search(r"add-?on|\bapp\b", str(g.get("model") or ""), re.I)),
                      key=lambda g: self._geraet(g["id"]).lower())
        if apps:
            self._ablegen("apps", "Installierte Apps in Home Assistant", f"{len(apps)} Apps, zum Beispiel {', '.join(self._geraet(g['id']) for g in apps[:5])}.",
                          [f"- {self._geraet(g['id'])}" for g in apps], ["apps"], ["haus"])
        dienste = Counter(c["domain"] for c in self.roh.get("integrationen", []) if not c.get("disabled_by"))
        if dienste:
            self._ablegen("integrationen", "Integrationen in Home Assistant", f"{len(dienste)} eingerichtete Integrationen, also Verbindungen zu Geräten und Diensten.",
                          [f"- {self._dienst(d)} (`{d}`)" + (f", {n} Mal" if n > 1 else "") for d, n in sorted(dienste.items(), key=lambda x: self._dienst(x[0]).lower())],
                          ["integrationen"], ["haus"])
        seiten = []
        for d in self.roh.get("dashboards", []):
            ansichten = [sauber(v.get("title") or v.get("path"), 60) or f"Ansicht {i}" for i, v in enumerate(d.get("ansichten") or [], 1)]
            seiten.append(f"- **{sauber(d['titel'], 80)}** (`/{sauber(d['pfad'], 60)}`)" + (f": {', '.join(ansichten[:25])}" if ansichten else ""))
        if seiten:
            self._ablegen("dashboards", "Dashboards in Home Assistant", f"{len(seiten)} Dashboards mit ihren Ansichten.", seiten, ["dashboards"], ["haus"])
        je_art: dict[str, list[str]] = defaultdict(list)
        for kennung in self.namen:
            if (d := kennung.split(".", 1)[0]) in HELFER or d == "scene":
                je_art[d].append(kennung)
        for d, kennungen in je_art.items():
            wort = "Szenen" if d == "scene" else f"Helfer: {HELFER[d]}"
            self._ablegen(f"liste:{d}", f"{wort} in Home Assistant", f"{len(kennungen)} {'Eintrag' if len(kennungen) == 1 else 'Einträge'} der Art {wort}, mit Name und Kennung.",
                          [f"- {self._ding(k)}" for k in sorted(kennungen)], ["helfer" if d != "scene" else "szenen"], ["haus"])

    def alles(self) -> list[dict[str, Any]]:
        self.raeume_schreiben()
        for wort, schluessel in (("Automation", "automationen"), ("Skript", "skripte")):
            for kennung, config in sorted((self.roh.get(schluessel) or {}).items()):
                self.ablauf_schreiben(kennung, config, wort)
        self.listen_schreiben()
        je_etage: dict[str, list[str]] = defaultdict(list)
        for a in self.raeume.values():
            je_etage[self.etagen.get(a.get("floor_id") or "", "Ohne Etage")].append(sauber(a["name"], 60))
        echte = sum(1 for g in self.geraete.values() if g.get("entry_type") != "service" and not self._ist_app(g))
        zeilen = [*(f"- {e}: {', '.join(sorted(r))}" for e, r in sorted(je_etage.items())), "",
                  f"Automationen: {len(self.roh.get('automationen') or {})}, Skripte: {len(self.roh.get('skripte') or {})}, "
                  f"Geräte: {echte}, Dashboards: {len(self.roh.get('dashboards') or [])}.",
                  "", "Aktuelle Messwerte und Zustände stehen nicht hier, sondern nur in Home Assistant selbst."]
        self._ablegen("haus", "Haus im Überblick", f"{len(self.raeume)} Räume, {echte} Geräte und {len(self.roh.get('automationen') or {})} Automationen in Home Assistant.",
                      ["\n".join(zeilen)], ["haus", "überblick"])
        return self.notizen


# --- Verbindung ---------------------------------------------------------------------------------


class Leitung:
    def __init__(self, ws: Any) -> None:
        self.ws, self.nr = ws, 0

    async def fragen(self, befehl: str, **angaben: Any) -> Any:
        if befehl not in LESEBEFEHLE:
            raise PermissionError(f"{befehl} ist kein erlaubter Lesebefehl")
        self.nr += 1
        await self.ws.send(json.dumps({**angaben, "id": self.nr, "type": befehl}))
        while True:
            antwort = json.loads(await asyncio.wait_for(self.ws.recv(), 60))
            if antwort.get("id") == self.nr and antwort.get("type") == "result":
                if not antwort.get("success"):
                    raise LookupError(f"{befehl}: {(antwort.get('error') or {}).get('code')}")
                return antwort.get("result")

    async def versuchen(self, befehl: str, ersatz: Any, **angaben: Any) -> Any:
        try:
            return await self.fragen(befehl, **angaben)
        except LookupError:
            return ersatz


async def holen(adresse: str, token: str) -> dict[str, Any]:
    from websockets.asyncio.client import connect

    async with connect(adresse, max_size=128 * 2**20, open_timeout=20, proxy=None) as ws:
        json.loads(await asyncio.wait_for(ws.recv(), 20))
        await ws.send(json.dumps({"type": "auth", "access_token": token}))
        if json.loads(await asyncio.wait_for(ws.recv(), 20)).get("type") != "auth_ok":
            raise PermissionError("Home Assistant hat die Anmeldung abgelehnt")
        l = Leitung(ws)
        zustaende = await l.fragen("get_states")
        integrationen = await l.fragen("config_entries/get")
        roh: dict[str, Any] = {
            "etagen": await l.versuchen("config/floor_registry/list", []), "raeume": await l.fragen("config/area_registry/list"),
            "geraete": await l.fragen("config/device_registry/list"), "eintraege": await l.fragen("config/entity_registry/list"),
            # Vom Zustand bleibt nur der Name und ob eine Automation ausgeschaltet ist, vom Dienst nur die Art: Titel enthalten oft E-Mail-Adressen.
            "zustaende": [{"entity_id": z["entity_id"], "attributes": {"friendly_name": z.get("attributes", {}).get("friendly_name")},
                           "ausgeschaltet": z["entity_id"].startswith("automation.") and z.get("state") == "off"} for z in zustaende],
            "integrationen": [{"domain": c["domain"], "disabled_by": c.get("disabled_by")} for c in integrationen],
        }
        domaenen = sorted({c["domain"] for c in integrationen} | {e.get("platform") or "" for e in roh["eintraege"]} - {""})
        roh["manifeste"] = await l.versuchen("manifest/list", [], integrations=domaenen)
        for schluessel, domaene in (("automationen", "automation"), ("skripte", "script")):
            roh[schluessel] = {}
            for z in zustaende:
                if z["entity_id"].startswith(f"{domaene}.") and (c := (await l.versuchen(f"{domaene}/config", {}, entity_id=z["entity_id"])).get("config")):
                    roh[schluessel][z["entity_id"]] = c
        roh["dashboards"] = []
        for d in [{"title": "Übersicht", "url_path": None}, *await l.versuchen("lovelace/dashboards/list", [])]:
            c = await l.versuchen("lovelace/config", None, url_path=d.get("url_path"))
            if c is not None or d.get("url_path"):
                roh["dashboards"].append({"titel": d.get("title") or d.get("url_path"), "pfad": d.get("url_path") or "lovelace",
                                          "ansichten": [{"title": v.get("title"), "path": v.get("path")} for v in (c or {}).get("views") or [] if isinstance(v, dict)]})
        return roh


def main(ziel: Path) -> int:
    anfang = time.time()
    try:
        roh = asyncio.run(holen(ADRESSE, os.environ.get("SUPERVISOR_TOKEN", "")))
        eintraege = Haus(roh).alles()
        ergebnis: dict[str, Any] = {"zeit": time.time(), "dauer": round(time.time() - anfang, 1), "eintraege": eintraege}
        print(f"{time.strftime('%H:%M:%S')} INFO haus: {len(eintraege)} Notizen aus Home Assistant gelesen ({ergebnis['dauer']} s)", flush=True)
    except Exception as fehler:  # noqa: BLE001 - der Speicher läuft ohne neue Hausdaten weiter
        ergebnis = {"zeit": time.time(), "fehler": f"{type(fehler).__name__}: {str(fehler)[:200]}"}
        print(f"{time.strftime('%H:%M:%S')} WARNING haus: {ergebnis['fehler']}", flush=True)
    tmp = ziel.with_suffix(".tmp")
    tmp.write_text(json.dumps(ergebnis, ensure_ascii=False), "utf-8")
    tmp.replace(ziel)
    return 1 if "fehler" in ergebnis else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
