"""Elternprozess: legt Ordner an, gibt Rechte ab und hält die Dienste am Leben.

Nur dieser kleine Prozess läuft als root. Speicher, Tailscale und der Leseprozess für Home Assistant laufen als eigene,
rechtlose Benutzer. Den Zugang zu Home Assistant bekommt nur der Leseprozess, nie der Teil, mit dem die KIs reden.
"""
from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

from einstellungen import DATEN, KONFIG, LAUF, PORT_MCP, laden

APP, NETZ, HAUS = (1000, 1000), (1001, 1001), (1002, 1002)
HAUS_ALLE_S = 3600
SOCKET = LAUF / "netz" / "tailscaled.sock"


def melden(text: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} INFO start: {text}", flush=True)


def besitz(wurzel: Path, wer: tuple[int, int]) -> None:
    """Dateien aus Samba gehören root; der Speicher braucht sie als eigene."""
    # Über den geöffneten Ordner statt über den Pfad: So lässt sich root nicht mit einem schnell getauschten Link auf fremde Dateien lenken.
    for _, unter, dateien, ordner in os.fwalk(wurzel, follow_symlinks=False):
        for name in (".", *unter, *dateien):
            try:
                if os.stat(name, dir_fd=ordner, follow_symlinks=False).st_uid != wer[0]:
                    os.chown(name, *wer, dir_fd=ordner, follow_symlinks=False)
            except OSError:
                pass


def starten(befehl: list[str], wer: tuple[int, int], **umgebung: str) -> subprocess.Popen:
    erlaubt = {k: v for k, v in os.environ.items() if k in ("PATH", "TZ", "LANG", "BUILD_VERSION", "PYTHONUNBUFFERED", "MALLOC_ARENA_MAX",
                                                             "HTTPS_PROXY", "NO_PROXY", "SSL_CERT_FILE") or k.startswith("KI_")}
    return subprocess.Popen(befehl, user=wer[0], group=wer[1], extra_groups=[], env={**erlaubt, "HOME": "/tmp", **umgebung}, umask=0o022)


class Hausleser:
    """Startet stündlich oder auf Knopfdruck einen kurzen Leselauf."""

    def __init__(self) -> None:
        self.ablage, self.bitte = LAUF / "haus", LAUF / "app" / "haus-bitte"
        self.ablage.mkdir(parents=True, exist_ok=True)
        os.chown(self.ablage, HAUS[0], APP[1])
        self.ablage.chmod(0o750)
        self.prozess: subprocess.Popen | None = None
        self.naechster = 0.0

    def pruefen(self) -> None:
        if self.prozess and self.prozess.poll() is None:
            return
        gebeten = self.bitte.exists()
        if not gebeten and time.time() < self.naechster:
            return
        self.bitte.unlink(missing_ok=True)
        fehlschlag = self.prozess is not None and self.prozess.returncode != 0
        self.naechster = time.time() + HAUS_ALLE_S
        self.prozess = starten([sys.executable, "-u", str(Path(__file__).with_name("haus.py")), str(self.ablage / "haus.json")], HAUS,
                               SUPERVISOR_TOKEN=os.environ.get("SUPERVISOR_TOKEN", ""))
        if fehlschlag:
            melden("Letzter Leselauf bei Home Assistant war nicht erfolgreich, neuer Versuch läuft")


class Netz:
    """Eigener Tailscale-Knoten, der nur den MCP-Anschluss per Funnel freigibt."""

    def __init__(self, name: str) -> None:
        self.name, self.prozess, self.stand = name, None, {}
        self.freigegeben = False
        self.versuch = 0.0

    def _cli(self, *args: str, zeit: int = 20) -> tuple[int, str]:
        try:
            e = subprocess.run(["tailscale", f"--socket={SOCKET}", *args], capture_output=True, text=True, timeout=zeit)
            return e.returncode, e.stdout if e.returncode == 0 else e.stdout + e.stderr
        except subprocess.TimeoutExpired as fehler:
            teile = [t.decode("utf-8", "replace") if isinstance(t, bytes) else t or "" for t in (fehler.stdout, fehler.stderr)]
            return 124, "".join(teile)

    def pruefen(self) -> dict[str, str]:
        if self.prozess is None or self.prozess.poll() is not None:
            ablage = DATEN / "tailscale"
            for ordner in (ablage, SOCKET.parent):
                ordner.mkdir(parents=True, exist_ok=True)
                besitz(ordner, NETZ)
                ordner.chmod(0o700)
            self.freigegeben = False
            self.prozess = starten(["tailscaled", "--tun=userspace-networking", f"--statedir={ablage}", f"--socket={SOCKET}",
                                    "--no-logs-no-support", "--port=0"], NETZ)
            time.sleep(3)
        code, text = self._cli("status", "--json")
        try:
            stand = json.loads(text) if code == 0 else {}
        except ValueError:
            stand = {}
        zustand = stand.get("BackendState", "")
        if zustand == "Running":
            adresse = "https://" + str(stand.get("Self", {}).get("DNSName", "")).rstrip(".")
            if not self.freigegeben:
                code, text = self._cli("funnel", "--bg", "--yes", str(PORT_MCP), zeit=25)
                self.freigegeben = code == 0
                if not self.freigegeben:
                    link = re.search(r"https://\S+", text)
                    return {"zustand": "freigabe", "link": link.group() if link else "", "meldung": text.strip()[:300]}
            return {"zustand": "an", "adresse": adresse}
        if zustand in ("NeedsLogin", "Stopped", "NoState", "") and time.time() - self.versuch > 60:
            self.versuch = time.time()
            self._cli("up", f"--hostname={self.name}", "--accept-dns=false", "--accept-routes=false", "--timeout=8s", zeit=15)
            code, text = self._cli("status", "--json")
            try:
                stand = json.loads(text)
            except ValueError:
                stand = {}
        return {"zustand": "anmelden" if stand.get("AuthURL") else "startet", "link": stand.get("AuthURL", "")}


