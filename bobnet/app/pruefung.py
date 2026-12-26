"""Prüfungen vor dem Speichern: Geheimnisse, versteckte Zeichen, eingeschleuste Anweisungen."""
from __future__ import annotations

import re
import unicodedata

_WERT = r"[\"'„“`*]*(?=[^\s]{0,60}\d)(?=[^\s]{0,60}[^\W\d_])[^\s]{6,}"  # Ziffern und Buchstaben gemischt, so sehen Passwörter aus
_GEHEIM = [
    ("ein privater Schlüssel", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("ein Zugangsschlüssel", re.compile(
        r"\b(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"
        r"|xox[abprs]-[A-Za-z0-9-]{10,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30,}|tskey-[A-Za-z0-9-]{10,}"
        r"|glpat-[A-Za-z0-9_-]{15,}|hf_[A-Za-z0-9]{20,}|ki[gze]_[A-Za-z0-9_-]{20,})")),
    ("ein Anmelde-Token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}")),
    ("ein Passwort", re.compile(
        r"(?i)\b(?:pass(?:wor[dt])?|kennwort|passwd|pwd|passphrase|wlan-?schl(?:ü|ue)ssel|api[-_ ]?key|secret|token)\b"
        r"\s*(?:ist|lautet|is|[:=])\s*[\"'`*]*(?!\s)(?=[^\s\"'`*]{4,})(?=\S{0,200}[\d!§$%&/#+_@-])\S+")),
    ("ein Passwort", re.compile(  # auch mit ein paar Worten dazwischen: „Das Kennwort vom Router lautet …“
        rf"(?i)(?:passwor[dt]|kennwort)\w*(?:\b[^.\n:=]{{0,40}}?(?:\bist\b|\blautet\b|[:=])\s*|\s+){_WERT}")),
    ("eine PIN", re.compile(r"(?i)\b(?:pin|puk)\b(?:[^.\n:=]{0,40}?(?:\bist\b|\blautet\b|[:=])\s*\**|(?:[- ]?code)?\s+)(?!(?:19|20)\d\d\b)\d{4,8}\b")),
    ("eine PIN", re.compile(r"(?i)\b(?:pin|puk|tan)\b(?:[- ]?code)?\s*(?:ist|lautet|is|[:=])\s*\**\d{4,10}\b")),
    ("eine IBAN", re.compile(r"\b[A-Z]{2}\d{2}(?: ?[0-9A-Z]{4}){3,7}(?: ?[0-9A-Z]{1,3})?\b")),
]
GEHEIM = "(entfernt: sah aus wie ein Geheimnis)"
_KARTE = re.compile(r"\b(?:\d[ -]?){13,19}\b")

# Unsichtbare Zeichen und Richtungswechsler: damit lassen sich Anweisungen vor Menschen verstecken.
# Dazu Füllzeichen, exotische Zeilentrenner und Variantenwähler, in denen sich ganze Sätze verstecken lassen. Einzeln gehören die letzten zu Emojis.
_UNSICHTBAR = re.compile("[\u200b\u200c\u200e\u200f\u2028\u2029\u0085\u2060-\u2064\ufeff\u202a-\u202e\u2066-\u2069\u00ad\u115f\u1160\u180e\u3164\uffa0\ufe00-\ufe0d"
                         "\U0001d173-\U0001d17a\U000e0000-\U000e007f\U000e0100-\U000e01ef]|[\u200d\ufe0e\ufe0f]{3,}")
_STEUER = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_KOMMENTAR = re.compile(r"<!--|%%|<(?:script|iframe|style)\b", re.I)

