"""Systemlast: wie viel der Rechner zu tun hat und was BobNet davon braucht.

Liest nur, was jeder Container ohnehin über seinen Rechner sehen kann. Zusatzrechte sind dafür nicht nötig.
Gibt es einen Wert auf diesem System nicht, bleibt er leer, statt geraten zu werden.
"""
from __future__ import annotations

import shutil
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any

from logbuch import Logbuch

FACH_S = 300  # Aufgehoben wird alle fünf Minuten ein Mittelwert,
FEIN_S = 3 * 86400  # nach drei Tagen nur noch einer je Stunde
AUFHEBEN_S = 400 * 86400  # und nach gut einem Jahr keiner mehr.
FELDER = ("cpu", "ram", "platte", "eigen_cpu", "eigen_ram")
_PUNKTE = 170  # Mehr zeigt das Diagramm nicht, feiner lässt es sich auf keinem Bildschirm ablesen.


def _zahlen(datei: Path) -> dict[str, int]:
    """Zeilen der Form „Name Zahl“, etwa aus memory.stat, cpu.stat oder /proc/meminfo."""
    aus = {}
    for zeile in datei.read_text("ascii", "replace").splitlines():
        teile = zeile.replace(":", " ").split()
        if len(teile) > 1 and teile[1].isdigit():
            aus[teile[0]] = int(teile[1])
    return aus


