"""Debug-Log: was die KIs tun, wie schnell es geht und was schiefläuft.

Bleibt auf dem Gerät. Notiztexte und Zugangsdaten stehen nie darin, Suchtexte löschen sich nach kurzer Zeit.
"""
from __future__ import annotations

import itertools
import json
import re
import sqlite3
import threading
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from pruefung import GEHEIM, geheimnis

GRENZE = 50_000
WERKZEUGE_LESEN = ("start", "suchen", "lesen", "verwalten: liste", "verwalten: dubletten", "verwalten: veraltete", "verwalten: auswertung",
                   "verwalten: offene_fragen")
ABLAUF = "Ablauf: "  # So beginnt der Grund, wenn eine KI einen Pflichtschritt ausgelassen hat.
OHNE_START = f"{ABLAUF}ohne „start“"
ATEMZUG_S = 0.7
ZURUECK_GRUND = "Der Besitzer hatte diesen Eintrag zurückgenommen, nachgefragt"
ZURUECK_S = 3 * 86400  # So lange erfährt eine KI, dass der Besitzer etwas von ihr zurückgenommen hat.
AUSGELASSEN = {"ohne „start“": "Regeln und Einstieg nicht gelesen", "ohne Suche": "nicht nachgesehen, ob es das schon gibt"}
ZEICHEN_JE_TOKEN = 3  # vorsichtige Schätzung für deutschen Text


def _stufe(werte: list[float], anteil: float) -> float | None:
    return round(sorted(werte)[min(len(werte) - 1, int(len(werte) * anteil))], 1) if werte else None


