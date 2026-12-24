"""Startet den MCP-Dienst für die KIs und die Seite für den Besitzer in einem Prozess."""
from __future__ import annotations

import asyncio
import datetime as dt
import html
import json
import logging
import os
import signal
import time
from pathlib import Path
from urllib.parse import urlparse

import uvicorn
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

import einstellungen
from einstellungen import DATEN, LAUF, PORT_MCP, PORT_SEITE, VERSION
from logbuch import Logbuch
from mcp_entdeckung import OAuthEntdeckung
from seite import seite_bauen
from speicher import HAUS, Speicher
from werkzeuge import bauen
from zugang import NurSchluessel, Tor, UMFANG, Zugaenge, dienstname

log = logging.getLogger("main")

KOPF = {"Cache-Control": "no-store", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
        "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"}


def koppelseite(name: str, ziel: str, kennung: str, fehler: str = "", fertig: bool = False) -> str:
    e = html.escape
    formular = "" if fertig else f"""
<form method="post" action="koppeln"><input type="hidden" name="v" value="{e(kennung)}">
<label for="code">Kopplungscode</label>
<input id="code" name="code" autocomplete="off" autocapitalize="characters" spellcheck="false" maxlength="12" placeholder="XXXX-XXXX" required autofocus>
<button>Verbinden</button></form>
<p class="klein">Den Code bekommst du in Home Assistant unter BobNet, Bereich „KIs“. Hast du diese Seite nicht selbst geöffnet, schließ sie einfach.</p>"""
    text = "" if fertig else f"<p><b>{e(name)}</b> möchte auf dein BobNet zugreifen, den gemeinsamen Speicher deiner KIs. Danach geht es zurück zu <b>{e(ziel)}</b>.</p>"
    return f"""<!doctype html><html lang="de"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>BobNet verbinden</title><style>
:root{{color-scheme:light dark}}body{{margin:0;min-height:100vh;display:grid;place-items:center;font:17px/1.5 system-ui,sans-serif;
background:light-dark(#e9eef0,#10191d);color:light-dark(#14262d,#e6eff1)}}main{{width:min(26rem,calc(100vw - 2rem));box-sizing:border-box;
padding:2rem;background:light-dark(#fff,#1a272c);border-radius:1.25rem}}h1{{font-size:1.5rem;margin:0 0 1rem}}label{{display:block;font-weight:600;margin:1.25rem 0 .4rem}}
input{{box-sizing:border-box;width:100%;font:600 1.5rem/1.4 ui-monospace,monospace;letter-spacing:.08em;text-align:center;padding:.6rem;border:2px solid light-dark(#b9c8cd,#3c5058);border-radius:.75rem;background:transparent;color:inherit}}
button{{width:100%;margin-top:1rem;padding:.85rem;border:0;border-radius:.75rem;background:#0b6e75;color:#fff;font:600 1.05rem system-ui,sans-serif;cursor:pointer}}
.klein{{font-size:.9rem;opacity:.75}}.fehler{{padding:.75rem 1rem;border-radius:.75rem;background:light-dark(#fde4dd,#4a231a)}}</style>
<main><h1>BobNet verbinden</h1>{f'<p class="fehler" role="alert">{e(fehler)}</p>' if fehler else ''}{text}{formular}</main></html>"""


class Waechter:
    """Schreibt Abweisungen ins Protokoll und begrenzt die Größe von Anfragen."""

    GRENZE = 400_000

    def __init__(self, app: ASGIApp, zugaenge: Zugaenge) -> None:
        self.app, self.zugaenge = app, zugaenge

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        kopf = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
        laenge = kopf.get("content-length", "0")
        if not laenge.isdigit() or int(laenge) > self.GRENZE or (scope["method"] == "POST" and "chunked" in kopf.get("transfer-encoding", "")):
            await JSONResponse({"error": "Anfrage zu groß"}, 413)(scope, receive, send)
            return

        async def merken(nachricht: Message) -> None:
            if nachricht["type"] == "http.response.start" and nachricht["status"] in (401, 403) and scope["path"].rstrip("/") == "/mcp":
                von = kopf.get("x-forwarded-for", "").split(",")[0].strip() or (scope.get("client") or ["unbekannt"])[0]
                grund = "abgewiesen: ungültiger Zugang" if "authorization" in kopf else "abgewiesen: ohne Anmeldung"
                self.zugaenge.notieren(f"Unbekannt ({von[:45]})", "Zugriff", ergebnis=grund)
            await send(nachricht)

        await self.app(scope, receive, merken)