def main() -> int:
    einst = laden()
    LAUF.mkdir(parents=True, exist_ok=True)
    (KONFIG / "notizen").mkdir(parents=True, exist_ok=True)
    for ordner in ("index", "modelle", "zugang", "log"):
        (DATEN / ordner).mkdir(parents=True, exist_ok=True)
        besitz(DATEN / ordner, APP)
    for ordner in (DATEN / "zugang", DATEN / "log"):
        ordner.chmod(0o700)
    (LAUF / "app").mkdir(exist_ok=True)
    besitz(LAUF / "app", APP)
    besitz(KONFIG, APP)
    DATEN.chmod(0o755)
    optionen = DATEN / "options.json"
    if optionen.exists():
        os.chown(optionen, 0, APP[1])
        optionen.chmod(0o640)

    ende = False

    def stoppen(*_: object) -> None:
        nonlocal ende
        ende = True

    signal.signal(signal.SIGTERM, stoppen)
    signal.signal(signal.SIGINT, stoppen)

    netz = Netz(einst.tailscale_name) if einst.fernzugriff and not einst.oeffentliche_adresse else None
    stand: dict[str, str] = {"zustand": "aus"}
    datei = LAUF / "netz.json"

    def ablegen(neu: dict[str, str]) -> None:
        tmp = datei.with_suffix(".tmp")
        tmp.write_text(json.dumps(neu), "utf-8")
        tmp.replace(datei)

    if netz:
        stand = netz.pruefen()
    ablegen(stand)

    haus = Hausleser() if einst.haus_uebernehmen else None
    dienst: subprocess.Popen | None = None
    naechste, abstuerze = 0.0, 0
    laeuft_seit = time.time()
    while not ende:
        if dienst is None or dienst.poll() is not None:
            if dienst is not None:
                abstuerze = 1 if time.time() - laeuft_seit > 300 else abstuerze + 1
                melden(f"Speicher beendet (Code {dienst.returncode}), Neustart")
                if abstuerze >= 5:
                    melden("Zu viele Abstürze hintereinander, gebe auf")
                    return 1
                time.sleep(min(2 ** abstuerze, 30))
            dienst, laeuft_seit = starten([sys.executable, "-u", str(Path(__file__).with_name("main.py"))], APP), time.time()
        if time.time() >= naechste:
            naechste = time.time() + (15 if netz and stand["zustand"] != "an" else 60)
            besitz(KONFIG, APP)
            if netz:
                neu = netz.pruefen()
                if neu != stand:
                    if neu.get("link"):
                        melden(f"Fernzugriff: bitte im Browser bestätigen: {neu['link']}")
                    neustart = neu.get("adresse", "") != stand.get("adresse", "")
                    stand = neu
                    ablegen(stand)
                    if neustart:
                        melden(f"Fernzugriff: {stand.get('adresse') or 'nicht erreichbar'}")
                        dienst.terminate()
                        dienst.wait(20)
                        dienst, abstuerze = None, 0
        if haus:
            haus.pruefen()
        time.sleep(1)
    for p in (dienst, netz.prozess if netz else None):
        if p and p.poll() is None:
            p.terminate()
    for p in (dienst, netz.prozess if netz else None):
        if p:
            try:
                p.wait(20)
            except subprocess.TimeoutExpired:
                p.kill()
    return 0


if __name__ == "__main__":
    sys.exit(main())
