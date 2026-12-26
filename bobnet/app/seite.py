"""Schnittstelle für die Oberfläche des Besitzers. Erreichbar nur über Home Assistant (Ingress)."""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Route
from starlette.types import ASGIApp, Receive, Scope, Send

from bilder import MAX_BYTES
from einstellungen import INGRESS_VON, LAUF, PORT_MCP, VERSION
from logbuch import ABLAUF, OHNE_START, WERKZEUGE_LESEN, ZURUECK_GRUND, Logbuch
from speicher import AKTIV, ARCHIV, EINGANG, HAUS, SUCHBAR, Ablehnung, Notiz, Speicher, als_datum, falten
from systemlast import Systemlast
from zugang import BEREICHE, EINGESTELLT, ROLLEN, Zugaenge

log = logging.getLogger("seite")
OBERFLAECHE = Path(__file__).parent / "oberflaeche"

_SAETZE = {
    "Neu": "hat sich {t} gemerkt", "Eingang": "möchte sich {t} merken", "Zusammengeführt": "hat mehrere Notizen zu {t} zusammengefasst",
    "Ergänzt": "hat {t} ergänzt", "Ersetzt": "hat {t} neu geschrieben", "Geprüft": "hat {t} geprüft: stimmt noch",
    "Geändert": "hat {t} geändert", "Eingeordnet": "hat {t} neu einsortiert", "Archiviert": "hat {t} ins Archiv gelegt",
    "Freigegeben": "hat {t} freigegeben", "Abgelehnt": "hat {t} abgelehnt", "Zurückgeholt": "hat {t} aus dem Archiv geholt",
    "Gelöscht": "hat {t} gelöscht", "Behalten": "hat festgelegt, dass {t} dauerhaft bleibt",
    "Bild": "hat ein Bild an {t} gehängt", "Bild gelöscht": "hat ein Bild aus {t} gelöscht", "Zurückgenommen": "hat {t} zurückgenommen",
    "Verborgen": "hat {t} vor fremden KIs verborgen", "Sichtbar": "hat {t} für fremde KIs wieder sichtbar gemacht",
    "Kurzzeit": "hat {t} für die Müllabfuhr freigegeben", "Aufgestiegen": "hat {t} dauerhaft übernommen, weil es oft gebraucht wird",
    "Müll geleert": "hat Ungenutztes endgültig aus dem Archiv geworfen: {t}", "Regeln geändert": "hat die Regeln geändert", "Zitate entfernt": "hat wörtliche Zitate aus den Notizen entfernt", "Zuständigkeit": "hat eingetragen, wofür das Projekt {t} zuständig ist",
}
_NEBENBEI = ("Prüfdaten", "Start:")
# Das mitlaufende Log: was vor und was nach dem Titel steht.
_LOG = {
    "start": ("liest die Regeln", ""), "suchen": ("sucht", ""), "lesen": ("liest", ""), "merken": ("merkt sich", ""), "aendern": ("ändert", ""),
    "bild_anhaengen": ("hängt ein Bild an", ""), "bild_hochladen": ("schickt das Bild für", ""), "projekt_melden": ("meldet, woran gearbeitet wird", ""),
    "verwalten: archivieren": ("legt", " ins Archiv"), "verwalten: umordnen": ("sortiert", " neu ein"), "verwalten: bestaetigen": ("bestätigt", ""),
}
_LOG_ABSAGEN = (
    (OHNE_START, "muss erst die Regeln lesen"), (ABLAUF, "ein Schritt fehlte noch"), ("kein Recht", "darf das nicht"), ("Abgelehnt:", "von BobNet abgelehnt"),
    (ZURUECK_GRUND, "das hattest du zurückgenommen"), ("Obergrenze", "zu viel auf einmal"), ("Nur der Besitzer:", "der Eintrag ist von dir"),
)
WARTEN_S = 20  # So lange hält die Seite eine Anfrage offen, wenn nichts passiert. Dann fragt sie neu.

# Ohne Browser kommt hier an, wer Home Assistant bedienen darf, zum Beispiel eine KI über den Home-Assistant-Connector.
# Sie darf nur nachsehen und soll zum Schreiben ihren eigenen Zugang nehmen. Sonst stünde unter „Du“ etwas, was der Besitzer
# nicht getan hat, und eine KI könnte sich selbst einen Code ausstellen. Das schützt vor Versehen, nicht vor Absicht: Wer
# Home Assistant voll steuert, kann sich als Browser ausgeben oder die Dateien direkt ändern.
OHNE_BROWSER = "Home Assistant, ohne Browser"
HAUSGRUPPEN = {"haus:raeume": "Räume und Geräte", "haus:ablaeufe": "Automationen, Skripte und Apps"}
SCHALTER = frozenset({"ki_recht", "ki_bereich", "ki_sperren", "ki_entfernen", "freigeben", "code", "schluessel", "zuruecksetzen", "zuruecknehmen"})
NUR_NACHSEHEN = frozenset({"ueberblick", "suchen", "liste", "notiz", "verlauf", "karte", "unterschied", "kis", "statistik", "regeln", "punkt", "bilder", "tage", "vorschau", "luecken", "neues", "systemlast"})


