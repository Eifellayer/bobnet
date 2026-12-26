"""Offene Fragen: Wonach KIs vergeblich gesucht haben, und was davon inzwischen beantwortet ist."""
from __future__ import annotations

from typing import Any

from logbuch import Logbuch
from speicher import Speicher, falten


def offene_fragen(speicher: Speicher, logbuch: Logbuch, hoechstens: int = 8, *, wer: str = "", von: float = 0, bis: float = float("inf")) -> list[dict[str, Any]]:
    """Fragen, auf die BobNet bis heute keine Antwort hat, die neueste zuerst. Fände dieselbe Suche jetzt etwas Passendes, fällt sie von selbst heraus.

    Ein Eintrag zum selben Thema allein genügt nicht: Darin kann gerade das Gesuchte fehlen. Das weiß nur die KI, sie quittiert dann selbst."""
    offen: list[dict[str, Any]] = []
    for x in [x for x in logbuch.luecken() if (not wer or x["wer"] == wer) and von <= x["zeit"] <= bis][:40]:
        if not any(t.woertlich for t in speicher.finden(x["frage"], 5)):
            offen.append(x)
        if len(offen) == hoechstens:
            break
    return offen


def quittieren(speicher: Speicher, logbuch: Logbuch, frage: str, pfad: str, ki: str) -> str:
    """Eine KI meldet: Die Antwort steht jetzt in dieser Notiz. Gibt die Frage zurück, wie sie gestellt war, oder nichts, wenn sie nicht (mehr) offen ist."""
    offen = offene_fragen(speicher, logbuch, 40)
    gesagt = falten(frage)
    treffer = next((x for x in offen if falten(x["frage"]) == gesagt), None)
    if not treffer:  # Schwache Modelle geben den Wortlaut nur ungefähr wieder
        def anteil(x: dict[str, Any]) -> float:
            worte = speicher.kernworte(x["frage"])
            return sum(w in gesagt for w in worte) / max(1, len(worte))
        treffer = max((x for x in offen if anteil(x) >= 0.6), key=anteil, default=None)
    if not treffer:
        return ""
    logbuch.quittieren(treffer["frage"], ki, pfad)
    return str(treffer["frage"])
