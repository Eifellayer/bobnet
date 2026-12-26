# Änderungen

## 0.2.19

- **KIs:** Kommt von außen nicht alles durch, prüft BobNet schon nach einer Minute wieder statt nach fünf. Direkt nach einem Neustart stand dort sonst länger als nötig eine Warnung.

## 0.2.18

- **Das wusste BobNet nicht:** 0.2.17 ließ manche Frage zu früh verschwinden, wenn nur das Thema passte, die gesuchte Angabe aber fehlte. Jetzt verschwindet sie erst, wenn BobNet die Antwort findet oder eine KI sie abhakt.

## 0.2.17

- **Zu klären:** Neben „Stimmt“ und „Stimmt nicht, ändern“ gibt es jetzt **Löschen**, ohne Umweg über das Archiv. BobNet fragt vorher nach, und über den Blog lässt es sich zurücknehmen. Die KI, von der die Notiz war, erfährt es und trägt sie nicht von sich aus wieder ein.
- **Das wusste BobNet nicht:** Hat eine KI die Antwort herausgefunden und eingetragen, verschwindet die Frage von selbst. Passt der Wortlaut nicht zusammen, fragt BobNet die KI, und sie hakt die Frage selbst ab. Sucht danach wieder jemand vergeblich, steht die Frage wieder da.

## 0.2.16

- **Fernzugriff:** Nach einem Ausfall des Internets oder einem Neustart des Routers findet BobNet von selbst zurück. Bisher konnte Tailscale an der alten Verbindung hängen bleiben, dann kam keine KI mehr durch, bis du BobNet neu gestartet hast. Jetzt merkt BobNet das und verbindet sich etwa zwei Minuten, nachdem das Internet wieder da ist, neu. Deine Notizen und die offene Seite stört das nicht.
- Neu auf der Seite **KIs**: „Kommen deine KIs von außen durch?“ BobNet prüft das alle fünf Minuten auf demselben Weg wie eine KI. Dort steht auch rechtzeitig, wenn die Anmeldung bei Tailscale abläuft.

## 0.2.15

- **Sicherheit:** BobNet wurde gezielt angegriffen, die gefundenen Schwachstellen sind geschlossen. Bitte aktualisieren.
  - Geräte im eigenen Tailscale-Netz konnten sich als Home Assistant ausgeben und so deine Seite öffnen. Aus dem Internet ging das nicht.
  - Ein neuer Zugang mit dem Namen eines entfernten sah dessen Notizen. Bildadressen galten nach dem Sperren einer KI noch bis zu zehn Minuten.
  - Fremde KIs konnten Notizen weiter lesen, deren Freigabe du zurückgenommen hattest, wenn sie vorher etwas angehängt hatten. Beim Zusammenfassen verlor eine verborgene Notiz ihren Schutz.
  - Passwörter in Suchen und Titeln standen im Protokoll. Auch BobNets eigene Zugangsschlüssel wurden in Notizen nicht erkannt.
  - Ein besonderer Zeilenumbruch im Titel legte Blog und die Seite „KIs“ lahm, sehr lange Texte hielten BobNet auf, und viele Fehlversuche von außen konnten wichtige Zeilen aus dem Protokoll verdrängen.
- Was du selbst geschrieben hast, kann keine KI mehr ersetzen oder ins Archiv legen. Schlägt sie eine neue Fassung vor, wartet diese unter **Zu klären**, bis du sie freigibst. Etwas anhängen darf sie weiterhin.
- Unter **Zu klären** steht jetzt auch, welche Notizen beim Freigeben ins Archiv wandern.
- Passwörter und PINs erkennt BobNet in mehr Formulierungen als bisher.

## 0.2.14

- Neue Seite **Systemlast** unter **Mehr**: Prozessor, Arbeitsspeicher und Speicherplatz des Rechners, jeweils mit dem Anteil von BobNet. Die Zahlen laufen mit, dazu gibt es den Verlauf bis zu zwölf Monate zurück. Wird etwas knapp, steht es ganz oben. Zusätzliche Rechte braucht BobNet dafür nicht.
- Notizen bleiben länger: Kurzzeitnotizen kommen erst nach einem Jahr ohne Nutzung ins Archiv und werden dort erst nach einem weiteren Jahr gelöscht (bisher je 90 Tage). Das gilt auch für vorhandene Notizen. **Hast du BobNet schon installiert**, bleiben deine bisherigen Werte stehen. Stell sie in den Einstellungen unter „Kurzzeit ins Archiv nach“ und „Kurzzeit löschen nach“ um.

## 0.2.13