def satz(eintrag: dict[str, str]) -> dict[str, str] | None:
    """Macht aus einem Verlaufseintrag einen Satz, den man ohne Technikwissen versteht."""
    was = eintrag["was"]
    if was.startswith(_NEBENBEI):
        return None
    wer = {"Besitzer": "Du", "Pflege": "Der Speicher"}.get(eintrag["wer"], eintrag["wer"])
    zurueck = re.fullmatch(r'(?:Revert|Reapply) "(.*)"', was)
    if zurueck and zurueck.group(1).startswith("Zurückgesetzt"):
        text = "hat das Zurücksetzen auf einen Sicherungspunkt " + ("doch wieder gelten lassen" if was.startswith("Reapply") else "aufgehoben, alles ist wieder da")
    elif zurueck:
        innen = zurueck.group(1).removeprefix('Revert "')
        doch = was.startswith("Reapply") or innen != zurueck.group(1) or innen.startswith("Zurückgenommen: ")
        text = f"hat {'das Zurücknehmen wieder aufgehoben' if doch else 'eine Änderung zurückgenommen'}: „{innen.split(': ', 1)[-1].rstrip(chr(34))}“"
    elif was.startswith("Zurückgesetzt auf: "):
        text = f"hat den Speicher auf den Sicherungspunkt „{was.removeprefix('Zurückgesetzt auf: ')}“ zurückgesetzt"
    elif was.startswith("Zurückgesetzt"):
        text = "hat den Speicher auf einen Sicherungspunkt zurückgesetzt"
    elif was.startswith("Hausdaten: "):
        text = f"hat seine Gerätedaten abgeglichen: {was.removeprefix('Hausdaten: ')}"
    elif was == "Neue Regelfassung":
        text = "hat mit dem Update die neue Fassung der Regeln übernommen"
    elif was == "Regeln von Hand geändert":
        text = "hat die Regeln direkt in der Datei geändert"
    elif was == "Von Hand geändert":
        text = "hat Dateien direkt im Ordner geändert"
    else:
        vorsatz, _, titel = was.partition(": ")
        text = _SAETZE.get(vorsatz, "hat {t} bearbeitet").format(t=titel if vorsatz == "Zurückgenommen" else f"„{titel}“")
    if wer == "Du":
        text = re.sub(r"^hat ", "hast ", text)
        text = text.replace("hast sich", "hast dir")
    return {"id": eintrag["id"], "zeit": eintrag["zeit"], "wer": wer, "satz": f"{wer} {text}.", "pfad": eintrag.get("pfad", "")}


def logzeile(z: dict[str, Any], titel: dict[str, str]) -> dict[str, Any] | None:
    """Eine Zeile für das mitlaufende Log auf der Startseite: Welche KI tut gerade was?"""
    werkzeug, grund, ok = z["werkzeug"], z["grund"] or "", z["ergebnis"] == "ok"
    if z["wer"] == "Anschluss":
        return None
    lesend = werkzeug in WERKZEUGE_LESEN
    vor, nach = _LOG.get(werkzeug, ("sieht nach, was aufzuräumen ist" if lesend else "räumt auf", ""))
    pfad = (z["pfade"] or [""])[0] if werkzeug not in ("start", "suchen", "projekt_melden") else ""
    worum = " ".join((z["frage"] or "").split()) if werkzeug == "suchen" else titel.get(pfad) or (
        pfad.rsplit("/", 1)[-1].removesuffix(".md").replace("-", " ") if pfad.endswith(".md") else pfad)
    if werkzeug == "suchen":
        vor, nach = vor if worum else "sucht etwas", "" if z["woertlich"] or not ok else ", findet nichts"
    if not ok:
        warum = "Fehler in BobNet" if z["ergebnis"] == "fehler" else next((t for anfang, t in _LOG_ABSAGEN if grund.startswith(anfang)), "hat nicht geklappt")
        vor, nach = (vor, f", {warum}") if lesend else ("wollte etwas eintragen" if not worum else "wollte eintragen:", f", {warum}")
    return {"id": f"l{z['nr']}", "zeit": z["zeit"], "wer": z["wer"], "projekt": z["projekt"] or "", "vor": vor, "titel": worum[:160], "nach": nach,
            "pfad": pfad if pfad in titel else "", "art": "nein" if not ok else "lesen" if lesend else "schreiben"}


