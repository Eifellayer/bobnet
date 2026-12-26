"""Fernzugriff: Findet BobNet nach einem Ausfall des Internets von selbst zurück?"""
from __future__ import annotations

import asyncio
import json
import os
import ssl
import subprocess
import time

import pytest

import start
from aussen import Aussenblick
from start import Netz, Waechter


class Uhr:
    def __init__(self) -> None:
        self.jetzt = 1000.0

    def __call__(self) -> float:
        return self.jetzt


def _lauf(w: Waechter, uhr: Uhr, sekunden: int, verbunden: bool, stumm: bool = False) -> list[float]:
    """Alle 15 Sekunden nachsehen und die Zeitpunkte der Neustarts melden."""
    aus = []
    for _ in range(0, sekunden, 15):
        uhr.jetzt += 15
        if w.neustart_noetig(verbunden, stumm):
            aus.append(uhr.jetzt)
    return aus


def test_waechter_startet_erst_neu_wenn_das_internet_wieder_da_ist():
    uhr, netz = Uhr(), {"da": True}
    w = Waechter(lambda: netz["da"], uhr)
    assert not _lauf(w, uhr, 3600, verbunden=True)
    netz["da"] = False
    assert not _lauf(w, uhr, 1800, verbunden=False)
    netz["da"], beginn = True, uhr.jetzt
    neustarts = _lauf(w, uhr, 180, verbunden=False)
    assert len(neustarts) == 1 and 90 <= neustarts[0] - beginn <= 120


def test_waechter_laesst_tailscale_kurze_aussetzer_selbst_beheben():
    uhr = Uhr()
    w = Waechter(lambda: True, uhr)
    for _ in range(20):
        assert not _lauf(w, uhr, 60, verbunden=False)
        assert not _lauf(w, uhr, 60, verbunden=True)


def test_waechter_wird_seltener_wenn_neustarts_nicht_helfen():
    uhr = Uhr()
    w = Waechter(lambda: True, uhr)
    abstaende = _lauf(w, uhr, 6 * 3600, verbunden=False)
    pausen = [b - a for a, b in zip(abstaende, abstaende[1:])]
    assert pausen[0] >= 600 and pausen[1] >= 1200 and max(pausen) <= 3700 and len(abstaende) <= 9
    _lauf(w, uhr, 2 * 3600, verbunden=True)  # länger gesund: wieder schnell zur Stelle
    assert w.pause == Waechter.PAUSE_S


def test_waechter_merkt_auch_wenn_nur_von_aussen_nichts_ankommt():
    uhr = Uhr()
    assert len(_lauf(Waechter(lambda: True, uhr), uhr, 300, verbunden=True, stumm=True)) == 1


@pytest.fixture
def netz(tmp_path, monkeypatch):
    """Ein Netz mit vorgetäuschtem Tailscale: Jeder neue Prozess ist verbunden, bis er „hängt“."""
    monkeypatch.setattr(start, "LAUF", tmp_path)
    monkeypatch.setattr(start, "DATEN", tmp_path)
    monkeypatch.setattr(start, "SOCKET", tmp_path / "netz" / "tailscaled.sock")
    monkeypatch.setattr(start, "besitz", lambda *_: None)
    monkeypatch.setattr(start.time, "sleep", lambda _: None)
    (tmp_path / "app").mkdir()
    prozesse = []

    def starten(*_, **__):
        prozesse.append(subprocess.Popen(["sleep", "60"]))
        return prozesse[-1]

    monkeypatch.setattr(start, "starten", starten)
    uhr = Uhr()
    n = Netz("bobnet", Waechter(lambda: True, uhr))
    n.uhr, n.prozesse, n.online, n.status = uhr, prozesse, True, "Running"

    def cli(*args, zeit=20):
        if args[0] != "status":
            return 0, ""
        return 0, json.dumps({"BackendState": n.status, "Self": {"Online": n.online, "DNSName": "bobnet.beispiel.ts.net.", "KeyExpiry": "2030-01-01T00:00:00Z"}})

    monkeypatch.setattr(n, "_cli", cli)
    yield n
    for p in prozesse:
        p.kill()
        p.wait()