- Die offene Seite läuft von selbst mit: Trägt eine KI etwas ein, fliegt auf der Startseite ein neuer Stern an seinen Platz, und der Eintrag erscheint oben im Blog, ohne neu zu laden. Liest oder ändert eine KI eine Notiz, leuchtet ihr Stern kurz auf. Was du gerade tippst oder aufgeklappt hast, bleibt stehen.
- Neu auf der Startseite: ein kleines **Live-Log**. Es zeigt jeden Handgriff deiner KIs, auch Suchen und Nachlesen. Im Blog steht weiter nur, was sich geändert hat.
- „Wer kümmert sich worum?“ steht nicht mehr auf der Startseite. Die KIs bekommen die Zuständigkeiten wie bisher, du findest sie unter **Notizen**, Bereich **Projekte**.
- Ändert eine KI die Notiz, die du gerade liest, oder kommt im Blog etwas dazu, während du weiter unten bist, sagt ein kleiner Hinweis Bescheid. Von allein verschiebt sich nichts.

## 0.2.12

- Ob Gesundheitsdaten in BobNet dürfen, entscheiden allein deine Regeln unter **Mehr**. Die festen Texte für die KIs verbieten sie nicht mehr. Passwörter, PINs und Bankdaten bleiben verboten.

## 0.2.11

- Zitate aus 0.2.9 verschwinden endgültig: BobNet löscht sie beim Start einmalig auch aus dem Verlauf, den Sicherungspunkten und dem Suchindex. Alle Notizen und Schritte bleiben, mit denselben Zeiten und Namen.

## 0.2.10

- Deine eigenen Worte stehen nicht mehr in den Notizen. BobNet vergleicht sie nur im Moment des Eintragens und verwirft sie dann. Zitate aus 0.2.9 nimmt es beim Start aus allen Notizen heraus.
- Unter **Zu klären** steht nur noch die Angabe, die eine KI dazugeschrieben hat.

## 0.2.9

- KIs schicken beim Eintragen deine Worte mit. In der Notiz steht beides beieinander: was du gesagt hast und was die KI daraus gemacht hat.
- Schreibt eine KI Zahlen oder Typen dazu, die in deinen Worten nicht vorkamen, vermerkt BobNet das. Die KI erfährt es sofort, andere KIs sehen den Vermerk, und unter **Zu klären** entscheidest du mit „Stimmt“ oder „Stimmt nicht, ändern“.
- Den einen Satz, den KIs zuerst lesen, kannst du jetzt selbst ändern. Bisher blieb er stehen, auch wenn du den Text darunter berichtigt hast.
- Findet eine KI nichts, sagt BobNet ihr deutlicher, dass das eben Gesagte noch nicht gespeichert ist.
- Fotos rechnet die Seite schon beim Auswählen um. Kann der Browser ein Format nicht lesen, etwa HEIC, steht sofort da, was du tun kannst.

## 0.2.8

- Findet eine KI nichts, fragt BobNet gezielter: Hat der Besitzer eben selbst etwas dazu gesagt, soll sie genau das eintragen, ohne eigene Ergänzungen.
- Auch Tiere stehen jetzt als Beispiel in der Aufforderung.

## 0.2.7

- KIs rufen BobNet eher von selbst auf: In der Anleitung und in den Beschreibungen der Werkzeuge steht der Anlass jetzt in den ersten Worten.
- „start“ und „suchen“ sind bei Claude sofort da. Bisher sah Claude je nach Umgebung nur Werkzeugnamen und übersah BobNet leicht.
- Behoben: Nannte eine KI ihr Projekt mit mehr als 60 Zeichen, konnte sie nie etwas eintragen. Kürzt sie den Namen später ab, gilt es jetzt als dasselbe Projekt.
- Die Suche erkennt zusammengesetzte Wörter: „Strompreis“ findet auch eine Notiz, in der nur „Strom“ steht. Sucht eine KI in der falschen Art, sieht BobNet auch in den anderen nach.
- KIs sollen nur eintragen, was gesagt oder belegt ist, und nichts aus eigenem Wissen dazuschreiben.
- Geänderte Kurzregeln gelten ab der nächsten Verbindung, nicht erst nach einem Neustart.
- Wird eine Notiz mit einem Text ergänzt, der schon drinsteht, übernimmt BobNet trotzdem die neue Kurzfassung.
- BobNet fordert eine KI nicht mehr auf, einen Text noch einmal zu schicken, der einen eigenen Eintrag des Besitzers ersetzt hätte.

## 0.2.6

- Ergänzen klappt jetzt auch, wenn eine andere KI die Notiz gerade geändert hat. Doppeltes wird erkannt und nicht noch einmal angehängt.
- Jede Absage beginnt mit „NICHT gespeichert“. Versucht es die KI danach nicht noch einmal, erinnert BobNet sie beim nächsten Suchen oder Lesen daran.
- Klarere Aufforderung mit Beispielen: Nennt der Besitzer nebenbei ein Gerät, eine Vorliebe oder eine Entscheidung, soll die KI sofort nachsehen und Fehlendes eintragen.

## 0.2.5

