"""Wer darf hinein? Anmeldung, Rechte je KI, Sperren und Protokoll.

Zwei Wege: OAuth mit Kopplungscode (Claude und ChatGPT im Web und am Handy) und feste
Zugangsschlüssel (Programme im Heimnetz). Ohne eines von beiden gibt es keine Antwort.
"""
from __future__ import annotations

import hashlib
import json
import logging
import secrets
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from fastmcp.server.auth.auth import (
    AccessToken,
    ClientRegistrationOptions,
    OAuthProvider,
    RevocationOptions,
    TokenVerifier,
)
from mcp.server.auth.provider import (
    AuthorizationCode,
    AuthorizationParams,
    AuthorizeError,
    RefreshToken,
    RegistrationError,
    TokenError,
    construct_redirect_uri,
)
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken

from pruefung import GEHEIM, geheimnis

log = logging.getLogger("zugang")

ROLLEN = {"lesen": "nur lesen", "eingang": "schreibt in den Eingang", "schreiben": "lesen und schreiben"}
# „technik“ zeigt Geräte, Lösungen, Wissen und das Haus, und davon nur die Gruppen, die der Besitzer freigegeben hat.
BEREICHE = {"alles": "sieht alles", "technik": "sieht nur Ausgewähltes"}
EINGESTELLT = "Eingestellt"
UMFANG = "gedaechtnis"
ZUGRIFF_S = 3600
ERNEUERN_S = 90 * 86400
KULANZ_S = 120  # Ging die Antwort beim Erneuern verloren, gilt das alte Token noch kurz.
CODE_S = 600
FEHLVERSUCHE = 5
_ZEICHEN = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@dataclass
class Zugang:
    id: str
    name: str
    art: str
    rolle: str
    gesperrt: bool
    erstellt: float
    zuletzt: float
    bereich: str = "alles"


@dataclass
class Vorgang:
    client: OAuthClientInformationFull
    params: AuthorizationParams
    ablauf: float


