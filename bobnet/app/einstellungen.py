"""Einstellungen aus der App-Konfiguration und feste Pfade."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

DATEN = Path(os.environ.get("KI_DATEN", "/data"))
KONFIG = Path(os.environ.get("KI_KONFIG", "/config"))
LAUF = Path(os.environ.get("KI_LAUF", "/run/ki"))

NOTIZEN = KONFIG / "notizen"
VERSION = os.environ.get("BUILD_VERSION", "dev")

PORT_MCP = int(os.environ.get("KI_PORT_MCP", "8765"))
PORT_SEITE = int(os.environ.get("KI_PORT_SEITE", "8099"))
# Nur der Ingress-Dienst von Home Assistant darf die Verwaltungsseite aufrufen.
INGRESS_VON = os.environ.get("KI_INGRESS_VON", "172.30.32.2")

MODELLE = {
    "deutsch": "jinaai/jina-embeddings-v2-base-de",
    "klein": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
    "aus": None,
}


@dataclass(frozen=True)
class Einstellungen:
    suchmodell: str = "deutsch"
    projekt_tage: int = 90
    version_tage: int = 180
    kurz_archiv_tage: int = 365
    kurz_loeschen_tage: int = 365
    aufstieg_tage: int = 3
    lang_fragen_tage: int = 730
    eingang_tage: int = 30
    geheimnisse_blockieren: bool = True
    haus_uebernehmen: bool = False
    log_tage: int = 90
    suchtexte_tage: int = 14
    erlaubte_dienste: tuple[str, ...] = field(
        default=("claude.ai", "claude.com", "chatgpt.com", "localhost", "127.0.0.1")
    )
    fernzugriff: bool = False
    tailscale_name: str = "bobnet"
    oeffentliche_adresse: str = ""
    besitzer: str = ""
    bilder_mb: int = 200

    @property
    def modellname(self) -> str | None:
        return os.environ.get("KI_MODELL") or MODELLE.get(self.suchmodell)


def laden() -> Einstellungen:
    datei = DATEN / "options.json"
    roh = json.loads(datei.read_text("utf-8")) if datei.exists() else {}
    bekannt = {k: v for k, v in roh.items() if k in Einstellungen.__dataclass_fields__ and v is not None}
    if "erlaubte_dienste" in bekannt:
        bekannt["erlaubte_dienste"] = tuple(d.strip().lower() for d in bekannt["erlaubte_dienste"] if d.strip())
    if "oeffentliche_adresse" in bekannt:
        bekannt["oeffentliche_adresse"] = bekannt["oeffentliche_adresse"].rstrip("/")
    return Einstellungen(**bekannt)