- Regel 22: Nennt der Besitzer etwas, das länger gilt, trägt die KI es gleich ein und sagt es ihm. Die Kurzregeln sind knapper, das Wichtigste steht vorn.
- Erinnerung im passenden Moment: Findet eine KI nichts, sucht sie zum zweiten Mal vergeblich, öffnet sie eine alte Notiz oder eine Vermutung, kommt ein kurzer Satz dazu.
- Auf „KIs“ steht, wer sich an die Regeln hält, und in welchen Gesprächen nur nachgesehen, aber nichts eingetragen wurde.
- Jeder Eintrag kommt mit einer Bestätigung samt Titel und Uhrzeit, die die KI weitergeben kann.
- Nimmt der Besitzer etwas zurück, erfährt es die KI, von der es stammt. Von sich aus wieder eintragen kann sie es nicht auf Anhieb.
- Was der Besitzer selbst geschrieben hat, ersetzt eine KI erst nach einer Rückfrage.
- Vor dem Zurücksetzen auf einen Sicherungspunkt steht da, was verschwindet und von wem es kam. Das Protokoll hält fest, unter welchem Konto zurückgesetzt wurde.
- Behoben: Eine neue Kurzfassung ging beim Ergänzen einer Notiz verloren.

## 0.2.4

- Wird ein Dienst abgewiesen, steht auf „KIs“, welche Adressen fehlen und was zu tun ist, falls du ihn selbst verbinden wolltest.

## 0.2.3

- Erlaubst du einer KI später mehr, muss sie sich nicht mehr neu verbinden. Bereits verbundene KIs holen sich die neue Liste beim nächsten Verbinden.
- „Alles von einer KI zurücknehmen“ geht auch bei Hunderten Einträgen in Sekunden statt in einer Minute, und die KIs können währenddessen weiterarbeiten.
- „passt“ fällt nicht mehr auf Wörter herein, die in anderen stecken: „essen“ in „vergessen“.

## 0.2.2

- Seite „KIs“ aufgeräumt: ein Satz je KI, Rechte erst nach „Ändern“. Sieht eine fremde KI noch nichts, steht es direkt dabei.
- Auf „KIs“ steht jetzt, wer zuletzt an den Rechten gedreht hat und mit welchem Konto. Soll eine KI alles sehen, fragt BobNet noch einmal nach.
- Der Blog fasst lange Reihen derselben KI zusammen. „Bilder“ steht im Menü, die Auswertung unter „Mehr“.
- Neu unter „Zu klären“: „Das wusste BobNet nicht“. Dort stehen Fragen, zu denen deine KIs nichts gefunden haben. Mit einem Satz von dir wissen es alle.
- Ruft eine KI ein Werkzeug falsch auf, sagt BobNet ihr auf Deutsch, was fehlt oder nicht passt.
- Will eine KI schreiben, ohne die Regeln gelesen zu haben, bekommt sie die Regeln gleich mit der Absage. Der zweite Versuch klappt dann, und der ausgelassene Schritt steht in der Auswertung.
- Von Hand verschriebene Notizdateien legen die Seite nicht mehr lahm.

## 0.2.1

- Für fremde KIs wählst du jetzt selbst aus, was sie sehen: je Projekt und für dein Haus, auf der Seite „KIs“. Anfangs ist nichts ausgewählt.
- Die Suche erkennt mehr Wortformen („Was isst …“ findet „Essen“).

## 0.2.0

**Zurücknehmen**

- Im Blog lässt sich jetzt ein ganzer Tag oder alles von einer KI auf einmal zurücknehmen. Vorher siehst du, was sich ändert.
- Hat danach noch jemand an einer Notiz weitergeschrieben, bleibt sie, wie sie ist, und wird genannt. Auch das Zurücknehmen lässt sich zurücknehmen.

**Regeln, an denen keine KI mehr vorbeikommt**

- Schreiben geht erst, wenn die KI im selben Projekt die Regeln und den Einstieg gelesen hat. Hat sie nicht nachgesehen, ob es schon etwas gibt, macht BobNet das selbst und zeigt ihr die Treffer, bevor doppelt gespeichert wird.
- Obergrenze für Schreibzugriffe pro Stunde, niedriger für neue KIs.
- Die Auswertung zeigt, wer Schritte ausgelassen hat.

**Neue KIs beginnen klein**

- Zusätzlich zu „lesen“ und „schreiben“ gibt es „sieht nur Technik“. Vorlieben, Projekte, Termine, Entscheidungen und deine eigenen Einträge bleiben für solche KIs verborgen. Einzelne Notizen lassen sich zusätzlich verbergen.
- Ein unbekannter Dienst bekommt ohne ausdrückliche Wahl nur Leserecht auf Technik. Bestehende Zugänge behalten ihre Rechte.

**Bilder**

- Bilder lassen sich beim Merken und in jeder Notiz anhängen, auch per Einfügen, Hineinziehen oder vom Handy. Ort und Kameradaten werden dabei entfernt.
- KIs können Bilder ansehen und, wenn ihr Programm das kann, selbst anhängen.

**Suche**

- „passt“ steht nur noch bei Treffern, die wirklich etwas mit der Frage zu tun haben. Der Name des Besitzers allein reicht nicht mehr.
- Der Einstieg nennt alle Projekte.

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