def adresse_ermitteln(einst: einstellungen.Einstellungen) -> str:
    if einst.oeffentliche_adresse:
        return einst.oeffentliche_adresse
    try:
        return str(json.loads((LAUF / "netz.json").read_text("utf-8")).get("adresse") or "")
    except (OSError, ValueError):
        return ""


def mcp_app(speicher: Speicher, zugaenge: Zugaenge, logbuch: Logbuch, adresse: str) -> ASGIApp:
    tor = Tor(zugaenge, adresse) if adresse else None
    mcp = bauen(speicher, zugaenge, logbuch, tor or NurSchluessel(zugaenge))

    @mcp.custom_route("/gesund", methods=["GET"])
    async def gesund(_: Request) -> Response:
        return JSONResponse({"ok": True})

    if tor:
        @mcp.custom_route("/koppeln", methods=["GET", "POST"])
        async def koppeln(request: Request) -> Response:
            fehler = ""
            if request.method == "POST":
                formular = await request.form()
                kennung, code = str(formular.get("v", ""))[:80], str(formular.get("code", ""))[:20]
                if tor.vorgang(kennung):
                    ziel = await asyncio.to_thread(tor.abschliessen, kennung, code)
                    if ziel:
                        return RedirectResponse(ziel, 302, headers=KOPF)
                    zugaenge.notieren("Unbekannt", "Kopplungscode", ergebnis="abgewiesen: falscher Code")
                    await asyncio.sleep(1)
                    fehler = "Der Code stimmt nicht oder ist abgelaufen. Erzeuge in Home Assistant einen neuen."
            else:
                kennung = request.query_params.get("v", "")[:80]
            v = tor.vorgang(kennung)
            if not v:
                return HTMLResponse(koppelseite("", "", "", "Diese Anfrage ist abgelaufen. Starte das Verbinden in der KI noch einmal.", True), 400, headers=KOPF)
            return HTMLResponse(koppelseite(dienstname(v.client), urlparse(str(v.params.redirect_uri)).hostname or "?", kennung, fehler),
                                400 if fehler else 200, headers=KOPF)

    app = mcp.http_app(path="/mcp", stateless_http=True, json_response=True, host_origin_protection=False)
    return Waechter(OAuthEntdeckung(app, adresse, UMFANG), zugaenge)


async def haus_beobachten(speicher: Speicher, zugaenge: Zugaenge) -> None:
    """Übernimmt die Notizen, die der getrennte Leseprozess (haus.py) ablegt."""
    datei, bekannt = LAUF / "haus" / "haus.json", 0
    while speicher.einst.haus_uebernehmen:
        try:
            if datei.exists() and datei.stat().st_mtime_ns != bekannt:
                bekannt = datei.stat().st_mtime_ns
                daten = json.loads(await asyncio.to_thread(datei.read_text, "utf-8"))
                stand = {"zeit": time.strftime("%d.%m.%Y %H:%M", time.localtime(daten["zeit"]))}
                if "fehler" in daten:
                    speicher.haus_stand = {**stand, "zustand": "fehler", "meldung": daten["fehler"]}
                else:
                    erzwingen = bool(speicher.haus_stand.get("erzwingen"))
                    zahl = await asyncio.to_thread(speicher.haus_abgleichen, daten["eintraege"], erzwingen)
                    speicher.haus_stand = {**stand, "zustand": "ok", "anzahl": len(daten["eintraege"]), **zahl}
                    log.info("Hausdaten übernommen: %s", zahl)
        except Exception as fehler:  # noqa: BLE001 - beim nächsten Abgleich neuer Versuch
            speicher.haus_stand = {"zustand": "fehler", "meldung": str(fehler)[:300]}
            log.warning("Hausdaten nicht übernommen: %s", fehler)
        await asyncio.sleep(2)