def test_haengendes_tailscale_wird_neu_gestartet_und_die_adresse_bleibt(netz):
    an = {"zustand": "an", "adresse": "https://bobnet.beispiel.ts.net", "anmeldung_bis": "2030-01-01T00:00:00Z"}
    assert netz.pruefen() == an
    netz.online = False
    for _ in range(6):
        netz.uhr.jetzt += 15
        assert netz.pruefen() == an and len(netz.prozesse) == 1
    netz.uhr.jetzt += 15
    assert netz.pruefen() == an
    assert len(netz.prozesse) == 2 and netz.prozesse[0].poll() is not None and netz.prozesse[1].poll() is None


def test_beim_verbinden_faellt_die_adresse_nicht_weg(netz):
    assert netz.pruefen()["zustand"] == "an"
    netz.status = "Starting"
    assert netz.pruefen() == {"zustand": "startet", "link": "", "adresse": "https://bobnet.beispiel.ts.net"}


def test_stumme_eingaenge_loesen_den_neustart_aus(netz):
    netz.pruefen()
    schreiben = lambda **k: netz.aussen.write_text(json.dumps({"zeit": time.time(), "gut": 0, "gesamt": 3, "stumm": 2, **k}))  # noqa: E731
    schreiben(zeit=time.time() - 4000)
    assert not netz._stumm()  # veraltet
    schreiben(gut=2, stumm=0)
    assert not netz._stumm()  # nur ein Eingang fällt aus: Dagegen hilft kein Neustart
    schreiben()
    for _ in range(8):
        netz.uhr.jetzt += 15
        netz.pruefen()
    assert len(netz.prozesse) == 2 and not netz.aussen.exists()


def test_waechter_faellt_nicht_auf_untergeschobene_dateien_herein(netz, tmp_path):
    ziel = tmp_path / "ziel.json"
    ziel.write_text(json.dumps({"zeit": time.time(), "stumm": 9}))
    netz.aussen.symlink_to(ziel)
    assert not netz._stumm()
    netz.aussen.unlink()
    os.mkfifo(netz.aussen)
    assert not netz._stumm()  # wartet nicht auf einen Schreiber
    netz.aussen.unlink()
    netz.aussen.write_text("[" * 5000)
    assert not netz._stumm()


@pytest.fixture(scope="module")
def ausweis(tmp_path_factory):
    ort = tmp_path_factory.mktemp("ausweis")
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", ort / "k.pem", "-out", ort / "c.pem", "-days", "2", "-subj", "/CN=bobnet.beispiel",
                    "-addext", "subjectAltName=DNS:bobnet.beispiel"], check=True, capture_output=True)
    return ort


def test_aussenblick_prueft_jeden_eingang_einzeln(tmp_path, ausweis, monkeypatch):
    monkeypatch.setattr("aussen.GEDULD_S", 0.5)

    async def ablauf():
        async def antworten(leser, schreiber):
            await leser.readuntil(b"\r\n\r\n")
            schreiber.write(b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            await schreiber.drain()
            schreiber.close()

        async def schweigen(leser, schreiber):
            await asyncio.sleep(5)

        server = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
        server.load_cert_chain(ausweis / "c.pem", ausweis / "k.pem")
        gut = await asyncio.start_server(antworten, "127.0.0.1", 0, ssl=server)
        hafen = gut.sockets[0].getsockname()[1]
        stumm = await asyncio.start_server(schweigen, "127.0.0.2", hafen)  # nimmt an, antwortet aber nie: wie der kaputte Eingang
        blick = Aussenblick("https://bobnet.beispiel", tmp_path / "aussen.json", hafen, ssl.create_default_context(cafile=ausweis / "c.pem"))
        alle = ["127.0.0.1", "127.0.0.2"]

        async def eingaenge():
            if not alle:
                raise OSError("kein DNS")
            return alle

        blick._eingaenge = eingaenge
        eins = dict(await blick.pruefen())
        alle[:] = ["127.0.0.2"]
        zwei, drei = dict(await blick.pruefen()), dict(await blick.pruefen())
        alle.clear()
        vier = dict(await blick.pruefen())
        gut.close(), stumm.close()
        return eins, zwei, drei, vier

    eins, zwei, drei, vier = asyncio.run(ablauf())
    assert (eins["gut"], eins["gesamt"], eins["stumm"]) == (1, 2, 0)
    assert (zwei["stumm"], drei["stumm"]) == (1, 2)
    assert (vier["gesamt"], vier["stumm"]) == (0, 0)  # ohne Internet ist nichts bewiesen
    assert json.loads((tmp_path / "aussen.json").read_text()) == vier