def _kurz(speicher: Speicher, n: Notiz, auszug: str = "") -> dict[str, Any]:
    faellig = speicher.faellig_am(n)
    return {
        "pfad": n.pfad, "titel": n.titel, "kurz": str(n.kopf.get("kurz") or "") or " ".join(n.inhalt.split())[:180],
        "art": n.art or "wissen", "stand": str(als_datum(n.kopf.get("stand")) or n.geaendert), "wer": str(n.kopf.get("ki") or ""),
        "projekt": str(n.kopf.get("projekt") or ""), "zustand": speicher.zustand(n), "faellig": str(faellig) if faellig else "",
        "bilder": len(n.bilder), "dauer": speicher.dauer(n), "verfaellt": str(speicher.verfaellt_am(n) or ""), "sicherheit": str(n.kopf.get("sicherheit") or ""), "warnung": str(n.kopf.get("warnung") or ""), "auszug": auszug,
        "ersetzt": speicher.ersetzt_dann(n),
        "nicht_gesagt": [str(x) for x in n.kopf.get("nicht_gesagt") or []],
        "archiv_grund": re.sub(r"ersetzt durch .*", "durch eine neuere Notiz ersetzt", str(n.kopf.get("archiv_grund") or "")),
    }


def _ganz(speicher: Speicher, n: Notiz) -> dict[str, Any]:
    def ziel(pfad: str) -> dict[str, str] | None:
        try:
            return {"pfad": pfad, "titel": speicher.lesen(pfad).titel}
        except Ablehnung:
            return None

    verwandt = [v for p in n.kopf.get("gehoert_zu") or [] if (v := ziel(str(p)))]
    erwaehnt = [{"pfad": x.pfad, "titel": x.titel} for x in speicher.erwaehnt_in(n) if x.pfad not in {v["pfad"] for v in verwandt}]
    return {**_kurz(speicher, n), "bilder": [{**b, "da": speicher.bildablage.datei(b["id"]) is not None} for b in n.bilder],
            "vertraulich": bool(n.kopf.get("vertraulich")), "fuer_technik": speicher.technisch(n), "inhalt": n.inhalt, "version": n.version, "quelle": str(n.kopf.get("quelle") or ""),
            "erstellt": str(n.kopf.get("erstellt") or ""), "geprueft": str(n.kopf.get("geprueft") or ""),
            "ablauf": str(n.kopf.get("ablauf") or ""), "schlagworte": n.kopf.get("schlagworte") or [], "verwandt": verwandt, "erwaehnt": erwaehnt, "links": speicher.textlinks(n), "themen": n.kopf.get("themen") or [],
            "ha_id": str(n.kopf.get("ha_id") or ""),
            "langzeit_grund": str(n.kopf.get("langzeit_grund") or ""), "eigenes": speicher.eigenes(n), "nutzung": speicher.nutzung(n.pfad)}


class NurIngress:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and INGRESS_VON != "*" and (scope.get("client") or [""])[0] != INGRESS_VON:
            await JSONResponse({"fehler": "Nur über Home Assistant erreichbar."}, 403)(scope, receive, send)
            return
        await self.app(scope, receive, send)