async def dauerlauf(speicher: Speicher, zugaenge: Zugaenge, logbuch: Logbuch) -> None:
    letzte_pflege: dt.date | None = None
    naechster_stand = 0.0
    while True:
        try:
            if time.monotonic() >= naechster_stand:
                naechster_stand = time.monotonic() + 3600
                logbuch.tagesstand(await asyncio.to_thread(speicher.bestand))
            jetzt = dt.datetime.now()
            if letzte_pflege != jetzt.date() and (letzte_pflege is None or jetzt.hour >= 4):
                await asyncio.to_thread(logbuch.aufraeumen)
                zahl = await asyncio.to_thread(speicher.pflegen)
                letzte_pflege = jetzt.date()
                if any(zahl.values()):
                    zugaenge.notieren("Pflege", "Aufgeräumt", ", ".join(f"{k}: {v}" for k, v in zahl.items() if v))
            else:
                await asyncio.to_thread(speicher.abgleichen)
        except Exception:
            log.exception("Abgleich fehlgeschlagen, nächster Versuch in einer Minute")
        await asyncio.sleep(60)


async def laufen() -> None:
    einst = einstellungen.laden()
    zugaenge = Zugaenge(DATEN / "zugang" / "zugang.db", einst.erlaubte_dienste)
    logbuch = Logbuch(DATEN / "log" / "log.db", einst.log_tage, einst.suchtexte_tage)
    speicher = await asyncio.to_thread(Speicher, einst)
    speicher.bedeutungssuche_starten()
    adresse = adresse_ermitteln(einst)
    log.info("BobNet %s, %s Notizen, dazu %s aus Home Assistant, öffentliche Adresse: %s", VERSION, len(speicher.alle()), len(speicher.alle(HAUS)), adresse or "keine")

    server = [
        uvicorn.Server(uvicorn.Config(mcp_app(speicher, zugaenge, logbuch, adresse), host="0.0.0.0", port=PORT_MCP, log_level="warning",
                                      access_log=False, server_header=False, timeout_graceful_shutdown=5)),
        uvicorn.Server(uvicorn.Config(seite_bauen(speicher, zugaenge, logbuch, adresse), host="0.0.0.0", port=PORT_SEITE, log_level="warning",
                                      access_log=False, server_header=False, timeout_graceful_shutdown=5)),
    ]
    for s in server:
        s.install_signal_handlers = lambda: None  # type: ignore[attr-defined,method-assign]

    def beenden() -> None:
        for s in server:
            s.should_exit = True

    for zeichen in (signal.SIGTERM, signal.SIGINT):
        asyncio.get_running_loop().add_signal_handler(zeichen, beenden)
    hintergrund = [asyncio.create_task(dauerlauf(speicher, zugaenge, logbuch)), asyncio.create_task(haus_beobachten(speicher, zugaenge))]
    try:
        await asyncio.gather(*(s._serve() if hasattr(s, "_serve") else s.serve() for s in server))
    finally:
        for h in hintergrund:
            h.cancel()
        await asyncio.to_thread(speicher.schliessen)
        zugaenge.schliessen()
        logbuch.schliessen()


if __name__ == "__main__":
    logging.basicConfig(level=os.environ.get("KI_LOG", "INFO"), format="%(asctime)s %(levelname)s %(name)s: %(message)s", datefmt="%H:%M:%S")
    for laut in ("httpx", "httpx2", "mcp", "fastmcp", "markdown_vault_mcp", "watchfiles", "huggingface_hub"):
        logging.getLogger(laut).setLevel(logging.WARNING)
    Path("/tmp").mkdir(exist_ok=True)
    asyncio.run(laufen())

