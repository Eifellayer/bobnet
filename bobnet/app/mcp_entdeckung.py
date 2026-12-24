"""OAuth-Erkennung für MCP-Clients mit unterschiedlichen Vorprüfungen."""
from __future__ import annotations

import logging

from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

log = logging.getLogger("mcp_entdeckung")

RESSOURCE = "/.well-known/oauth-protected-resource"
MCP = "/mcp"


class OAuthEntdeckung:
    """Ergänzt ausschließlich die öffentlichen OAuth-Discovery-Antworten.

    Die eigentliche Authentifizierung, Registrierung, Kopplung und sämtliche
    MCP-Werkzeuge verbleiben unverändert beim bestehenden OAuth-Provider.
    """

    def __init__(self, app: ASGIApp, adresse: str, umfang: str) -> None:
        self.app = app
        self.adresse = adresse.rstrip("/")
        self.umfang = umfang

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not self.adresse:
            await self.app(scope, receive, send)
            return

        methode, pfad = scope["method"], scope["path"]
        hat_anmeldung = any(k.lower() == b"authorization" for k, _ in scope["headers"])

        # Einige Clients entdecken OAuth per HEAD/GET statt per POST. Diese Antwort
        # enthält keine Daten und gewährt keinen Zugriff, auch nicht ohne Code.
        if methode in ("HEAD", "GET") and pfad == MCP and not hat_anmeldung:
            metadaten = self.adresse + RESSOURCE + MCP
            await Response(status_code=401, headers={
                "WWW-Authenticate": f'Bearer scope="{self.umfang}", resource_metadata="{metadaten}"',
                "Cache-Control": "no-store",
            })(scope, receive, send)
            log.info("OAuth-Erkennung: %s /mcp -> 401", methode)
            return

        # Manche Clients suchen am Ursprung statt am Pfad der Ressource.
        # Dieselbe bereits existierende Metadatenroute liefert die Antwort;
        # kein zweiter, möglicherweise abweichender Metadatensatz.
        if methode in ("GET", "HEAD") and pfad == RESSOURCE:
            scope = {**scope, "path": RESSOURCE + MCP,
                     "raw_path": (RESSOURCE + MCP).encode("ascii")}

        # Nur Discovery/Registrierungsstatus, keine Header, Anfragedaten oder
        # Zugangsinformationen. Normale Werkzeugaufrufe werden nicht geloggt.
        if pfad in (RESSOURCE, RESSOURCE + MCP, "/.well-known/oauth-authorization-server", "/register") or (
            pfad == MCP and not hat_anmeldung
        ):
            async def beobachten(nachricht: Message) -> None:
                if nachricht["type"] == "http.response.start":
                    log.info("OAuth-Erkennung: %s %s -> %s", methode, pfad, nachricht["status"])
                await send(nachricht)

            await self.app(scope, receive, beobachten)
            return

        await self.app(scope, receive, send)