def seite_bauen(speicher: Speicher, zugaenge: Zugaenge, logbuch: Logbuch, last: Systemlast, adresse: str, endet: Callable[[], bool] = lambda: False) -> ASGIApp:
    beginn = f"{time.time():.0f}"

    def netz() -> dict[str, str]:
        try:
            return json.loads((LAUF / "netz.json").read_text("utf-8"))
        except (OSError, ValueError):
            return {"zustand": "aus"}

    def aussen() -> dict[str, int]:
        try:
            return json.loads((LAUF / "app" / "aussen.json").read_text("utf-8"))
        except (OSError, ValueError):
            return {}

    def ereignisse(anzahl: int) -> list[dict[str, str]]:
        return [s for e in speicher.aenderungen(anzahl * 2) if (s := satz(e))][:anzahl]

    def ueberblick(_: dict) -> dict:
        notizen = speicher.alle()
        messung = sorted(speicher.suche.messungen)
        return {
            "arten": dict(Counter(n.art or "wissen" for n in notizen)), "anzahl": len(notizen),
            "eingang": [_kurz(speicher, n) for n in speicher.alle(EINGANG)],
            "faellig": [_kurz(speicher, n) for n in speicher.faellige()],
            "dazu": [_kurz(speicher, n) for n in speicher.dazugeschrieben()],
            "ereignisse": ereignisse(12), "archiv": len(speicher.alle(ARCHIV)), "nachfragen": [_kurz(speicher, n) for n in speicher.nachfragen()],
            "suche": {"zustand": speicher.suche.zustand, "meldung": speicher.suche.meldung,
                      "ms": round(messung[len(messung) // 2], 1) if messung else None, "anzahl": len(messung)},
            "netz": netz(), "adresse": adresse, "version": VERSION, "gesperrt": sum(z.gesperrt for z in zugaenge.alle()),
            "kis": [z.name for z in zugaenge.alle()], "haus": {**speicher.haus_stand, "notizen": len(speicher.alle(HAUS))},
        }

    def marke() -> str:
        return f"{beginn}.{speicher.takt}.{logbuch.takt}"

    async def abwarten(bekannt: str) -> None:
        """Hält die Anfrage der offenen Seite fest, bis sich etwas tut. So steht Neues sofort da, ohne dass die Seite ständig nachfragt."""
        bis = time.monotonic() + WARTEN_S
        while bekannt == marke() and time.monotonic() < bis and not endet():
            await asyncio.sleep(0.4)
        if bekannt and bekannt != marke():
            await asyncio.sleep(0.3)  # Eintrag und Protokollzeile kommen kurz nacheinander

    def neues(_: dict) -> dict:
        """Was die offene Seite braucht, um von selbst mitzulaufen: ob sich an den Notizen etwas geändert hat und das Log."""
        jetzt, notizen = marke(), f"{beginn}.{speicher.takt}"
        titel = {n.pfad: n.titel for n in speicher.alle(*SUCHBAR, ARCHIV, EINGANG)}
        zeilen = [x for z in logbuch.letzte(60) if (x := logzeile(z, titel))]
        # Was die KIs tun, steht schon im Protokoll. Aus dem Verlauf kommt nur dazu, was du selbst und die App ändern.
        kis_ = {z.name for z in zugaenge.alle()} | {z["wer"] for z in zeilen}
        for e in speicher.aenderungen(40):
            if e["wer"] not in kis_ and (s := satz(e)):
                rest = s["satz"].removeprefix(f"{s['wer']} ").removesuffix(".")
                t = re.search(r"„(.*)“", rest)
                zeilen.append({"id": s["id"], "zeit": float(e["sekunden"]), "wer": s["wer"], "projekt": "", "vor": rest[:t.start()].rstrip() if t else rest,
                               "titel": t[1] if t else "", "nach": rest[t.end():] if t else "", "pfad": s["pfad"], "art": "schreiben"})
        zeilen.sort(key=lambda z: -z["zeit"])
        return {"marke": jetzt, "notizen": notizen, "version": VERSION, "log": zeilen[:40]}

    def suchen(d: dict) -> dict:
        frage = str(d.get("frage", "")).strip()[:300]
        treffer = speicher.finden(frage, 20, d.get("art") or None) if len(frage) >= 2 else []
        return {"notizen": [{**_kurz(speicher, t.notiz, t.auszug), "passt": t.woertlich} for t in treffer]}

    def luecken(_: dict) -> dict:
        """Fragen, auf die BobNet bis heute keine Antwort hat. Was inzwischen eingetragen wurde, fällt von selbst heraus."""
        offen = []
        for x in logbuch.luecken()[:40]:
            treffer = speicher.finden(x["frage"], 1)
            if not (treffer and treffer[0].woertlich):
                offen.append(x)
            if len(offen) == 8:
                break
        return {"luecken": offen}

    def liste(d: dict) -> dict:
        wahl = d.get("wahl")
        if wahl == "nachfragen":
            return {"notizen": [_kurz(speicher, n) for n in speicher.nachfragen()]}
        ordner = {"archiv": (ARCHIV,), "eingang": (EINGANG,), "haus": (HAUS,)}.get(wahl, AKTIV)
        notizen = speicher.faellige() if wahl == "faellig" else speicher.alle(*ordner)
        notizen = [n for n in notizen if not d.get("art") or (n.art or "wissen") == d["art"]]
        if d.get("thema"):
            wort = falten(str(d["thema"]))
            notizen = [n for n in speicher.alle(*SUCHBAR) if any(falten(str(s)) == wort for s in n.kopf.get("schlagworte") or []) or wort in n.falte[0]]
        notizen.sort(key=lambda n: str(n.kopf.get("archiviert") or n.kopf.get("stand") or n.geaendert), reverse=True)
        return {"notizen": [_kurz(speicher, n) for n in notizen[:500]]}

    def oeffnen(d: dict) -> dict:
        n = speicher.lesen(str(d["pfad"]), (*SUCHBAR, ARCHIV, EINGANG))
        if not d.get("_ohne_browser"):
            speicher.benutzt(n.pfad)
        return _ganz(speicher, n)

    def verlauf(d: dict) -> dict:
        if d.get("pfad"):
            n = speicher.lesen(str(d["pfad"]), (*SUCHBAR, ARCHIV, EINGANG))
            return {"ereignisse": [s for e in speicher.aenderungen(50, n.pfad) if (s := satz(e))]}
        if d.get("wer"):
            anzahl = min(int(d.get("anzahl", 100)), 500)
            return {"ereignisse": [s for e in speicher.aenderungen(anzahl, wer=str(d["wer"])) if (s := satz(e))]}
        return {"ereignisse": ereignisse(min(int(d.get("anzahl", 100)), 500)), "punkte": speicher.sicherungspunkte()}

    def karte(_: dict) -> dict:
        """Alle Notizen in Kurzform für die Sternkarte und das Stöbern."""
        notizen = speicher.alle(*SUCHBAR)[:3000]
        nummer = {n.pfad: i for i, n in enumerate(notizen)}
        themen = Counter(str(s) for n in notizen if n.ordner != HAUS and not n.kopf.get("themen") for s in n.kopf.get("schlagworte") or [])
        return {"notizen": [[n.pfad, n.titel, n.art or "wissen", str(n.kopf.get("ki") or ""), speicher.dauer(n)] for n in notizen],
                "linien": [[i, nummer[z]] for i, n in enumerate(notizen) if n.ordner != HAUS for z in n.kopf.get("gehoert_zu") or [] if z in nummer][:2000],
                "themen": [{"name": t, "anzahl": z} for t, z in themen.most_common(60)]}

    def unterschied(d: dict) -> dict:
        """Nur die geänderten Textzeilen, ohne die technischen Angaben am Anfang jeder Notiz."""
        zeilen: list[dict[str, Any]] = []
        im_text, striche = False, {"-": 0, "+": 0}
        for z in speicher.unterschied(str(d["id"])).splitlines():
            if z.startswith("diff --git"):
                im_text, striche = False, {"-": 0, "+": 0}
            elif z.startswith("@@"):
                im_text = True
            elif im_text:
                seiten = "-+" if z[:1] == " " else z[:1]
                if z[1:] == "---" and any(striche[s] < 2 for s in seiten if s in striche):
                    for s in seiten:
                        striche[s] = striche.get(s, 0) + 1
                elif z[:1] in ("+", "-") and z[1:].strip() and striche[z[0]] >= 2:
                    zeilen.append({"neu": z[0] == "+", "text": z[1:]})
        return {"zeilen": zeilen[:200]}

    def gruppen() -> list[dict]:
        frei, zahl = zugaenge.freigaben(), Counter(speicher.gruppe(n) for n in speicher.alle(*SUCHBAR) if speicher.technisch(n))
        return [{"id": g, "anzahl": zahl[g], "frei": g in frei} for g in sorted(zahl.keys() | frei, key=lambda g: (g.startswith("haus:"), falten(g)))]

    def kis(_: dict) -> dict:
        return {"kis": [vars(z) for z in zugaenge.alle()], "protokoll": zugaenge.protokoll(80), "adresse": adresse,
                "port": PORT_MCP, "netz": netz(), "aussen": aussen(), "eingestellt": zugaenge.eingestellt(),
                # Wer nicht eintragen darf, hat auch nichts ausgelassen.
                "nur_nachgesehen": [g for g in logbuch.nur_nachgesehen() if g["wer"] in {z.name for z in zugaenge.alle() if z.rolle != "lesen"}][:6],
                "regeltreue": logbuch.regeltreue(), "rollen": ROLLEN, "bereiche": BEREICHE, "gruppen": gruppen(),
                "spuren": dict(sum((Counter(t["je"]) for t in speicher.tage()), Counter()))}

    def bilder(_: dict) -> dict:
        return {"bilder": [{**b, "pfad": n.pfad, "titel": n.titel} for n, b in speicher.alle_bilder()[:600]],
                "bytes": speicher.bildablage.belegt(), "grenze_mb": speicher.einst.bilder_mb}

    def statistik(d: dict) -> dict:
        stunden = max(1.0, min(float(d.get("stunden", 168)), 24 * 90))
        fremd = [p for p in zugaenge.protokoll(500) if p["ergebnis"] != "ok" and p["zeit"] > time.time() - stunden * 3600]
        titel = {n.pfad: n.titel for n in speicher.alle(*SUCHBAR)}
        logbuch.tagesstand(speicher.bestand())
        werte = logbuch.auswertung(stunden)
        for reihe in (werte["oft_geoeffnet"], werte["oft_gefunden"]):
            for z in reihe:
                z["titel"] = titel.get(z["pfad"], z["pfad"].rsplit("/", 1)[-1].removesuffix(".md"))
        return {**werte, "fremde": sum(p["anzahl"] for p in fremd), "suchtexte_tage": logbuch.suchtexte_tage, "log_tage": logbuch.log_tage,
                "letzte": logbuch.letzte(int(d.get("letzte", 100)))}

    def auslastung(d: dict) -> dict:
        """Zuerst nur der Augenblick, denn den fragt die offene Seite alle paar Sekunden ab. Der Rest kommt auf Wunsch dazu."""
        aus: dict[str, Any] = {"jetzt": last.jetzt()}
        if stunden := float(d.get("stunden") or 0):
            platz = speicher.bestand()
            aus.update(last.verlauf(min(max(1.0, stunden), 24 * 366)), platz={k: platz[f"bytes_{k}"] for k in ("suchmodell", "suchindex", "verlauf", "notizen", "bilder")})
        return aus

    def haus_jetzt(_: dict) -> None:
        if not speicher.einst.haus_uebernehmen:
            raise Ablehnung("Die Übernahme aus Home Assistant ist in den Einstellungen der App ausgeschaltet.")
        speicher.haus_stand = {**speicher.haus_stand, "zustand": "wartet", "erzwingen": True}
        (LAUF / "app").mkdir(parents=True, exist_ok=True)
        (LAUF / "app" / "haus-bitte").touch()

    def tun(arbeit: Callable[[dict], Any]) -> Callable[[dict], dict]:
        def f(d: dict) -> dict:
            ergebnis = arbeit(d)
            if isinstance(ergebnis, Notiz):
                return _ganz(speicher, ergebnis)
            return {"pfad": ergebnis} if isinstance(ergebnis, str) else {"ok": True}
        return f

    def ki_entfernen(d: dict) -> None:
        ki = zugaenge.holen(str(d["id"]))
        zugaenge.entfernen(str(d["id"]))
        if ki:
            logbuch.vergessen(ki.name)

    def code(d: dict) -> dict:
        wert, sekunden = zugaenge.code_erzeugen(str(d["rolle"]), str(d.get("bereich") or "alles"), bool(d.get("andere")))
        return {"code": wert, "minuten": sekunden // 60}

    def schluessel(d: dict) -> dict:
        zugang, wert = zugaenge.schluessel_anlegen(str(d.get("name", "")), str(d["rolle"]), str(d.get("bereich") or "alles"))
        zugaenge.notieren(zugang.name, "Verbunden", ROLLEN[zugang.rolle], zugang=zugang.id)
        return {"name": zugang.name, "schluessel": wert}

    aktionen: dict[str, Callable[[dict], dict]] = {
        "ueberblick": ueberblick, "neues": neues, "suchen": suchen, "liste": liste, "verlauf": verlauf, "karte": karte, "unterschied": unterschied, "kis": kis,
        "notiz": oeffnen, "bilder": bilder, "tage": lambda _: {"tage": speicher.tage()},
        "vorschau": lambda d: speicher.ruecksetzen_ansehen(str(d["punkt"])) if d.get("punkt") else speicher.ruecknahme_ansehen(str(d.get("wer") or ""), str(d.get("tag") or "")),
        "zuruecknehmen": lambda d: speicher.zuruecknehmen(str(d["marke"]), str(d.get("wer") or ""), str(d.get("tag") or "")),
        "bild_loeschen": tun(lambda d: speicher.bild_loeschen(str(d["pfad"]), str(d["id"]))),
        "bild_beschreiben": tun(lambda d: speicher.bild_beschreiben(str(d["pfad"]), str(d["id"]), str(d.get("was") or ""))),
        "vertraulich": tun(lambda d: speicher.vertraulich_setzen(str(d["pfad"]), bool(d["ja"]))),
        "merken": tun(lambda d: speicher.selbst_merken(str(d["text"]), str(d.get("art") or "wissen"), d.get("ablauf") or None,
                                                       d.get("gehoert_zu") or None)),
        "aendern": tun(lambda d: speicher.selbst_aendern(str(d["pfad"]), str(d["version"]), str(d["inhalt"]), d.get("titel"),
                                                         d.get("art"), d.get("ablauf") or None, d.get("kurz"))),
        "archivieren": tun(lambda d: speicher.archivieren(str(d["pfad"]), str(d["version"]), "vom Besitzer archiviert", "Besitzer")),
        "bestaetigen": tun(lambda d: speicher.selbst_bestaetigen(str(d["pfad"]))),
        "uebernehmen": tun(lambda d: speicher.uebernehmen(str(d["pfad"]))),
        "ablehnen": tun(lambda d: speicher.ablehnen(str(d["pfad"]))),
        "zurueckholen": tun(lambda d: speicher.zurueckholen(str(d["pfad"]))),
        "behalten": tun(lambda d: speicher.behalten(str(d["pfad"]), bool(d["dauerhaft"]))),
        "loeschen": tun(lambda d: speicher.loeschen(str(d["pfad"]))),
        "rueckgaengig": tun(lambda d: speicher.rueckgaengig(str(d["id"]))),
        "punkt": tun(lambda d: speicher.sicherungspunkt(str(d.get("name", "")))),
        "zuruecksetzen": tun(lambda d: speicher.zuruecksetzen(str(d["punkt"]), str(d["marke"]))),
        "regeln": lambda _: speicher.regeln(),
        "regeln_setzen": tun(lambda d: speicher.regeln_setzen(str(d["name"]), str(d["text"]))),
        "luecken": luecken, "luecke_weg": tun(lambda d: logbuch.abhaken(str(d["frage"]))),
        "code": code, "schluessel": schluessel, "statistik": statistik, "systemlast": auslastung, "haus_jetzt": tun(haus_jetzt),
        "ki_recht": tun(lambda d: zugaenge.rolle_setzen(str(d["id"]), str(d["rolle"]))),
        "freigeben": tun(lambda d: zugaenge.freigeben(str(d["gruppe"]), bool(d["ja"]))),
        "ki_bereich": tun(lambda d: zugaenge.bereich_setzen(str(d["id"]), str(d["bereich"]))),
        "ki_sperren": tun(lambda d: zugaenge.sperren(str(d["id"]), bool(d["gesperrt"]))),
        "ki_entfernen": tun(ki_entfernen),
    }

    def schaltung(name: str, d: dict) -> str:
        """Ein Satz fürs Protokoll, wenn auf der Seite an Rechten gedreht oder viel auf einmal zurückgenommen wird. Muss vor der Änderung laufen, sonst fehlt der Name."""
        ki = next((z.name for z in zugaenge.alle() if z.id == d.get("id")), "Eine KI")
        worin = " und ".join(filter(None, (f"alles von {d['wer']}" if d.get("wer") else "", f"den Tag {d['tag']}" if d.get("tag") else "")))
        return {"zuruecksetzen": lambda: f"BobNet auf „{speicher.punktname(str(d['punkt']))}“ zurückgesetzt", "zuruecknehmen": lambda: f"Zurückgenommen: {worin}",
                "ki_recht": lambda: f"{ki}: {ROLLEN[d['rolle']]}", "ki_bereich": lambda: f"{ki}: {BEREICHE[d['bereich']]}",
                "ki_sperren": lambda: f"{ki}: {'gesperrt' if d['gesperrt'] else 'entsperrt'}", "ki_entfernen": lambda: f"{ki}: entfernt",
                "freigeben": lambda: f"Auswahl für fremde KIs: „{HAUSGRUPPEN.get(str(d['gruppe']), str(d['gruppe']))}“ {'dazu' if d['ja'] else 'weg'}",
                "code": lambda: f"Code für eine neue KI erzeugt ({ROLLEN[d['rolle']]}, {BEREICHE[d.get('bereich') or 'alles']})",
                "schluessel": lambda: f"Schlüssel für „{str(d.get('name', ''))[:40]}“ erzeugt ({ROLLEN[d['rolle']]})"}[name]()

    async def api(request: Request) -> Response:
        # Der eigene Kopf verhindert, dass fremde Webseiten Aktionen auslösen.
        if request.headers.get("x-bobnet") != "1":
            return JSONResponse({"fehler": "Ungültige Anfrage."}, 403)
        aktion = aktionen.get(request.path_params["aktion"])
        if not aktion:
            return JSONResponse({"fehler": "Das gibt es nicht."}, 404)
        try:
            daten = json.loads(await request.body() or b"{}")
            if not request.headers.get("user-agent", "").startswith("Mozilla/"):
                name = request.path_params["aktion"]
                if name not in NUR_NACHSEHEN:
                    zugaenge.notieren(OHNE_BROWSER, name, ergebnis="abgewiesen: wollte an deiner Stelle etwas ändern")
                    return JSONResponse({"fehler": "Diese Seite gehört dem Besitzer. Ohne Browser kannst du hier nur nachsehen. "
                                                   "Zum Schreiben nimm deinen eigenen BobNet-Zugang."}, 403)
                daten["_ohne_browser"] = True
                if name in ("suchen", "notiz", "liste", "punkt"):
                    zugaenge.notieren(OHNE_BROWSER, "Nachgesehen", str(daten.get("frage") or daten.get("pfad") or name))
            elif request.path_params["aktion"] == "neues":
                await abwarten(str(daten.get("marke") or ""))
            satz_dazu = schaltung(request.path_params["aktion"], daten) if request.path_params["aktion"] in SCHALTER else ""
            antwort = await asyncio.to_thread(aktion, daten)
            if satz_dazu:
                # Den Namen setzt Home Assistant selbst, der Browser kann ihn nicht mitschicken.
                konto = request.headers.get("x-remote-user-display-name") or request.headers.get("x-remote-user-name") or ""
                konto = konto.encode("latin-1", "replace").decode("utf-8", "replace")
                zugaenge.notieren(konto or "unbekanntes Konto", EINGESTELLT, satz_dazu)
            return JSONResponse(antwort, headers={"Cache-Control": "no-store"})
        except (Ablehnung, KeyError, ValueError) as fehler:
            text = str(fehler) if isinstance(fehler, (Ablehnung, ValueError)) and not isinstance(fehler, json.JSONDecodeError) else "Angaben fehlen."
            return JSONResponse({"fehler": text}, 400)
        except Exception:
            log.exception("Aktion fehlgeschlagen")
            return JSONResponse({"fehler": "Das hat nicht geklappt. Im Protokoll der App steht der Grund."}, 500)

    async def bild_hochladen(request: Request) -> Response:
        """Ein Bild vom Handy oder Rechner des Besitzers, gleich an eine Notiz gehängt."""
        if request.headers.get("x-bobnet") != "1" or not request.headers.get("user-agent", "").startswith("Mozilla/"):
            return JSONResponse({"fehler": "Bilder kannst du nur im Browser hochladen."}, 403)
        if int(request.headers.get("content-length") or MAX_BYTES * 2) > MAX_BYTES + 100_000:
            return JSONResponse({"fehler": f"Das Bild ist zu groß. Erlaubt sind {MAX_BYTES // 1_000_000} MB."}, 413)
        try:
            formular = await request.form(max_files=1, max_fields=5)
            datei_ = formular.get("bild")
            if datei_ is None or isinstance(datei_, str):
                raise Ablehnung("Es kam kein Bild an.")
            n = await asyncio.to_thread(speicher.bild_anhaengen, str(formular.get("pfad", "")), await datei_.read(), str(formular.get("was", "")), "Besitzer", True)
            return JSONResponse(await asyncio.to_thread(_ganz, speicher, n), headers={"Cache-Control": "no-store"})
        except Ablehnung as fehler:
            return JSONResponse({"fehler": str(fehler)}, 400)
        except Exception:
            log.exception("Bild nicht übernommen")
            return JSONResponse({"fehler": "Das Bild kam nicht an. Versuch es noch einmal."}, 500)

    async def bild_zeigen(request: Request) -> Response:
        pfad = speicher.bildablage.datei(request.path_params["kennung"])
        if not pfad:
            return JSONResponse({"fehler": "Dieses Bild gibt es nicht mehr."}, 404)
        return FileResponse(pfad, media_type="image/webp", headers={"Cache-Control": "private, max-age=31536000, immutable", "X-Content-Type-Options": "nosniff",
                                                                    "Content-Security-Policy": "default-src 'none'; sandbox"})

    async def datei(request: Request) -> Response:
        name = request.path_params.get("name") or "index.html"
        if name not in ("index.html", "stil.css", "app.js", "schrift.woff2"):
            return JSONResponse({"fehler": "Das gibt es nicht."}, 404)
        return FileResponse(OBERFLAECHE / name, headers={
            "Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; "
                                       "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'self'"})

    return NurIngress(Starlette(routes=[
        Route("/api/bild_hochladen", bild_hochladen, methods=["POST"]), Route("/bild/{kennung}", bild_zeigen),
        Route("/api/{aktion}", api, methods=["POST"]), Route("/", datei), Route("/{name}", datei),
    ]))


