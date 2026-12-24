"""Bilder zu Notizen: prüfen, verkleinern, ablegen, zeigen und wieder löschen.

Bilder liegen neben den Notizen und nicht im Verlauf: Was der Besitzer löscht, ist wirklich weg. Jedes Bild wird neu
geschrieben. Dabei fallen Ort, Gerät und alles andere heraus, was in der Datei steckt, aber nicht zu sehen ist.
"""
from __future__ import annotations

import hashlib
import io
import ipaddress
import os
import re
import secrets
import socket
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

from PIL import Image, ImageOps

MAX_BYTES = 12_000_000
MAX_PUNKTE = 50_000_000
KANTE = 2200
KANTE_KI = 1000
JE_NOTIZ = 12
ORPHAN_TAGE = 30
ARTEN = ("PNG", "JPEG", "WEBP", "GIF")
KENNUNG = re.compile(r"[0-9a-f]{20}")

# Von hier holt BobNet Bilder ab, die ChatGPT übergibt. Eine freie Adresse nähme es nicht: Sonst ließe es sich dazu
# bringen, Geräte im Heimnetz abzufragen.
ABHOLEN_VON = ("oaiusercontent.com", "chatgpt.com", "openai.com")


class BildFehler(ValueError):
    """Das Bild lässt sich nicht übernehmen; der Text ist für die KI und den Besitzer verständlich."""


class Bilder:
    def __init__(self, ordner: Path, grenze_mb: int) -> None:
        self.ordner, self.grenze = ordner, grenze_mb * 1_000_000
        self._sperre = threading.Lock()  # ein Bild nach dem anderen, sonst reicht der Arbeitsspeicher nicht

    def datei(self, kennung: str) -> Path | None:
        if not KENNUNG.fullmatch(kennung):
            return None
        pfad = self.ordner / f"{kennung}.webp"
        return pfad if pfad.is_file() and not pfad.is_symlink() else None

    def _alle(self) -> list[Path]:
        return [p for p in self.ordner.glob("*.webp") if KENNUNG.fullmatch(p.stem)] if self.ordner.is_dir() else []

    def belegt(self) -> int:
        return sum(p.stat().st_size for p in self._alle())

    def anzahl(self) -> int:
        return len(self._alle())

    def aufnehmen(self, roh: bytes) -> str:
        """Liefert die Kennung. Dasselbe Bild bekommt immer dieselbe und liegt nur einmal da."""
        if not self.grenze:
            raise BildFehler("Bilder sind in den Einstellungen von BobNet ausgeschaltet.")
        if not roh:
            raise BildFehler("Es kam kein Bild an, die Datei ist leer.")
        if len(roh) > MAX_BYTES:
            raise BildFehler(f"Das Bild ist zu groß. Erlaubt sind {MAX_BYTES // 1_000_000} MB.")
        with self._sperre:
            try:
                with Image.open(io.BytesIO(roh), formats=ARTEN) as bild:
                    if bild.width * bild.height > MAX_PUNKTE:
                        raise BildFehler("Das Bild hat zu viele Bildpunkte. Verkleinere es und versuche es noch einmal.")
                    if min(bild.size) < 8:
                        raise BildFehler("Das Bild ist winzig, darauf ist nichts zu erkennen.")
                    bild.draft("RGB", (KANTE, KANTE))
                    fertig = ImageOps.exif_transpose(bild)
                    if fertig.mode in ("RGBA", "LA", "PA") or "transparency" in fertig.info:
                        farbig = fertig.convert("RGBA")
                        fertig = Image.new("RGB", farbig.size, "white")
                        fertig.paste(farbig, mask=farbig.getchannel("A"))
                    fertig = fertig.convert("RGB")
            except BildFehler:
                raise
            except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as fehler:
                raise BildFehler("Das ist kein lesbares Bild. Geeignet sind PNG, JPEG, WebP und GIF.") from fehler
            fertig.thumbnail((KANTE, KANTE), Image.Resampling.LANCZOS)
            aus = io.BytesIO()
            fertig.save(aus, "WEBP", quality=84, method=4)
            daten = aus.getvalue()
            kennung = hashlib.sha256(daten).hexdigest()[:20]
            self.ordner.mkdir(parents=True, exist_ok=True)
            ziel = self.ordner / f"{kennung}.webp"
            if not ziel.exists():
                if self.belegt() + len(daten) > self.grenze:
                    raise BildFehler("Das Bildarchiv ist voll. Der Besitzer kann Bilder löschen oder in den Einstellungen mehr Platz erlauben.")
                tmp = ziel.with_suffix(".tmp")
                tmp.write_bytes(daten)
                os.replace(tmp, ziel)
            else:
                os.utime(ziel)
            return kennung

    def fuer_ki(self, kennung: str) -> bytes | None:
        """Kleine JPEG-Fassung: Das versteht jede KI, und sie kostet nicht unnötig Nutzungsvolumen."""
        pfad = self.datei(kennung)
        if not pfad:
            return None
        with self._sperre, Image.open(pfad, formats=("WEBP",)) as bild:
            klein = bild.convert("RGB")
            # Hohe Handy-Bildschirmfotos dürfen länger sein, sonst wird die Schrift unlesbar.
            klein.thumbnail((KANTE_KI, KANTE_KI * 1.6), Image.Resampling.LANCZOS)
            aus = io.BytesIO()
            klein.save(aus, "JPEG", quality=80, optimize=True)
            return aus.getvalue()

    def loeschen(self, kennung: str) -> None:
        if pfad := self.datei(kennung):
            pfad.unlink()

    def aufraeumen(self, gebraucht: set[str]) -> int:
        """Entfernt Bilder, die seit einem Monat zu keiner Notiz mehr gehören. Bis dahin hilft „Rückgängig“ noch."""
        zahl, grenze = 0, time.time() - ORPHAN_TAGE * 86400
        for pfad in self._alle():
            if pfad.stem not in gebraucht and pfad.stat().st_mtime < grenze:
                pfad.unlink()
                zahl += 1
        with self._sperre:  # sonst träfe es ein Bild, das gerade geschrieben wird
            for rest in self.ordner.glob("*.tmp") if self.ordner.is_dir() else ():
                rest.unlink(missing_ok=True)
        return zahl


