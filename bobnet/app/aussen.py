"""Prüft, ob BobNet von außen erreichbar ist, auf demselben Weg wie eine KI.

Tailscale nennt für die öffentliche Adresse mehrere Eingänge. Jede KI erwischt einen davon, darum wird jeder einzeln geprüft.
"""
from __future__ import annotations

import asyncio
import json
import logging
import socket
import ssl
import time
from pathlib import Path
from urllib.parse import urlparse

log = logging.getLogger("aussen")

GEDULD_S = 10
ALLE_S, NOCHMAL_S = 300, 60


class Aussenblick:
    def __init__(self, adresse: str, datei: Path, hafen: int = 443, ausweise: ssl.SSLContext | None = None) -> None:
        self.name, self.datei, self.hafen = urlparse(adresse).hostname or "", datei, hafen
        self.ausweise = ausweise or ssl.create_default_context()
        self.stand: dict[str, float | int] = {}

    async def _eingaenge(self) -> list[str]:
        gefunden = await asyncio.get_running_loop().getaddrinfo(self.name, self.hafen, family=socket.AF_INET, type=socket.SOCK_STREAM)
        return sorted({str(g[4][0]) for g in gefunden})[:8]

    async def _antwortet(self, eingang: str) -> bool:
        schreiber = None
        try:
            async with asyncio.timeout(GEDULD_S):
                leser, schreiber = await asyncio.open_connection(eingang, self.hafen, ssl=self.ausweise, server_hostname=self.name)
                schreiber.write(f"GET /gesund HTTP/1.1\r\nHost: {self.name}\r\nConnection: close\r\n\r\n".encode())
                await schreiber.drain()
                return b" 200 " in await leser.readline()
        except (OSError, ValueError, TimeoutError):
            return False
        finally:
            if schreiber:
                schreiber.close()

    async def pruefen(self) -> dict[str, float | int]:
        try:
            eingaenge = await self._eingaenge()
        except (OSError, UnicodeError):
            eingaenge = []  # kein Internet oder kein DNS: Darüber sagt diese Prüfung nichts
        gut = sum(await asyncio.gather(*(self._antwortet(e) for e in eingaenge)))
        davor, gesamt = self.stand, len(eingaenge)
        self.stand = {"zeit": round(time.time()), "gut": gut, "gesamt": gesamt,
                      "stumm": int(davor.get("stumm", 0)) + 1 if gesamt and not gut else 0}  # so viele Runden hat kein Eingang geantwortet
        if (gut, gesamt) != (davor.get("gut"), davor.get("gesamt")):
            log.log(logging.INFO if gut == gesamt and gesamt else logging.WARNING, "Von außen erreichbar über %s von %s Eingängen", gut, gesamt)
        neu = self.datei.with_suffix(".tmp")
        neu.write_text(json.dumps(self.stand), "utf-8")
        neu.replace(self.datei)
        return self.stand

    async def dauernd(self) -> None:
        await asyncio.sleep(20)  # dem Fernzugriff nach einem Start kurz Zeit lassen
        while True:
            try:
                stand = await self.pruefen()
                pause = ALLE_S if stand["gut"] == stand["gesamt"] > 0 else NOCHMAL_S  # nach einem Start braucht ein Eingang manchmal eine Minute länger
            except Exception:  # noqa: BLE001 - die Prüfung darf den Speicher nie mitreißen
                log.exception("Prüfung von außen fehlgeschlagen")
                pause = ALLE_S
            await asyncio.sleep(pause)
