# Änderungen

## 0.1.6

- Unauthentifizierte GET-Vorprüfungen auf /mcp erhalten ebenso wie HEAD/POST die OAuth-Challenge; authentifizierte GET-Anfragen bleiben beim MCP-Transport.
- Zusätzlicher Test der GET-Erkennung. Keine neue Anbieterfreigabe.

## 0.1.5

- OAuth-Erkennung für KIs mit HEAD-Vorprüfung und zusätzlichem Resource-Metadatenpfad; die eigentliche Anmeldung und die Rechte bleiben unverändert.
- Gemini wird anhand seiner bekannten Rücksprungadresse erkannt. Die Freigabe weiterer Anbieter erfolgt weiterhin ausdrücklich in den Einstellungen.
- Zusätzliche Kompatibilitäts- und Regressionstests. Die tatsächliche Gemini-Anbindung bleibt bis zur erfolgreichen Kopplung unbestätigt.

## 0.1.4

- Neue Regel 21: KIs prüfen Lizenzen, bevor sie fremde Inhalte verwenden, und fragen im Zweifel nach. Hast du die Regeln selbst geändert, bleibt deine Fassung unberührt.
- Übersicht der verwendeten Bausteine und ihrer Lizenzen in `LIZENZEN.md`.

## 0.1.3

- Programme und KIs mit Zugriff auf Home Assistant können auf deiner Seite nur noch nachsehen. Schreiben, Codes und Rechte gehen dort nur im Browser.
- Wer Dateien direkt im Ordner ändert, steht im Blog als „Jemand“ und nicht mehr als „Du“. Geänderte Regeln stehen dort eigens.

## 0.1.2

- Bessere Treffer: Die Suche vergleicht jetzt kürzere Abschnitte, und beiläufig erwähnte Wörter zählen weniger.

## 0.1.1

- Ausgeschaltete Automationen sind in den Notizen jetzt als ausgeschaltet gekennzeichnet und stehen in der Suche hinter den aktiven.
- Weniger Nebensächliches im App-Protokoll.

## 0.1.0

Erste Testversion: gemeinsamer Speicher für Claude und ChatGPT, Seite zum Lesen und Eintragen, Kurzzeit und Langzeit, Daten aus Home Assistant, Auswertung.