class Annahme:
    """Einmal-Adressen, an die eine KI mit eigener Befehlszeile ein Bild schicken kann."""

    DAUER = 600

    def __init__(self) -> None:
        self._offen: dict[str, tuple[str, str, str, float]] = {}
        self._sperre = threading.Lock()

    def ausstellen(self, pfad: str, was: str, ki: str) -> str:
        with self._sperre:
            jetzt = time.time()
            self._offen = {k: v for k, v in self._offen.items() if v[3] > jetzt}
            while len(self._offen) >= 50:
                self._offen.pop(next(iter(self._offen)))
            marke = secrets.token_urlsafe(24)
            self._offen[marke] = (pfad, was, ki, jetzt + self.DAUER)
            return marke

    def gueltig(self, marke: str) -> bool:
        eintrag = self._offen.get(marke)
        return bool(eintrag and eintrag[3] > time.time())

    def nehmen(self, marke: str) -> tuple[str, str, str, float] | None:
        """Nimmt die Adresse aus dem Verkehr, damit sie nie zweimal gilt."""
        with self._sperre:
            eintrag = self._offen.pop(marke, None)
            return eintrag if eintrag and eintrag[3] > time.time() else None

    def zuruecklegen(self, marke: str, eintrag: tuple[str, str, str, float]) -> None:
        """Nach einem Fehlversuch, etwa mit der falschen Datei, darf es die KI noch einmal versuchen."""
        with self._sperre:
            self._offen[marke] = eintrag


class _KeinUmweg(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_: object) -> None:
        return None


def abholen(adresse: str, erlaubt: tuple[str, ...] = ABHOLEN_VON) -> bytes:
    """Holt ein Bild, das ChatGPT bereitstellt. Nur von dessen eigenen Rechnern, ohne Umleitung, mit Größengrenze."""
    teile = urlparse(adresse)
    rechner = (teile.hostname or "").lower()
    if teile.scheme != "https" or teile.username or teile.port not in (None, 443) or not any(rechner == e or rechner.endswith(f".{e}") for e in erlaubt):
        raise BildFehler(f"Von „{rechner[:80] or 'dieser Adresse'}“ holt BobNet keine Bilder ab.")
    try:
        for *_, ziel in socket.getaddrinfo(rechner, 443, type=socket.SOCK_STREAM):
            if not ipaddress.ip_address(ziel[0]).is_global:
                raise BildFehler("Diese Adresse führt nicht ins Internet.")
    except OSError as fehler:
        raise BildFehler("Das Bild war nicht erreichbar.") from fehler
    oeffner = urllib.request.build_opener(_KeinUmweg)
    ende, stuecke, menge = time.monotonic() + 40, [], 0
    try:
        with oeffner.open(urllib.request.Request(adresse, headers={"User-Agent": "BobNet"}), timeout=15) as antwort:  # noqa: S310 - Rechner oben geprüft
            while stueck := antwort.read(65536):
                menge += len(stueck)
                if menge > MAX_BYTES or time.monotonic() > ende:
                    raise BildFehler("Das Bild ist zu groß oder kam zu langsam an.")
                stuecke.append(stueck)
    except urllib.error.HTTPError as fehler:
        raise BildFehler(f"Das Bild ließ sich nicht abholen (Antwort {fehler.code}). Der Link gilt oft nur kurz, versuche es sofort noch einmal.") from fehler
    except OSError as fehler:
        raise BildFehler("Das Bild ließ sich nicht abholen. Versuche es noch einmal.") from fehler
    return b"".join(stuecke)
