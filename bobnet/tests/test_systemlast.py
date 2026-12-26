import time

import pytest

from logbuch import Logbuch
from systemlast import FACH_S, Systemlast

GB = 1024**3


class Rechner:
    """Ein erfundener Rechner mit vier Kernen, dessen Zähler der Test selbst weiterdreht."""

    def __init__(self, ordner, neu=True):
        self.proc, self.cgroup, self.neu, self.tick, self.belegt, self.eigen = ordner / "proc", ordner / "cgroup", neu, 0, 0, 0.0
        for o in (self.proc, self.cgroup / "memory", self.cgroup / "cpuacct"):
            o.mkdir(parents=True)
        (self.proc / "meminfo").write_text(f"MemTotal: {16 * GB // 1024} kB\nMemFree: 1 kB\nMemAvailable: {10 * GB // 1024} kB\n")
        if neu:
            (self.cgroup / "memory.current").write_text(str(2 * GB))
            (self.cgroup / "memory.stat").write_text(f"anon 5\ninactive_file {GB // 2}\n")
        else:
            (self.cgroup / "memory/memory.usage_in_bytes").write_text(str(2 * GB))
            (self.cgroup / "memory/memory.stat").write_text(f"inactive_file 1\ntotal_inactive_file {GB // 2}\n")
        self.laufen(100, 0, 0)

    def laufen(self, sekunden, prozent, eigen):
        """„prozent“ und „eigen“ gelten für den ganzen Rechner, 100 Zählerschritte je Kern und Sekunde."""
        self.tick += sekunden * 400
        self.belegt += sekunden * 4 * prozent
        self.eigen += sekunden * 4 * eigen / 100
        frei = self.tick - self.belegt
        (self.proc / "stat").write_text(f"cpu  {self.belegt:.0f} 0 0 {frei * .9:.0f} {frei * .1:.0f} 0 0 0 0 0\n" + "".join(f"cpu{i} 1 2 3\n" for i in range(4)) + "intr 5\n")
        if self.neu:
            (self.cgroup / "cpu.stat").write_text(f"usage_usec {self.eigen * 1e6:.0f}\nuser_usec 1\n")
        else:
            (self.cgroup / "cpuacct/cpuacct.usage").write_text(f"{self.eigen * 1e9:.0f}\n")


@pytest.fixture
def uhr(monkeypatch):
    stand = {"t": 1_800_000_000 // 86400 * 86400.0}
    monkeypatch.setattr(time, "time", lambda: stand["t"])
    monkeypatch.setattr(time, "monotonic", lambda: stand["t"])
    return stand


@pytest.mark.parametrize("neu", [True, False])
def test_messen_und_aufheben(tmp_path, uhr, neu):
    r, buch = Rechner(tmp_path, neu), Logbuch(tmp_path / "log.db")
    last = Systemlast(buch, tmp_path, r.proc, r.cgroup)
    for minute in range(11):
        uhr["t"] += 60
        r.laufen(60, 90 if minute == 2 else 10, 5)
        last.messen()
    uhr["t"] += 5
    r.laufen(5, 40, 20)
    jetzt = last.jetzt()
    assert (jetzt["cpu"], jetzt["eigen_cpu"], jetzt["ram"], jetzt["ram_gesamt"], jetzt["eigen_ram"]) == (40, 20, 6 * GB, 16 * GB, 1.5 * GB)
    assert 0 < jetzt["platte"] < jetzt["platte_gesamt"] and jetzt["platte_frei"] > 0
    v = last.verlauf(24)
    assert v["schritt"] == FACH_S and len(v["punkte"]) == 2  # das angefangene Fach fehlt noch
    assert v["punkte"][0]["cpu_spitze"] == 90 and v["punkte"][0]["cpu"] == 30 and v["punkte"][1]["cpu"] == 10 and v["punkte"][0]["eigen_cpu"] == 5
    last.schliessen()
    assert len(last.verlauf(24)["punkte"]) == 3
    buch.schliessen()


def test_fehlende_werte_bleiben_leer(tmp_path, uhr):
    buch = Logbuch(tmp_path / "log.db")
    last = Systemlast(buch, tmp_path / "gibt-es-nicht", tmp_path / "leer", tmp_path / "leer")
    uhr["t"] += 60
    last.messen()
    last.schliessen()
    assert {w for k, w in last.jetzt().items() if k != "zeit"} == {None}
    assert last.verlauf(24)["punkte"][0]["cpu"] is None
    buch.schliessen()


def test_altes_wird_zusammengefasst(tmp_path, uhr):
    r, buch = Rechner(tmp_path), Logbuch(tmp_path / "log.db")
    last = Systemlast(buch, tmp_path, r.proc, r.cgroup)
    jetzt = int(uhr["t"])
    for vor, cpu in ((5 * 86400, 10), (5 * 86400 - 300, 30), (86400, 50), (86400 - 300, 70), (401 * 86400, 99)):
        buch._x("INSERT INTO systemlast(zeit,cpu,cpu_spitze) VALUES(?,?,?)", jetzt - vor, cpu, cpu + 5)
    for _ in range(2):  # Ein zweiter Lauf ändert nichts mehr
        last.aufraeumen()
        assert [(z["zeit"], z["cpu"], z["cpu_spitze"]) for z in buch._x("SELECT * FROM systemlast ORDER BY zeit")] == [
            (jetzt - 5 * 86400, 20, 35), (jetzt - 86400, 50, 55), (jetzt - 86400 + 300, 70, 75)]
    assert last.verlauf(720)["schritt"] == 3600 and last.verlauf(25)["schritt"] == 600
    buch.schliessen()
