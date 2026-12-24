# BobNet

Gemeinsamer Langzeitspeicher für mehrere KIs, als App für Home Assistant. Claude und ChatGPT lesen und schreiben dieselben Notizen, und die liegen als einfache Textdateien auf deinem eigenen Gerät.

- **Für dich:** eine Seite in der Seitenleiste von Home Assistant. Notizen lesen wie in einem Lexikon, eigene eintragen, im Blog nachsehen, was die KIs getan haben, Bilder anhängen und einzelne Schritte, ganze Tage oder alles von einer KI zurücknehmen.
- **Für die KIs:** acht einfache Werkzeuge über MCP, eine Suche nach Bedeutung und Wortlaut, feste Regeln und kurze Antworten.
- **Aussperren:** Ohne Anmeldung kommt niemand hinein, auch nicht im Heimnetz. Jede KI hat einen eigenen Zugang, den du einzeln sperren kannst.
- **Aufräumen:** Was niemand mehr braucht, verfällt. Was wichtig ist, bleibt.

## Installation

1. In Home Assistant unter **Einstellungen > Apps > App-Store** im Menü oben rechts **Repositories** öffnen und `https://github.com/Eifellayer/bobnet` hinzufügen.
2. **BobNet** installieren und starten.
3. **In der Seitenleiste anzeigen** einschalten.

Wie es weitergeht, steht in der [Anleitung](bobnet/DOCS.md).

**Stand:** erste Testversion.

## Lizenz

MIT. Alle verwendeten Bausteine stehen in [LIZENZEN.md](LIZENZEN.md). Die Schrift Atkinson Hyperlegible Next steht unter der SIL Open Font License, siehe `bobnet/app/oberflaeche/schrift-lizenz.txt`.