class Logbuch:
    def __init__(self, datei: Path, log_tage: int = 90, suchtexte_tage: int = 14) -> None:
        datei.parent.mkdir(parents=True, exist_ok=True)
        self.log_tage, self.suchtexte_tage = log_tage, suchtexte_tage
        self._sperre = threading.RLock()
        self.takt = 0  # zählt mit, damit die offene Seite merkt, dass etwas passiert ist
        self._db = sqlite3.connect(datei, check_same_thread=False, isolation_level=None)
        self._db.row_factory = sqlite3.Row
        self._db.executescript("""
            PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL; PRAGMA secure_delete=ON;
            CREATE TABLE IF NOT EXISTS log(nr INTEGER PRIMARY KEY AUTOINCREMENT, zeit REAL, wer TEXT, projekt TEXT, werkzeug TEXT,
                ms REAL, ergebnis TEXT, grund TEXT, treffer INTEGER, woertlich INTEGER, pfade TEXT, frage TEXT, suche TEXT,
                zeichen INTEGER DEFAULT 0, zeichen_rein INTEGER DEFAULT 0);
            CREATE INDEX IF NOT EXISTS log_zeit ON log(zeit);
            CREATE TABLE IF NOT EXISTS tag(tag TEXT PRIMARY KEY, daten TEXT);
            CREATE TABLE IF NOT EXISTS systemlast(zeit INTEGER PRIMARY KEY, cpu REAL, ram REAL, platte REAL, eigen_cpu REAL, eigen_ram REAL, cpu_spitze REAL);
            CREATE TABLE IF NOT EXISTS abgehakt(frage TEXT PRIMARY KEY, zeit REAL);
            CREATE TABLE IF NOT EXISTS quittiert(frage TEXT PRIMARY KEY, zeit REAL, wer TEXT, pfad TEXT);
            CREATE TABLE IF NOT EXISTS zurueck(nr INTEGER PRIMARY KEY AUTOINCREMENT, zeit REAL, wer TEXT, titel TEXT, anlass TEXT, gesagt TEXT DEFAULT '[]');
        """)
        for z in self._x("SELECT nr, frage, grund, pfade FROM log WHERE frage!='' OR grund!='' OR pfade!='[]'"):  # aus der Zeit vor dieser Prüfung
            alt = (z["frage"] or "", z["grund"] or "", json.loads(z["pfade"] or "[]"))
            if (neu := self._ohne_geheimnis(*alt)) != alt:
                self._x("UPDATE log SET frage=?, grund=?, pfade=? WHERE nr=?", neu[0], neu[1], json.dumps(neu[2], ensure_ascii=False), z["nr"])
        self.aufraeumen()

    def _x(self, sql: str, *werte: object) -> list[sqlite3.Row]:
        with self._sperre:
            return self._db.execute(sql, werte).fetchall()

    def eintragen(self, wer: str, werkzeug: str, ms: float, *, ergebnis: str = "ok", grund: str = "", projekt: str = "",
                  treffer: int | None = None, woertlich: int | None = None, pfade: list[str] | None = None, frage: str = "",
                  suche: str = "", zeichen: int = 0, zeichen_rein: int = 0) -> None:
        """„zeichen“ ist die an die KI ausgelieferte Textmenge, „zeichen_rein“ die von ihr geschickte."""
        frage, grund, pfade = self._ohne_geheimnis(frage, grund, pfade or [])
        self._x("INSERT INTO log(zeit,wer,projekt,werkzeug,ms,ergebnis,grund,treffer,woertlich,pfade,frage,suche,zeichen,zeichen_rein) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", time.time(), wer[:60], projekt[:60], werkzeug[:40], round(ms, 1), ergebnis, grund[:300],
                treffer, woertlich, json.dumps((pfade or [])[:15], ensure_ascii=False), frage[:300], suche, zeichen, zeichen_rein)
        self.takt += 1

    @staticmethod
    def _ohne_geheimnis(frage: str, grund: str, pfade: list[str]) -> tuple[str, str, list[str]]:
        """Wer nach einem Passwort sucht oder eins in den Titel schreibt, soll es hier nicht hinterlassen."""
        return "" if geheimnis(frage) else frage, GEHEIM if geheimnis(grund) else grund, [GEHEIM if geheimnis(p) else p for p in pfade]

    def starts(self, wer: str, seit: float) -> set[str]:
        """Für welche Projekte hat dieser Zugang seither die Regeln bekommen? "" = ohne Angabe.
        Auch die Absage „ohne start“ zählt, denn sie enthält die Regeln. Nur nicht im selben Atemzug, sonst hat sie niemand gelesen."""
        return {z["projekt"] for z in self._x("SELECT DISTINCT projekt FROM log WHERE zeit>=? AND wer=? AND ((werkzeug='start' AND ergebnis='ok') OR (grund=? AND zeit<=?))",
                                              seit, wer[:60], OHNE_START, time.time() - ATEMZUG_S)}

    def eben_belehrt(self, wer: str, seit: float) -> bool:
        """Hat dieser Zugang die Regeln gerade erst mit einer Absage bekommen? Dann nicht noch einmal schicken, das kostet nur Text."""
        return bool(self._x("SELECT 1 FROM log WHERE zeit>=? AND wer=? AND grund=? LIMIT 1", max(seit, time.time() - 600), wer[:60], OHNE_START))

    def geschrieben(self, wer: str, seit: float) -> int:
        """Gelungene Schreibzugriffe, für die Obergrenze je Stunde."""
        return self._x("SELECT COUNT(*) AS n FROM log WHERE zeit>=? AND wer=? AND ergebnis='ok' AND werkzeug NOT IN "
                       f"({','.join('?' * len(WERKZEUGE_LESEN))})", seit, wer[:60], *WERKZEUGE_LESEN)[0]["n"]

    def luecken(self) -> list[dict[str, Any]]:
        """Wonach KIs vergeblich gesucht haben. Keine Lücke ist es, wenn dieselbe KI gleich danach einen der Treffer öffnet,
        mit ähnlichen Worten doch noch fündig wird oder es selbst einträgt."""
        zeilen = self._x("SELECT * FROM log WHERE zeit>=? AND ergebnis='ok' ORDER BY nr", time.time() - self.suchtexte_tage * 86400)
        weg = {z["frage"] for z in self._x("SELECT frage FROM abgehakt")}
        beantwortet = {z["frage"]: z["zeit"] for z in self._x("SELECT frage, zeit FROM quittiert")}  # sucht danach wieder jemand vergeblich, zählt es neu
        worte = lambda text: set(re.findall(r"\w{3,}", (text or "").casefold()))  # noqa: E731
        aus: dict[str, dict[str, Any]] = {}
        je_ki: dict[str, list[sqlite3.Row]] = defaultdict(list)
        for z in zeilen:
            je_ki[z["wer"]].append(z)
        for reihe in je_ki.values():
            for i, z in enumerate(reihe):
                frage = " ".join((z["frage"] or "").split())
                if z["werkzeug"] != "suchen" or z["woertlich"] or not frage or frage in weg or z["zeit"] <= beantwortet.get(frage.casefold(), 0):
                    continue
                treffer = set(json.loads(z["pfade"] or "[]"))
                geklaert = any(
                    (d["werkzeug"] == "lesen" and treffer & set(json.loads(d["pfade"] or "[]")))
                    or (d["werkzeug"] == "suchen" and d["woertlich"] and worte(d["frage"]) & worte(frage)) or d["werkzeug"] in ("merken", "aendern")
                    for d in itertools.takewhile(lambda d, bis=z["zeit"] + 600: d["zeit"] < bis, reihe[i + 1:]))
                umformuliert = any(x["wer"] == z["wer"] and z["zeit"] - x["zeit"] < 600 and worte(x["frage"]) & worte(frage) for x in aus.values())
                if not geklaert and not umformuliert:
                    aus[frage.casefold()] = {"frage": frage, "wer": z["wer"], "projekt": z["projekt"], "zeit": z["zeit"]}
        return sorted(aus.values(), key=lambda x: -x["zeit"])

    def schon_vergeblich(self, wer: str, projekt: str, frage: str) -> float | None:
        """Hat diese KI heute schon einmal danach gesucht, nichts gefunden und seither nichts eingetragen? Dann wann."""
        worte = lambda text: set(re.findall(r"\w{4,}", (text or "").casefold()))  # noqa: E731
        jetzt, gesucht = time.time(), worte(frage)
        for z in self._x("SELECT * FROM log WHERE zeit>=? AND wer=? AND ergebnis='ok' ORDER BY nr DESC LIMIT 300", jetzt - 86400, wer[:60]):
            if z["werkzeug"] not in WERKZEUGE_LESEN and (not projekt or not z["projekt"] or z["projekt"] == projekt[:60]):
                return None
            gleich = gesucht & (davor := worte(z["frage"]))
            if z["werkzeug"] == "suchen" and not z["woertlich"] and jetzt - z["zeit"] > 90 and gleich and len(gleich) * 2 >= min(len(gesucht), len(davor)):
                return float(z["zeit"])
        return None

    def offene_absage(self, wer: str, projekt: str) -> dict[str, Any] | None:
        """Wollte diese KI im selben Projekt zuletzt etwas eintragen, wurde abgewiesen und hat es nicht noch einmal versucht?"""
        zeilen = self._x("SELECT * FROM log WHERE zeit>=? AND wer=? AND projekt=? AND werkzeug IN ('merken','aendern') ORDER BY nr DESC LIMIT 1",
                         time.time() - 3 * 3600, wer[:60], projekt[:60])
        if not zeilen or zeilen[0]["ergebnis"] == "ok" or (zeilen[0]["grund"] or "").startswith(("Abgelehnt:", ZURUECK_GRUND, "kein Recht", "Nur der Besitzer:")):
            return None  # Passwörter, Zurückgenommenes und eigene Texte des Besitzers soll sie gerade nicht noch einmal schicken
        return {"nr": zeilen[0]["nr"], "zeit": zeilen[0]["zeit"], "worum": (json.loads(zeilen[0]["pfade"] or "[]") or ["ohne Titel"])[0]}

    def _gespraeche(self, tage: float) -> list[dict[str, Any]]:
        """BobNet kennt keine Gespräche. Als eins gilt: dieselbe KI, dasselbe Projekt, keine Pause über zwei Stunden."""
        offen: dict[tuple[str, str], dict[str, Any]] = {}
        zuletzt: dict[str, tuple[float, str]] = {}
        alle: list[dict[str, Any]] = []
        for z in self._x("SELECT * FROM log WHERE zeit>=? AND wer!='Anschluss' ORDER BY nr", time.time() - tage * 86400):
            zeit, projekt = zuletzt.get(z["wer"], (0.0, ""))
            projekt = z["projekt"] or (projekt if z["zeit"] - zeit < 1800 else "")  # nicht jeder Aufruf nennt das Projekt
            zuletzt[z["wer"]] = (z["zeit"], projekt)
            g = offen.get((z["wer"], projekt))
            if not g or z["zeit"] - g["zeit"] > 7200:
                g = offen[(z["wer"], projekt)] = {"wer": z["wer"], "projekt": projekt, "gesucht": [], "geschrieben": 0, "abgewiesen": 0, "gelesen": 0}
                alle.append(g)
            g["zeit"] = z["zeit"]
            if z["werkzeug"] not in WERKZEUGE_LESEN:
                g["geschrieben" if z["ergebnis"] == "ok" else "abgewiesen"] += 1
            elif z["werkzeug"] in ("suchen", "lesen"):
                g["gelesen"] += 1
                if z["frage"] and z["frage"] not in g["gesucht"]:
                    g["gesucht"].append(z["frage"])
        return [g for g in alle if g["gelesen"] or g["geschrieben"] or g["abgewiesen"]]

    def nur_nachgesehen(self, tage: float = 3) -> list[dict[str, Any]]:
        """Gespräche, in denen eine KI gelesen, aber nichts eingetragen hat. Oft ist das richtig so, der Besitzer soll es nur sehen können."""
        return [{**g, "gesucht": g["gesucht"][:2]} for g in sorted(self._gespraeche(tage), key=lambda g: -g["zeit"]) if not g["geschrieben"]]

    def regeltreue(self, tage: float = 7) -> dict[str, dict[str, int]]:
        """Was das Protokoll wirklich belegt, je KI: Regeln gelesen vor dem Eintragen, gesucht vor neuen Notizen, Verbotenes versucht."""
        aus: dict[str, Counter[str]] = defaultdict(Counter)
        start: dict[str, float] = {}
        suche: dict[str, float] = {}
        jetzt = time.time()
        for z in self._x("SELECT * FROM log WHERE zeit>=? AND wer!='Anschluss' ORDER BY nr", jetzt - (tage + 1) * 86400):
            wer, ok, grund, zaehlt = z["wer"], z["ergebnis"] == "ok", z["grund"] or "", z["zeit"] >= jetzt - tage * 86400
            c = aus[wer]
            if z["werkzeug"] == "start" and ok:
                start[wer] = z["zeit"]
            elif z["werkzeug"] == "suchen" and ok:
                suche[wer] = z["zeit"]
            elif z["werkzeug"] not in WERKZEUGE_LESEN and zaehlt:
                if ok or grund == OHNE_START:
                    c["eintraege"] += 1
                    c["mit_regeln"] += ok and z["zeit"] - start.get(wer, 0) < 86400
                if z["werkzeug"] == "merken" and (ok or grund.startswith(f"{ABLAUF}ohne Suche")):
                    c["neue"] += 1
                    c["mit_suche"] += ok and "ohne Suche" not in grund and z["zeit"] - suche.get(wer, 0) < 10800
                c["verboten"] += grund.startswith("Abgelehnt:")
            if grund == OHNE_START:
                start[wer] = z["zeit"]  # Die Absage enthält die Regeln
        for g in self._gespraeche(tage):
            aus[g["wer"]]["gespraeche"] += 1
            aus[g["wer"]]["nur_nachgesehen"] += not g["geschrieben"]
        felder = ("eintraege", "mit_regeln", "neue", "mit_suche", "verboten", "gespraeche", "nur_nachgesehen")
        return {wer: {f: int(c[f]) for f in felder} for wer, c in aus.items() if any(c.values())}

    def abhaken(self, frage: str) -> None:
        self._x("INSERT OR REPLACE INTO abgehakt VALUES(?,?)", " ".join(frage.split())[:300], time.time())

    def quittieren(self, frage: str, wer: str, pfad: str) -> None:
        self._x("INSERT OR REPLACE INTO quittiert VALUES(?,?,?,?)", " ".join(frage.split())[:300].casefold(), time.time(), wer[:60], pfad[:200])

    def eintraege(self) -> list[dict[str, Any]]:
        """Was KIs eingetragen oder geändert haben, so weit zurück, wie auch ihre Suchen aufgehoben werden."""
        return [{"zeit": z["zeit"], "wer": z["wer"], "pfad": (json.loads(z["pfade"] or "[]") or [""])[0]} for z in self._x(
            "SELECT zeit, wer, pfade FROM log WHERE zeit>=? AND ergebnis='ok' AND werkzeug IN ('merken','aendern')", time.time() - self.suchtexte_tage * 86400)]

    # --- Zurückgenommenes: Die KI hält es sonst weiter für gespeichert ---------------------------

    def zurueckgenommen(self, je: dict[str, list[str]], anlass: str, aufgehoben: str = "") -> None:
        """„je“: Titel der zurückgenommenen Einträge für jede KI. „aufgehoben“: eine frühere Rücknahme, die damit nicht mehr gilt."""
        with self._sperre:
            if aufgehoben:
                self._x("DELETE FROM zurueck WHERE anlass=?", aufgehoben)
            for wer, titel in je.items():
                for t in titel[:200]:
                    self._x("INSERT INTO zurueck(zeit,wer,titel,anlass) VALUES(?,?,?,?)", time.time(), wer[:60], t[:200], anlass)

    def vergessen(self, wer: str) -> None:
        """Der Zugang ist weg. Ein neuer mit demselben Namen soll weder dessen Anfragen noch dessen „start“ erben."""
        self._x("DELETE FROM zurueck WHERE wer=?", wer[:60])
        self._x("UPDATE log SET wer=? WHERE wer=?", f"{wer[:50]} (entfernt)", wer[:60])

    def noch_zu_sagen(self, wer: str, projekt: str) -> list[str]:
        """Was dieser KI in diesem Projekt noch niemand gesagt hat. In höchstens fünf Projekten, damit es nicht ewig nachhallt."""
        zeilen = self._x("SELECT titel, gesagt FROM zurueck WHERE wer=? AND zeit>? ORDER BY nr DESC", wer[:60], time.time() - ZURUECK_S)
        return list(dict.fromkeys(z["titel"] for z in zeilen if projekt.casefold() not in (g := json.loads(z["gesagt"])) and len(g) < 5))

    def gesagt(self, wer: str, projekt: str) -> None:
        with self._sperre:
            for z in self._x("SELECT nr, gesagt FROM zurueck WHERE wer=?", wer[:60]):
                if projekt.casefold() not in (g := json.loads(z["gesagt"])):
                    self._x("UPDATE zurueck SET gesagt=? WHERE nr=?", json.dumps([*g, projekt.casefold()], ensure_ascii=False), z["nr"])

    def wieder_da(self, wer: str, titel: str) -> None:
        """Die KI hat es neu eingetragen, weil der Besitzer es ihr noch einmal gesagt hat."""
        self._x("DELETE FROM zurueck WHERE wer=? AND titel=?", wer[:60], titel[:200])

    def aufraeumen(self) -> None:
        jetzt = time.time()
        self._x("DELETE FROM zurueck WHERE zeit < ?", jetzt - ZURUECK_S)
        self._x("DELETE FROM abgehakt WHERE zeit < ?", jetzt - self.suchtexte_tage * 86400)
        self._x("DELETE FROM quittiert WHERE zeit < ?", jetzt - self.suchtexte_tage * 86400)
        self._x("UPDATE log SET frage='' WHERE frage!='' AND zeit < ?", jetzt - self.suchtexte_tage * 86400)
        self._x("DELETE FROM log WHERE zeit < ? OR nr <= (SELECT MAX(nr) FROM log) - ?", jetzt - self.log_tage * 86400, GRENZE)

    def tagesstand(self, daten: dict[str, Any]) -> None:
        self._x("INSERT OR REPLACE INTO tag VALUES(?,?)", time.strftime("%Y-%m-%d"), json.dumps(daten, ensure_ascii=False))

    def tage(self, anzahl: int = 60) -> list[dict[str, Any]]:
        """Ein Eintrag je Tag, älteste zuerst, mit dem Zuwachs je Projekt gegenüber dem Vortag."""
        zeilen = [{"tag": z["tag"], **json.loads(z["daten"])} for z in self._x("SELECT * FROM tag ORDER BY tag DESC LIMIT ?", anzahl + 1)][::-1]
        for vorher, z in zip(zeilen, zeilen[1:], strict=False):
            z["zuwachs"] = {p: d for p, n in z["je_projekt"].items() if (d := n - vorher["je_projekt"].get(p, 0))}
        return zeilen[-anzahl:]

    def letzte(self, anzahl: int = 200) -> list[dict[str, Any]]:
        return [{**dict(z), "pfade": json.loads(z["pfade"] or "[]")} for z in self._x("SELECT * FROM log ORDER BY nr DESC LIMIT ?", anzahl)]

    def auswertung(self, stunden: float = 24 * 7) -> dict[str, Any]:
        """Zusammenfassung für den Besitzer und für die KI, die den Test auswertet."""
        zeilen = self._x("SELECT * FROM log WHERE zeit >= ? ORDER BY nr", time.time() - stunden * 3600)
        je_ki: dict[str, Counter] = defaultdict(Counter)
        je_projekt: dict[str, Counter] = defaultdict(Counter)
        dauer: dict[str, list[float]] = defaultdict(list)
        geoeffnet: Counter[str] = Counter()
        gefunden: Counter[str] = Counter()
        gruende: Counter[str] = Counter()
        leer: Counter[str] = Counter()
        aehnlich: Counter[str] = Counter()
        ausgelassen: Counter[tuple[str, str, str]] = Counter()
        fehler: list[dict[str, str]] = []
        for z in zeilen:
            art = "gelesen" if z["werkzeug"] in WERKZEUGE_LESEN else "geschrieben"
            for topf in (je_ki[z["wer"]], je_projekt[z["projekt"] or "ohne Angabe"]):
                topf["aufrufe"] += 1
                topf[art if z["ergebnis"] == "ok" else z["ergebnis"]] += 1
                topf["tokens_geschaetzt"] += (z["zeichen"] + z["zeichen_rein"]) // ZEICHEN_JE_TOKEN
            dauer[z["werkzeug"]].append(z["ms"])
            pfade = json.loads(z["pfade"] or "[]")
            if z["werkzeug"] == "lesen" and z["ergebnis"] == "ok":
                geoeffnet.update(pfade)
            if z["werkzeug"] == "suchen" and z["ergebnis"] == "ok":
                gefunden.update(pfade)
                text = z["frage"] or "(Suchtext schon gelöscht)"
                if not z["treffer"]:
                    leer[text] += 1
                elif not z["woertlich"]:
                    aehnlich[text] += 1
            if (z["grund"] or "").startswith(ABLAUF):
                ausgelassen[(z["wer"], z["projekt"] or "ohne Angabe", AUSGELASSEN.get(re.split(r"[.,]", z["grund"].removeprefix(ABLAUF))[0], "anderer Schritt"))] += 1
            elif z["ergebnis"] == "abgelehnt":
                gruende[f"{z['werkzeug']}: {z['grund'].removeprefix('Abgelehnt: ')}"] += 1
            elif z["ergebnis"] == "fehler":
                fehler.append({"zeit": time.strftime("%d.%m.%Y %H:%M", time.localtime(z["zeit"])), "werkzeug": z["werkzeug"],
                               "wer": z["wer"], "grund": z["grund"]})
        suchen = [z for z in zeilen if z["werkzeug"] == "suchen" and z["ergebnis"] == "ok"]
        return {
            "zeitraum_stunden": round(stunden, 1), "aufrufe": len(zeilen),
            "tokens_geschaetzt": {"an_die_kis": sum(z["zeichen"] for z in zeilen) // ZEICHEN_JE_TOKEN,
                                  "von_den_kis": sum(z["zeichen_rein"] for z in zeilen) // ZEICHEN_JE_TOKEN},
            "taeglich": self.tage(max(1, round(stunden / 24))),
            "suche": {"anzahl": len(suchen), "ohne_treffer": sum(leer.values()), "nur_aehnliches": sum(aehnlich.values()),
                      "ms_mitte": _stufe([z["ms"] for z in suchen], 0.5), "ms_95_prozent": _stufe([z["ms"] for z in suchen], 0.95),
                      "ms_langsamste": _stufe([z["ms"] for z in suchen], 1.0),
                      "mit_bedeutung": sum(z["suche"] == "aktiv" for z in suchen)},
            "je_ki": {k: dict(v) for k, v in je_ki.items()}, "je_projekt": {k: dict(v) for k, v in je_projekt.items()},
            "je_werkzeug": {k: {"anzahl": len(v), "ms_mitte": _stufe(v, 0.5), "ms_95_prozent": _stufe(v, 0.95)} for k, v in dauer.items()},
            "suchen_ohne_treffer": [{"frage": f, "anzahl": n} for f, n in leer.most_common(20)],
            "suchen_nur_aehnlich": [{"frage": f, "anzahl": n} for f, n in aehnlich.most_common(20)],
            "ablehnungen": [{"grund": g, "anzahl": n} for g, n in gruende.most_common(20)], "fehler": fehler[-20:],
            "regeln_ausgelassen": [{"wer": w, "projekt": p, "was": g, "anzahl": n} for (w, p, g), n in ausgelassen.most_common(20)],
            "oft_geoeffnet": [{"pfad": p, "anzahl": n} for p, n in geoeffnet.most_common(10)],
            "oft_gefunden": [{"pfad": p, "anzahl": n} for p, n in gefunden.most_common(10)],
        }

    def schliessen(self) -> None:
        with self._sperre:
            self._db.close()
