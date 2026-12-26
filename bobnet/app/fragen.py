"""Offene Fragen: Wonach KIs vergeblich gesucht haben, und was davon inzwischen beantwortet ist."""
from __future__ import annotations

from typing import Any

from logbuch import Logbuch
from speicher import AKTIV, Speicher, falten

EIGENE_S = 86400  # So lange nach der Suche gilt ein Eintrag derselben KI zum selben Thema als ihre Antwort.


def offene_fragen(speicher: Speicher, logbuch: Logbuch, hoechstens: int = 8, *, wer: str = "", von: float = 0, bis: float = float("inf"),
                  dazu: tuple[dict[str, Any], ...] = ()) -> list[dict[str, Any]]:
    """Fragen, auf die BobNet bis heute keine Antwort hat, die neueste zuerst. Was inzwischen eingetragen wurde, fällt von selbst heraus.

    „dazu“ sind Einträge, die noch nicht im Protokoll stehen."""
    notizen = {n.pfad: n for n in speicher.alle(*AKTIV)}
    eintraege = [*logbuch.eintraege(), *dazu]
    offen: list[dict[str, Any]] = []
    for x in [x for x in logbuch.luecken() if (not wer or x["wer"] == wer) and von <= x["zeit"] <= bis][:40]:
        worte = speicher.kernworte(x["frage"])

        def antwortet(e: dict[str, Any], x: dict[str, Any] = x, worte: list[str] = worte) -> bool:
            if e["zeit"] <= x["zeit"] or not worte or not (n := notizen.get(e["pfad"])):
                return False
            text = "".join(n.falte)
            anteil = sum(w in text for w in worte) / len(worte)
            # Wer selbst gesucht hat und danach zum Thema schreibt, hat es herausgefunden. Bei anderen muss mehr übereinstimmen.
            return anteil >= (1 / 3 if e["wer"] == x["wer"] and e["zeit"] - x["zeit"] < EIGENE_S else 0.6)

        if any(map(antwortet, eintraege)) or any(t.woertlich for t in speicher.finden(x["frage"], 3)):
            continue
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