class Zugaenge:
    """Dauerhafte Ablage aller Zugänge. Token liegen nur als Prüfsumme auf der Platte."""

    def __init__(self, datei: Path, erlaubte_dienste: tuple[str, ...]) -> None:
        datei.parent.mkdir(parents=True, exist_ok=True)
        self.erlaubt = erlaubte_dienste
        self._sperre = threading.RLock()
        self._db = sqlite3.connect(datei, check_same_thread=False, isolation_level=None)
        self._db.row_factory = sqlite3.Row
        self._db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS zugang(id TEXT PRIMARY KEY, name TEXT, art TEXT, rolle TEXT,
                gesperrt INTEGER DEFAULT 0, erstellt REAL, zuletzt REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS client(client_id TEXT PRIMARY KEY, zugang TEXT, daten TEXT, erstellt REAL);
            CREATE TABLE IF NOT EXISTS token(hash TEXT PRIMARY KEY, zugang TEXT, client_id TEXT, typ TEXT, ablauf REAL);
            CREATE TABLE IF NOT EXISTS protokoll(nr INTEGER PRIMARY KEY AUTOINCREMENT, zeit REAL, zugang TEXT,
                wer TEXT, aktion TEXT, ziel TEXT, ergebnis TEXT, anzahl INTEGER DEFAULT 1);
            CREATE TABLE IF NOT EXISTS freigabe(gruppe TEXT PRIMARY KEY);
        """)
        if "bereich" not in {z["name"] for z in self._x("PRAGMA table_info(zugang)")}:
            self._x("ALTER TABLE zugang ADD COLUMN bereich TEXT DEFAULT 'alles'")
        self._code: tuple[str, str, float, str, bool] | None = None
        self._fehl = 0

    def _x(self, sql: str, *werte: object) -> list[sqlite3.Row]:
        with self._sperre:
            return self._db.execute(sql, werte).fetchall()

    # --- Protokoll ----------------------------------------------------------------------------

    def notieren(self, wer: str, aktion: str, ziel: str = "", ergebnis: str = "ok", zugang: str = "") -> None:
        with self._sperre:
            letzte = self._x("SELECT * FROM protokoll ORDER BY nr DESC LIMIT 1")
            if letzte and ergebnis != "ok":
                z = letzte[0]
                # Wiederholte Abweisungen zusammenfassen, damit das Protokoll lesbar bleibt.
                if (z["wer"], z["aktion"], z["ergebnis"]) == (wer, aktion, ergebnis) and time.time() - z["zeit"] < 3600:
                    self._x("UPDATE protokoll SET anzahl=anzahl+1, zeit=? WHERE nr=?", time.time(), z["nr"])
                    return
            self._x("INSERT INTO protokoll(zeit,zugang,wer,aktion,ziel,ergebnis) VALUES(?,?,?,?,?,?)",
                    time.time(), zugang, wer[:80], aktion[:60], GEHEIM if geheimnis(ziel) else ziel[:200], ergebnis[:200])
            # Getrennt kürzen: Sonst könnte ein Fremder mit lauter Fehlversuchen verdrängen, wer verbunden wurde und wer an Rechten gedreht hat.
            for was, grenze in (("ergebnis!='ok'", 1000), ("ergebnis='ok'", 5000)):
                self._x(f"DELETE FROM protokoll WHERE {was} AND nr <= (SELECT nr FROM protokoll WHERE {was} ORDER BY nr DESC LIMIT 1 OFFSET {grenze})")

    def eingestellt(self, anzahl: int = 8) -> list[dict]:
        """Wer zuletzt an Rechten gedreht hat, unabhängig davon, wie voll das übrige Protokoll ist."""
        return [dict(z) for z in self._x("SELECT * FROM protokoll WHERE aktion=? ORDER BY nr DESC LIMIT ?", EINGESTELLT, anzahl)]

    def protokoll(self, anzahl: int = 100) -> list[dict]:
        return [dict(z) for z in self._x("SELECT * FROM protokoll ORDER BY nr DESC LIMIT ?", anzahl)]

    # --- Zugänge ------------------------------------------------------------------------------

    @staticmethod
    def _zu(z: sqlite3.Row) -> Zugang:
        return Zugang(z["id"], z["name"], z["art"], z["rolle"], bool(z["gesperrt"]), z["erstellt"], z["zuletzt"], z["bereich"] or "alles")

    def alle(self) -> list[Zugang]:
        return [self._zu(z) for z in self._x("SELECT * FROM zugang ORDER BY erstellt")]

    def holen(self, kennung: str) -> Zugang | None:
        zeilen = self._x("SELECT * FROM zugang WHERE id=?", kennung)
        return self._zu(zeilen[0]) if zeilen else None

    def rolle_setzen(self, kennung: str, rolle: str) -> None:
        if rolle not in ROLLEN:
            raise ValueError("Unbekanntes Recht.")
        self._x("UPDATE zugang SET rolle=? WHERE id=?", rolle, kennung)

    def bereich_setzen(self, kennung: str, bereich: str) -> None:
        if bereich not in BEREICHE:
            raise ValueError("Unbekannter Bereich.")
        self._x("UPDATE zugang SET bereich=? WHERE id=?", bereich, kennung)

    def freigaben(self) -> set[str]:
        """Die Gruppen von Notizen, die KIs mit „sieht nur Ausgewähltes“ sehen dürfen. Anfangs keine."""
        return {z["gruppe"] for z in self._x("SELECT gruppe FROM freigabe")}

    def freigeben(self, gruppe: str, ja: bool) -> None:
        self._x("INSERT OR IGNORE INTO freigabe VALUES(?)" if ja else "DELETE FROM freigabe WHERE gruppe=?", gruppe[:120])

    def sperren(self, kennung: str, gesperrt: bool) -> None:
        self._x("UPDATE zugang SET gesperrt=? WHERE id=?", int(gesperrt), kennung)

    def entfernen(self, kennung: str) -> None:
        with self._sperre:
            self._x("DELETE FROM token WHERE zugang=?", kennung)
            self._x("DELETE FROM client WHERE zugang=?", kennung)
            self._x("DELETE FROM zugang WHERE id=?", kennung)

    def _name_frei(self, name: str) -> str:
        name = " ".join(name.split())[:40] or "Unbenannt"
        vorhanden = {z.name for z in self.alle()}
        return next(n for i in range(1, 1000) if (n := name if i == 1 else f"{name} {i}") not in vorhanden)

    def _anlegen(self, name: str, art: str, rolle: str, bereich: str = "alles") -> Zugang:
        if rolle not in ROLLEN or bereich not in BEREICHE:
            raise ValueError("Unbekanntes Recht.")
        kennung = secrets.token_hex(8)
        with self._sperre:
            self._x("INSERT INTO zugang(id,name,art,rolle,erstellt,bereich) VALUES(?,?,?,?,?,?)",
                    kennung, self._name_frei(name), art, rolle, time.time(), bereich)
        return self.holen(kennung)  # type: ignore[return-value]

    def schluessel_anlegen(self, name: str, rolle: str, bereich: str = "alles") -> tuple[Zugang, str]:
        zugang = self._anlegen(name, "schluessel", rolle, bereich)
        schluessel = "kig_" + secrets.token_urlsafe(32)
        self._x("INSERT INTO token VALUES(?,?,?,?,?)", _hash(schluessel), zugang.id, "", "schluessel", 0)
        return zugang, schluessel

    # --- Kopplungscode ------------------------------------------------------------------------

    def code_erzeugen(self, rolle: str, bereich: str = "alles", fuer_neue: bool = False) -> tuple[str, int]:
        """„fuer_neue“ = der Besitzer hat die Rechte ausdrücklich für eine andere KI als Claude oder ChatGPT gewählt."""
        if rolle not in ROLLEN or bereich not in BEREICHE:
            raise ValueError("Unbekanntes Recht.")
        code = "".join(secrets.choice(_ZEICHEN) for _ in range(8))
        with self._sperre:
            self._code, self._fehl = (code, rolle, time.time() + CODE_S, bereich, fuer_neue), 0
        return f"{code[:4]}-{code[4:]}", CODE_S

    def code_einloesen(self, eingabe: str) -> tuple[str, str, bool] | None:
        """Liefert Recht, Bereich und ob beides auch für neue KIs gilt. Jeder Code geht genau einmal."""
        sauber = "".join(z for z in eingabe.upper() if z.isalnum())
        with self._sperre:
            if not self._code or self._code[2] < time.time():
                self._code = None
                return None
            if not secrets.compare_digest(sauber.encode(), self._code[0].encode()):
                self._fehl += 1
                if self._fehl >= FEHLVERSUCHE:
                    self._code = None
                return None
            (_, rolle, _, bereich, fuer_neue), self._code = self._code, None
            return rolle, bereich, fuer_neue

    # --- Clients und Token --------------------------------------------------------------------

    def dienst_erlaubt(self, uri: str) -> bool:
        teile = urlparse(uri)
        rechner = (teile.hostname or "").lower()
        if teile.username or rechner not in self.erlaubt:
            return False
        lokal = rechner in ("localhost", "127.0.0.1", "::1")
        return teile.scheme == "https" or (lokal and teile.scheme == "http")

    def client_ablegen(self, client: OAuthClientInformationFull) -> None:
        with self._sperre:
            # Nie gekoppelte Anmeldungen räumen sich selbst auf, damit niemand die Ablage füllen kann.
            self._x("DELETE FROM client WHERE zugang='' AND erstellt < ?", time.time() - 7 * 86400)
            self._x("DELETE FROM client WHERE zugang='' AND client_id NOT IN "
                    "(SELECT client_id FROM client WHERE zugang='' ORDER BY erstellt DESC LIMIT 200)")
            self._x("INSERT OR REPLACE INTO client VALUES(?,?,?,?)", client.client_id, "", client.model_dump_json(), time.time())

    def client_holen(self, client_id: str) -> OAuthClientInformationFull | None:
        zeilen = self._x("SELECT daten FROM client WHERE client_id=?", client_id)
        return OAuthClientInformationFull.model_validate(json.loads(zeilen[0]["daten"])) if zeilen else None

    def koppeln(self, client: OAuthClientInformationFull, rolle: str, bereich: str = "alles", fuer_neue: bool = False) -> Zugang:
        """Eine unbekannte KI beginnt mit den kleinsten Rechten, auch wenn der Code für Claude oder ChatGPT gedacht war."""
        with self._sperre:
            zeile = self._x("SELECT zugang FROM client WHERE client_id=?", client.client_id)
            alt = self.holen(zeile[0]["zugang"]) if zeile and zeile[0]["zugang"] else None
            if not vertraut(client) and not fuer_neue:
                rolle, bereich = (alt.rolle, alt.bereich) if alt else ("lesen", "technik")
            if alt:
                self.rolle_setzen(alt.id, rolle)
                self.bereich_setzen(alt.id, bereich)
                self.sperren(alt.id, False)
                return self.holen(alt.id)  # type: ignore[return-value]
            neu = self._anlegen(dienstname(client), "oauth", rolle, bereich)
            self._x("UPDATE client SET zugang=? WHERE client_id=?", neu.id, client.client_id)
            return neu

    def token_ausgeben(self, client_id: str) -> tuple[str, str]:
        with self._sperre:
            zeile = self._x("SELECT zugang FROM client WHERE client_id=?", client_id)
            if not zeile or not zeile[0]["zugang"]:
                raise TokenError("invalid_grant", "Dieser Zugang wurde entfernt.")
            jetzt = time.time()
            self._x("DELETE FROM token WHERE typ!='schluessel' AND ablauf < ?", jetzt)
            zugriff, erneuern = "kiz_" + secrets.token_urlsafe(32), "kie_" + secrets.token_urlsafe(32)
            for token, typ, dauer in ((zugriff, "zugriff", ZUGRIFF_S), (erneuern, "erneuern", ERNEUERN_S)):
                self._x("INSERT INTO token VALUES(?,?,?,?,?)", _hash(token), zeile[0]["zugang"], client_id, typ, jetzt + dauer)
            return zugriff, erneuern

    def token_pruefen(self, token: str, *typen: str) -> tuple[sqlite3.Row, Zugang] | None:
        zeilen = self._x("SELECT * FROM token WHERE hash=?", _hash(token))
        if not zeilen or zeilen[0]["typ"] not in typen:
            return None
        if zeilen[0]["typ"] != "schluessel" and zeilen[0]["ablauf"] < time.time():
            return None
        zugang = self.holen(zeilen[0]["zugang"])
        return (zeilen[0], zugang) if zugang and not zugang.gesperrt else None

    def token_auslaufen(self, token: str, sekunden: float) -> None:
        self._x("UPDATE token SET ablauf=MIN(ablauf, ?) WHERE hash=?", time.time() + sekunden, _hash(token))

    def benutzt(self, kennung: str) -> None:
        self._x("UPDATE zugang SET zuletzt=? WHERE id=?", time.time(), kennung)

    def zugriff(self, token: str) -> AccessToken | None:
        fund = self.token_pruefen(token, "zugriff", "schluessel")
        if not fund:
            return None
        zeile, zugang = fund
        return AccessToken(token=token, client_id=zugang.id, scopes=[UMFANG],
                           expires_at=int(zeile["ablauf"]) if zeile["ablauf"] else None)

    def schliessen(self) -> None:
        with self._sperre:
            self._db.close()


def _rechner(client: OAuthClientInformationFull) -> set[str]:
    return {(urlparse(str(u)).hostname or "") for u in client.redirect_uris or []}


def vertraut(client: OAuthClientInformationFull) -> bool:
    """Claude, ChatGPT und Programme auf dem eigenen Rechner. Entscheidend ist, wohin die Anmeldung zurückführt."""
    rechner = _rechner(client)
    return bool(rechner) and rechner <= {"claude.ai", "claude.com", "chatgpt.com", "localhost", "127.0.0.1", "::1"}


def dienstname(client: OAuthClientInformationFull) -> str:
    """Der Name richtet sich nach der Rücksprungadresse, denn den Rest kann jeder frei behaupten."""
    rechner = _rechner(client)
    if rechner & {"claude.ai", "claude.com"}:
        return "Claude"
    if "chatgpt.com" in rechner:
        return "ChatGPT"
    if rechner & {"grok.com", "x.ai"}:
        return "Grok"
    if any(urlparse(str(u)).hostname in ("oauth-redirect.googleusercontent.com", "oauth-redirect-sandbox.googleusercontent.com")
           and urlparse(str(u)).path.startswith("/r/user_bound_custom-mcp-")
           for u in client.redirect_uris or []):
        return "Gemini"
    name = " ".join((client.client_name or "Programm im Heimnetz").split())[:40]
    return f"Programm „{name[:28]}“" if name.lower().startswith(("claude", "chatgpt", "grok", "gemini", "besitzer", "du", "der speicher", "jemand", "pflege", "home assistant", "bobnet")) else name


class NurSchluessel(TokenVerifier):
    """Betrieb ohne öffentliche Adresse: nur feste Zugangsschlüssel."""

    def __init__(self, zugaenge: Zugaenge) -> None:
        super().__init__(required_scopes=[UMFANG])
        self.zugaenge = zugaenge

    async def verify_token(self, token: str) -> AccessToken | None:
        return self.zugaenge.zugriff(token)


class Tor(OAuthProvider):
    """OAuth-Anmeldung, bei der ein Code aus der Home-Assistant-Seite eingegeben werden muss."""

    def __init__(self, zugaenge: Zugaenge, adresse: str) -> None:
        super().__init__(
            base_url=adresse, required_scopes=[UMFANG],
            client_registration_options=ClientRegistrationOptions(enabled=True, valid_scopes=[UMFANG], default_scopes=[UMFANG]),
            revocation_options=RevocationOptions(enabled=True),
        )
        self.adresse = adresse.rstrip("/")
        self.zugaenge = zugaenge
        self.vorgaenge: dict[str, Vorgang] = {}
        self.codes: dict[str, AuthorizationCode] = {}

    async def get_client(self, client_id: str) -> OAuthClientInformationFull | None:
        return self.zugaenge.client_holen(client_id)

    async def register_client(self, client_info: OAuthClientInformationFull) -> None:
        fremd = [str(u) for u in client_info.redirect_uris or [] if not self.zugaenge.dienst_erlaubt(str(u))]
        if fremd or not client_info.redirect_uris:
            # Alle fehlenden nennen: Google zum Beispiel meldet sich mit zweien, und eine allein freizugeben hilft nicht.
            rechner = ", ".join(dict.fromkeys(urlparse(f).hostname or "?" for f in fremd[:4])) if fremd else "ohne Adresse"
            self.zugaenge.notieren(f"Fremder Dienst ({rechner})", "Anmeldung", ergebnis="abgewiesen: Dienst nicht erlaubt")
            raise RegistrationError("invalid_redirect_uri", "Dieser Dienst ist nicht zugelassen.")
        if len(client_info.model_dump_json()) > 10_000:
            raise RegistrationError("invalid_client_metadata", "Die Angaben sind zu lang.")
        self.zugaenge.client_ablegen(client_info)

    async def authorize(self, client: OAuthClientInformationFull, params: AuthorizationParams) -> str:
        if not self.zugaenge.dienst_erlaubt(str(params.redirect_uri)):
            raise AuthorizeError("access_denied", "Dieser Dienst ist nicht zugelassen.")
        jetzt = time.time()
        self.vorgaenge = {k: v for k, v in self.vorgaenge.items() if v.ablauf > jetzt}
        while len(self.vorgaenge) >= 50:
            self.vorgaenge.pop(next(iter(self.vorgaenge)))
        kennung = secrets.token_urlsafe(24)
        self.vorgaenge[kennung] = Vorgang(client, params, jetzt + CODE_S)
        return f"{self.adresse}/koppeln?v={kennung}"

    def vorgang(self, kennung: str) -> Vorgang | None:
        v = self.vorgaenge.get(kennung)
        return v if v and v.ablauf > time.time() else None

    def abschliessen(self, kennung: str, eingabe: str) -> str | None:
        """Prüft den Kopplungscode und liefert die Rücksprungadresse."""
        v = self.vorgang(kennung)
        rechte = self.zugaenge.code_einloesen(eingabe) if v else None
        if not v or not rechte:
            return None
        del self.vorgaenge[kennung]
        zugang = self.zugaenge.koppeln(v.client, *rechte)
        self.zugaenge.notieren(zugang.name, "Verbunden", f"{ROLLEN[zugang.rolle]}, {BEREICHE[zugang.bereich]}", zugang=zugang.id)
        code = secrets.token_urlsafe(32)
        self.codes[code] = AuthorizationCode(
            code=code, client_id=v.client.client_id, redirect_uri=v.params.redirect_uri,
            redirect_uri_provided_explicitly=v.params.redirect_uri_provided_explicitly, scopes=[UMFANG],
            expires_at=time.time() + 120, code_challenge=v.params.code_challenge, resource=v.params.resource,
        )
        return construct_redirect_uri(str(v.params.redirect_uri), code=code, state=v.params.state)

    async def load_authorization_code(self, client: OAuthClientInformationFull, authorization_code: str) -> AuthorizationCode | None:
        code = self.codes.get(authorization_code)
        return code if code and code.client_id == client.client_id and code.expires_at > time.time() else None

    def _paar(self, client_id: str) -> OAuthToken:
        zugriff, erneuern = self.zugaenge.token_ausgeben(client_id)
        return OAuthToken(access_token=zugriff, token_type="Bearer", expires_in=ZUGRIFF_S, refresh_token=erneuern, scope=UMFANG)

    async def exchange_authorization_code(self, client: OAuthClientInformationFull, authorization_code: AuthorizationCode) -> OAuthToken:
        if not self.codes.pop(authorization_code.code, None):
            raise TokenError("invalid_grant", "Der Code wurde schon benutzt.")
        return self._paar(client.client_id)

    async def load_refresh_token(self, client: OAuthClientInformationFull, refresh_token: str) -> RefreshToken | None:
        fund = self.zugaenge.token_pruefen(refresh_token, "erneuern")
        if not fund or fund[0]["client_id"] != client.client_id:
            return None
        return RefreshToken(token=refresh_token, client_id=client.client_id, scopes=[UMFANG], expires_at=int(fund[0]["ablauf"]))

    async def exchange_refresh_token(self, client: OAuthClientInformationFull, refresh_token: RefreshToken, scopes: list[str]) -> OAuthToken:
        neu = self._paar(client.client_id)
        self.zugaenge.token_auslaufen(refresh_token.token, KULANZ_S)
        return neu

    async def load_access_token(self, token: str) -> AccessToken | None:
        return self.zugaenge.zugriff(token)

    async def revoke_token(self, token: AccessToken | RefreshToken) -> None:
        if not token.token.startswith("kig_"):
            self.zugaenge.token_auslaufen(token.token, 0)

