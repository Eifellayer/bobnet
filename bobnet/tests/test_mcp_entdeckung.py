"""Isolierte Tests der OAuth-Discovery-Kompatibilität (ohne FastMCP-Dienst)."""
import unittest

import httpx
from starlette.responses import JSONResponse, Response

from mcp_entdeckung import OAuthEntdeckung


ADRESSE = "https://bobnet.example.net"
WURZEL = "/.well-known/oauth-protected-resource"
METADATEN = {"resource": ADRESSE + "/mcp", "authorization_servers": [ADRESSE]}


class TestEntdeckung(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.aufrufe = []

        async def original(scope, receive, send):
            self.aufrufe.append((scope["method"], scope["path"], scope.get("raw_path")))
            if scope["path"] == WURZEL + "/mcp":
                antwort = JSONResponse(METADATEN)
            elif scope["path"] == "/mcp":
                antwort = Response(status_code=401 if scope["method"] == "POST" else 405)
            else:
                antwort = Response(status_code=404)
            await antwort(scope, receive, send)

        self.original = original
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(
            app=OAuthEntdeckung(original, ADRESSE + "/", "gedaechtnis")), base_url=ADRESSE)

    async def asyncTearDown(self):
        await self.client.aclose()

    async def test_head_ohne_zugriff(self):
        r = await self.client.head("/mcp")
        self.assertEqual(r.status_code, 401)
        self.assertEqual(r.content, b"")
        self.assertEqual(r.headers["www-authenticate"],
                         f'Bearer scope="gedaechtnis", resource_metadata="{ADRESSE}{WURZEL}/mcp"')
        self.assertEqual(self.aufrufe, [])

    async def test_get_ohne_zugriff(self):
        r = await self.client.get("/mcp")
        self.assertEqual(r.status_code, 401)
        self.assertEqual(r.headers["www-authenticate"], (await self.client.head("/mcp")).headers["www-authenticate"])
        self.assertEqual(r.content, b"")
        self.assertEqual(self.aufrufe, [])

    async def test_wurzel_verwendet_original_metadaten(self):
        a = await self.client.get(WURZEL)
        b = await self.client.get(WURZEL + "/mcp")
        self.assertEqual(a.status_code, 200)
        self.assertEqual(a.json(), b.json())
        self.assertEqual(self.aufrufe[0], ("GET", WURZEL + "/mcp", (WURZEL + "/mcp").encode()))

    async def test_bestehende_anmeldung_bleibt_beim_provider(self):
        r = await self.client.post("/mcp", json={"method": "tools/list"})
        self.assertEqual(r.status_code, 401)
        self.assertEqual((await self.client.get("/mcp", headers={"Authorization": "Bearer fake"})).status_code, 405)
        self.assertEqual((await self.client.head("/mcp", headers={"Authorization": "Bearer fake"})).status_code, 405)
        self.assertEqual([x[:2] for x in self.aufrufe], [("POST", "/mcp"), ("GET", "/mcp"), ("HEAD", "/mcp")])

    async def test_keine_weiteren_pfade_oder_methoden_geoeffnet(self):
        for pfad in ("/api/kis", "/notizen", WURZEL + "/andere-ressource"):
            self.assertEqual((await self.client.get(pfad)).status_code, 404)
        self.assertEqual((await self.client.post(WURZEL)).status_code, 404)

    async def test_lokaler_betrieb_ohne_oauth(self):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(
            app=OAuthEntdeckung(self.original, "", "gedaechtnis")), base_url=ADRESSE) as c:
            self.assertEqual((await c.head("/mcp")).status_code, 405)
            self.assertEqual((await c.get(WURZEL)).status_code, 404)
