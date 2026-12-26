# BobNet

**Ein gemeinsames Gedächtnis für deine KIs, das bei dir zu Hause liegt.**

Wer mit Claude oder ChatGPT arbeitet, kennt das: In jedem neuen Chat erklärst du wieder, welche Geräte du hast, was du magst und woran du gerade arbeitest. BobNet ist eine Wissensdatenbank, die deine KIs selbst durchsuchen und selbst ergänzen. Ein neuer Chat kann dort sofort nachsehen, statt dass du ihm alles von vorn beibringst. Und was du der einen KI erzählt hast, weiß auch die andere.

BobNet läuft als App in [Home Assistant](https://www.home-assistant.io/) auf deinem eigenen Gerät.

![Startseite von BobNet: Eingabefeld, alle Notizen als Sternkarte, die letzten Einträge und das Live-Log](docs/bilder/start.png)

*Alle Bilder zeigen erfundene Beispieldaten.*

## Warum „BobNet“?

Der Name ist eine Verbeugung vor der Buchreihe [„Bobiverse“](https://en.wikipedia.org/wiki/Dennis_E._Taylor) von Dennis E. Taylor. Darin lebt ein Softwareentwickler namens Bob als künstliche Intelligenz in einer Raumsonde weiter, die sich selbst nachbauen kann. Bald fliegen viele Bobs durchs All. Jeder entwickelt seinen eigenen Kopf, und damit trotzdem keiner alles allein herausfinden muss, tauschen sie sich über ihr gemeinsames Netz aus: das BobNet. Wer etwas verpasst hat, liest nach, was die anderen geschrieben haben.

Genau das sollen hier deine KIs tun. Deshalb gibt es auch einen Blog, und „Lies den Blog“ heißt: Sieh erst nach, was schon bekannt ist.

Vom Wesen her erinnert BobNet noch mehr an eine namenlose Verwalter-KI aus einem der späteren Bände, die sämtliche Anfragen beantwortet. Nur landet hier niemand auf Warteplatz 100.000.

BobNet ist ein Fanprojekt und steht in keiner Verbindung zum Autor oder zu den Verlagen der Bücher.

## So läuft es ab

1. Du sagst nebenbei: „Ich mag keinen Koriander.“
2. Die KI trägt das in BobNet ein und sagt dir, was sie eingetragen hat.
3. Wochen später fragst du in einem neuen Chat, auch bei einer anderen KI, nach einem Rezept. Sie sieht in BobNet nach und lässt den Koriander weg.

Die KI muss BobNet dafür von sich aus aufrufen. BobNet fordert sie beim Verbinden dazu auf, erzwingen kann es das nicht. Manchmal hilft ein Satz von dir: „Sieh in BobNet nach.“

## Was bleibt zu Hause, was geht raus?

- Notizen, Bilder und Verlauf liegen auf deinem Gerät, als einfache Textdateien. Auch die Suche läuft dort.
- **Was eine Cloud-KI liest, geht an ihren Anbieter**, genau wie alles, was du ihr im Chat schreibst. Du entscheidest, welche KI was sehen darf.
- Damit Claude oder ChatGPT im Web und am Handy BobNet erreichen, braucht es eine Adresse im Internet. Sie ist nur nach Anmeldung nutzbar.

## Was BobNet kann

### Merken und finden

| Funktion | Was du davon hast |
|---|---|
| Die KIs tragen selbst ein | Geräte, Vorlieben, Entscheidungen und gelöste Probleme sammeln sich, ohne dass du Buch führst. |
| Suche nach Wortlaut und Bedeutung | Die KI findet Passendes auch dann, wenn du es anders nennst. |
| Kurze Antworten | Höchstens fünf knappe Treffer je Suche. Die KI liest nicht jedes Mal alles, das spart Nutzungsvolumen. |
| Zuständigkeiten je Projekt | Fragst du im falschen Chat, sieht die KI, welches Projekt das Thema betreut. |
| Selbst eintragen | Ein Satz im Feld „Merk dir …“ genügt, und alle KIs können ihn nachlesen. |
| Bilder | Typenschild oder Bildschirmfoto an eine Notiz hängen. Ort und Kameradaten werden entfernt. |
| Daten aus Home Assistant (abschaltbar, anfangs aus) | Die KI kennt deine Räume, Geräte und Automationen. BobNet liest nur, steuert nichts und übernimmt keine Messwerte, Standorte oder Kamerabilder. |

### Den Überblick behalten

| Funktion | Was du davon hast |
|---|---|
| Blog | Du siehst, welche KI wann was eingetragen oder geändert hat. |
| Live-Log | Bei offener Seite siehst du deinen KIs zu: Jede Suche und jeder Eintrag erscheint sofort, neue Notizen kommen als Sternschnuppe auf die Karte. |
| Zurücknehmen | Einen Schritt, einen ganzen Tag oder alles von einer KI, mit Vorschau. |
| Zu klären | Hat eine KI Zahlen oder Typen dazugeschrieben, die du nicht genannt hast, fragt BobNet nach. Falsches änderst oder löschst du gleich dort. Dort steht auch, wonach deine KIs vergeblich gesucht haben, bis eine die Antwort einträgt. |
| Auswertung | Wie oft gesucht wird, was nicht gefunden wurde und wie viel Text an die KIs geht. |
| Systemlast | Prozessor, Arbeitsspeicher und Speicherplatz deines Rechners und wie viel davon BobNet braucht, mit Verlauf. |

![Zu klären: Eine KI hat „25 Meter“ dazugeschrieben, BobNet fragt nach](docs/bilder/klaeren.png)

![Blog: Jeder Eintrag mit Name der KI, Uhrzeit und Rückgängig](docs/bilder/blog.png)

### Wer darf was?

| Funktion | Was du davon hast |
|---|---|
| Eigener Zugang je KI | Ohne Anmeldung kommt niemand hinein. Jede KI kannst du einzeln sperren. |
| Drei Stufen | Nur lesen, vorschlagen (du gibst frei) oder selbst eintragen. |
| Sichtbarkeit | Eine KI sieht alles oder nur die Technik, die du für sie ausgewählt hast. |
| Feste Regeln | Alle KIs bekommen dieselben Regeln, du kannst sie ändern. Vor dem Eintragen muss eine KI sie gelesen haben. |
| Kein Löschen durch KIs | Keine KI kann endgültig löschen oder die Regeln ändern. |
| Sperre für Zugangsdaten | Passwörter und Ähnliches, das BobNet in Texten erkennt, weist es ab. In Bildern kann es das nicht. |

![Die Seite „KIs“ mit den Rechten jeder KI und der Anzeige, ob sie sich an die Regeln hält](docs/bilder/kis.png)

### Von selbst aufräumen

Neues landet in der Kurzzeit. Öffnet es ein Jahr lang niemand, kommt es ins Archiv, nach einem weiteren Jahr wird es gelöscht. Was an mehreren Tagen gebraucht wird, bleibt in der Langzeit, ebenso deine eigenen Einträge, Vorlieben und Entscheidungen. Alle Fristen sind einstellbar.

## Für wen ist das?

BobNet passt zu dir, wenn du

- Home Assistant mit Apps nutzt (früher „Add-ons“), auf einem Gerät mit 64-Bit-Prozessor (amd64 oder aarch64),
- mit einer oder mehreren KIs arbeitest, die eigene Connectors über MCP erlauben (ob dein Tarif das tut, entscheidet der Anbieter),
- Deutsch sprichst: Oberfläche, Regeln und Hinweise für die KIs sind deutsch.

Vorgesehen sind Claude und ChatGPT, dazu Programme im Heimnetz wie Claude Code. Andere Dienste lassen sich in den Einstellungen freischalten, sind aber nicht alle erprobt.

BobNet ist für **einen** Besitzer gedacht, nicht für mehrere Personen mit getrennten Notizen. Es ist eine **frühe Testversion** eines privaten Projekts, ohne Gewähr und ohne zugesicherten Support.

## Einrichten

1. In Home Assistant unter **Einstellungen > Apps > App-Store** im Menü oben rechts **Repositories** öffnen und `https://github.com/Eifellayer/bobnet` hinzufügen.
2. **BobNet** installieren, starten und **In der Seitenleiste anzeigen** einschalten.
3. KI verbinden: Für Web und Handy in den App-Einstellungen **Fernzugriff** einschalten (nutzt ein Konto bei [Tailscale](https://tailscale.com/)), neu starten und auf der Seite **KIs** den Schritten folgen.

Beim ersten Start lädt die App ein Suchmodell von Hugging Face herunter. Alle Einzelheiten stehen in der **[Anleitung](bobnet/DOCS.md)**, Neuerungen im [Änderungsprotokoll](bobnet/CHANGELOG.md).

## Technik

Python-App mit einem MCP-Anschluss (acht Werkzeuge) auf Port 8765 und einer Oberfläche über Home Assistant Ingress. Die Notizen sind Markdown-Dateien mit Verlauf in Git, lesbar auch mit Obsidian. Anmeldung per OAuth mit Kopplungscode, im Heimnetz per Schlüssel.

*In English: BobNet is a self-hosted shared long-term memory for AI assistants (MCP), packaged as a Home Assistant app. The interface is German only.*

## Lizenz

MIT. Alle verwendeten Bausteine stehen in [LIZENZEN.md](LIZENZEN.md). Die Schrift Atkinson Hyperlegible Next steht unter der SIL Open Font License, siehe `bobnet/app/oberflaeche/schrift-lizenz.txt`. BobNet gehört zu keinem der genannten Anbieter.