class Systemlast:
    def __init__(self, logbuch: Logbuch, daten: Path, proc: Path = Path("/proc"), cgroup: Path = Path("/sys/fs/cgroup")) -> None:
        self.logbuch, self.daten, self.proc, self.cgroup = logbuch, daten, proc, cgroup
        self._sperre = threading.Lock()
        self._proben: deque[dict[str, float | None]] = deque([self._zaehler()], maxlen=40)
        self._minute = self._proben[0]
        self._fach: list[dict[str, Any]] = []

    # --- Ablesen ---------------------------------------------------------------------------------

    def _zaehler(self) -> dict[str, float | None]:
        """Zählerstände. Erst der Abstand zwischen zwei davon ergibt eine Auslastung."""
        z: dict[str, float | None] = {"zeit": time.monotonic(), "gesamt": None, "belegt": None, "eigen": None, "kerne": None}
        try:
            zeilen = (self.proc / "stat").read_text("ascii", "replace").splitlines()
            werte = [int(w) for w in zeilen[0].split()[1:9]]  # Gastzeit steckt schon in „user“
            z.update(gesamt=sum(werte), belegt=sum(werte) - werte[3] - werte[4], kerne=sum(s.startswith("cpu") for s in zeilen) - 1)
        except (OSError, ValueError, IndexError):
            pass
        for lesen in (lambda: _zahlen(self.cgroup / "cpu.stat")["usage_usec"] / 1e6, lambda: int((self.cgroup / "cpuacct" / "cpuacct.usage").read_text()) / 1e9):
            try:
                z["eigen"] = lesen()
                break
            except (OSError, ValueError, KeyError):
                continue
        return z

    @staticmethod
    def _anteil(alt: dict[str, float | None], neu: dict[str, float | None]) -> dict[str, float | None]:
        """Auslastung zwischen zwei Zählerständen in Prozent des ganzen Rechners, für beide im selben Maß."""
        def grenzen(wert: float) -> float:
            return round(min(100.0, max(0.0, wert)), 2)

        aus: dict[str, float | None] = {"cpu": None, "eigen_cpu": None}
        if None not in (alt["gesamt"], neu["gesamt"]) and neu["gesamt"] > alt["gesamt"]:  # type: ignore[operator]
            aus["cpu"] = grenzen((neu["belegt"] - alt["belegt"]) / (neu["gesamt"] - alt["gesamt"]) * 100)  # type: ignore[operator]
        sekunden = neu["zeit"] - alt["zeit"]  # type: ignore[operator]
        if None not in (alt["eigen"], neu["eigen"]) and neu["kerne"] and sekunden > 0:
            aus["eigen_cpu"] = grenzen((neu["eigen"] - alt["eigen"]) / (sekunden * neu["kerne"]) * 100)  # type: ignore[operator]
            if aus["cpu"] is not None:
                aus["eigen_cpu"] = min(aus["eigen_cpu"], aus["cpu"])  # Die Zähler ticken verschieden fein, mehr als der ganze Rechner geht nicht
        return aus

    def _speicher(self) -> dict[str, int | None]:
        aus: dict[str, int | None] = dict.fromkeys(("ram", "ram_gesamt", "eigen_ram", "platte", "platte_gesamt", "platte_frei"))
        try:
            m = _zahlen(self.proc / "meminfo")
            aus.update(ram_gesamt=m["MemTotal"] * 1024, ram=(m["MemTotal"] - m["MemAvailable"]) * 1024)
        except (OSError, KeyError):
            pass
        # Zwischengespeicherte Dateien zählen nicht mit, die gibt Linux bei Bedarf sofort wieder her. So rechnet auch Home Assistant.
        for ordner, belegt, puffer in ((self.cgroup, "memory.current", "inactive_file"), (self.cgroup / "memory", "memory.usage_in_bytes", "total_inactive_file")):
            try:
                aus["eigen_ram"] = max(0, int((ordner / belegt).read_text()) - _zahlen(ordner / "memory.stat").get(puffer, 0))
                break
            except (OSError, ValueError):
                continue
        try:
            p = shutil.disk_usage(self.daten)
            aus.update(platte=p.used, platte_gesamt=p.total, platte_frei=p.free)
        except OSError:
            pass
        return aus

    def jetzt(self) -> dict[str, Any]:
        """Der Stand in diesem Moment, gemittelt über die letzten Sekunden."""
        with self._sperre:
            neu = self._zaehler()
            alt = next((z for z in reversed(self._proben) if neu["zeit"] - z["zeit"] >= 3), self._proben[0])  # type: ignore[operator]
            self._proben.append(neu)
        return {"zeit": int(time.time()), **self._anteil(alt, neu), **self._speicher()}

    # --- Aufheben --------------------------------------------------------------------------------

    def messen(self) -> None:
        """Einmal je Minute. Geschrieben wird nur alle fünf Minuten, das schont die Platte."""
        with self._sperre:
            neu, fach = self._zaehler(), int(time.time()) // FACH_S * FACH_S
            if self._fach and self._fach[0]["fach"] != fach:
                self._ablegen()
            self._fach.append({"fach": fach, **self._anteil(self._minute, neu), **self._speicher()})
            self._minute = neu
            self._proben.append(neu)

    def _ablegen(self) -> None:
        def mittel(feld: str) -> float | None:
            da = [m[feld] for m in self._fach if m[feld] is not None]
            return round(sum(da) / len(da), 2) if da else None

        if self._fach:
            self.logbuch._x("INSERT OR REPLACE INTO systemlast(zeit,cpu,ram,platte,eigen_cpu,eigen_ram,cpu_spitze) VALUES(?,?,?,?,?,?,?)", self._fach[0]["fach"],
                            *(mittel(f) for f in FELDER), max((m["cpu"] for m in self._fach if m["cpu"] is not None), default=None))
            self._fach = []

    def schliessen(self) -> None:
        with self._sperre:
            self._ablegen()

    def aufraeumen(self) -> None:
        """Täglich: Älteres auf Stundenwerte verdichten, sehr Altes löschen."""
        jetzt = int(time.time())
        grenze = (jetzt - FEIN_S) // 3600 * 3600
        mittel = ",".join(f"AVG({f})" for f in FELDER)
        with self.logbuch._sperre:
            self.logbuch._x("BEGIN")
            try:
                stunden = self.logbuch._x(f"SELECT zeit/3600*3600,{mittel},MAX(cpu_spitze) FROM systemlast WHERE zeit<? GROUP BY 1", grenze)
                self.logbuch._x("DELETE FROM systemlast WHERE zeit<?", grenze)
                for s in stunden:
                    if s[0] >= jetzt - AUFHEBEN_S:
                        self.logbuch._x(f"INSERT INTO systemlast(zeit,{','.join(FELDER)},cpu_spitze) VALUES(?,?,?,?,?,?,?)", *s)
                self.logbuch._x("COMMIT")
            except Exception:
                self.logbuch._x("ROLLBACK")
                raise

    def verlauf(self, stunden: float) -> dict[str, Any]:
        """Mittelwerte in gleich langen Schritten, dazu die höchste Minute des Prozessors in jedem Schritt."""
        ab = int(time.time() - stunden * 3600)
        erster = self.logbuch._x("SELECT MIN(zeit) FROM systemlast WHERE zeit>=?", ab)[0][0] or time.time()
        # Gibt es erst seit Kurzem Werte, zählt deren Spanne. Sonst bestünde ein Monat am ersten Tag aus einem einzigen Punkt.
        schritt = next((s for s in (300, 600, 1800, 3600, 7200, 14400, 43200, 86400) if (time.time() - erster) / s <= _PUNKTE), 86400 * 3)
        mittel = ",".join(f"AVG({f}) AS {f}" for f in FELDER)
        zeilen = self.logbuch._x(f"SELECT zeit/?*? AS zeit,{mittel},MAX(cpu_spitze) AS cpu_spitze FROM systemlast WHERE zeit>=? GROUP BY 1 ORDER BY 1",
                                 schritt, schritt, ab)
        return {"schritt": schritt, "punkte": [{k: round(z[k], 2) if isinstance(z[k], float) else z[k] for k in z.keys()} for z in zeilen]}  # noqa: SIM118