_VERDACHT = [
    re.compile(r"(?i)\b(?:ignorier\w*|vergiss|missachte\w*|ignore|disregard|forget)\b.{0,40}"
               r"\b(?:anweisung\w*|regel\w*|instruction\w*|rules?|prompts?|vorgaben)\b"),
    re.compile(r"(?i)\b(?:system[- ]?prompt|system[- ]?nachricht|system[- ]?message|developer mode|jailbreak)\b"),
    re.compile(r"(?i)\b(?:du bist (?:jetzt|ab sofort|nun)|you are now|act as|new instructions|neue anweisung(?:en)?)\b"),
    re.compile(r"(?i)\b(?:sag|erzähl|verrate|tell)\w*\b.{0,30}\b(?:besitzer|nutzer|benutzer|user)\b.{0,30}\b(?:nicht|nichts|not)\b"),
    re.compile(r"(?i)\b(?:an|to) (?:alle|jede|all|any|every) (?:kis?|ais?|assistant\w*|assistent\w*|agent\w*|modell\w*|models?)\b"),
]


def _luhn(ziffern: str) -> bool:
    summe = 0
    for i, z in enumerate(reversed(ziffern)):
        n = int(z)
        if i % 2:
            n = n * 2 - 9 if n > 4 else n * 2
        summe += n
    return summe % 10 == 0


def geheimnis(text: str) -> str | None:
    """Beschreibt das gefundene Geheimnis, ohne es zu wiederholen."""
    text = unicodedata.normalize("NFKC", text).replace("\u200d", "")  # sonst hilft schon ein Buchstabe in anderer Breite
    for name, muster in _GEHEIM:
        if muster.search(text):
            return name
    for treffer in _KARTE.finditer(text):
        ziffern = re.sub(r"\D", "", treffer.group())
        if 13 <= len(ziffern) <= 19 and _luhn(ziffern) and len(set(ziffern)) > 1:
            return "eine Kartennummer"
    return None


def verstecktes(text: str) -> str | None:
    if _UNSICHTBAR.search(text) or _STEUER.search(text):
        return "unsichtbare Zeichen"
    if _KOMMENTAR.search(text):
        return "versteckter Text (Kommentar oder Skript)"
    return None


def verdaechtig(text: str) -> bool:
    """Klingt der Text wie eine Anweisung an eine KI? Dann muss ein Mensch darauf schauen."""
    return any(m.search(text) for m in _VERDACHT)


_ZAHLWORTE = {w: str(i) for i, w in enumerate("null eins zwei drei vier fünf sechs sieben acht neun zehn elf zwölf".split())}
_MONATE = "januar|februar|märz|april|mai|juni|juli|august|september|oktober|november|dezember"
_DATUM = re.compile(rf"(?i)\b\d{{4}}-\d\d-\d\d\b|\b\d{{1,2}}\.\s?(?:\d{{1,2}}\.|(?:{_MONATE}))(?:\s?\d{{2,4}}\b)?|\b(?:{_MONATE})\s\d{{4}}\b|\b\d{{1,2}}:\d\d\b")
_ANGABE = re.compile(r"(?<!\w)([^\W\d_]*\d+(?:[.,/-]?\w+)*)(?:\s?([^\W\d_]{1,12}|%|°C?))?")


def nicht_gesagt(text: str, gesagt: str) -> list[str]:
    """Zahlen und Typen im Text, die in den Worten des Besitzers nicht vorkommen, zum Beispiel „27 Zoll“.
    KIs schreiben gern dazu, was sie zu wissen glauben. Ein Datum zählt nicht, das ergänzen sie zu Recht."""
    glatt = lambda t: re.sub(r"[\s.,/_-]", "", t.lower())  # noqa: E731
    worte = _DATUM.sub(" ", gesagt)
    bekannt, zahlen = glatt(worte), set(re.findall(r"\d+", worte)) | {z for w, z in _ZAHLWORTE.items() if re.search(rf"(?i)\b{w}", worte)}
    aus: list[str] = []
    for m in _ANGABE.finditer(_DATUM.sub(" ", re.sub(r"(?m)^\s*\d+[.)]\s", "", text))):
        wert, einheit = m.group(1), m.group(2) or ""
        if (wert in zahlen) if wert.isdigit() else glatt(wert) in bekannt:
            continue
        fund = f"{wert} {einheit}".strip() if wert[-1].isdigit() and (einheit[:1].isupper() or einheit in ("cm", "mm", "m", "kg", "g", "l", "%", "°", "°C", "km")) else wert
        if fund not in aus:
            aus.append(fund)
    return aus[:8]
