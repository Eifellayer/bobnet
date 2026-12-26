# BobNet

Ein gemeinsames Gedächtnis für deine KIs. Sie suchen darin und tragen selbst ein, damit du nicht in jedem neuen Chat alles von vorn erklären musst. Alles liegt als Textdatei auf deinem Gerät. Einen Überblick mit Bildern gibt die [Startseite auf GitHub](https://github.com/Eifellayer/bobnet).

## Loslegen

1. Starte die App und öffne **BobNet** in der Seitenleiste.
2. Lies unter **Mehr** die Regeln für deine KIs und ändere, was dir nicht passt. Updates überschreiben deine Änderungen nicht. Gesundheitsdaten sind anfangs verboten, das kannst du dort in beiden Fassungen ändern.
3. Verbinde unter **KIs** Claude und ChatGPT.

Beim ersten Start lädt die App ein Suchmodell von Hugging Face herunter. Bis es da ist, findet die Suche nur genaue Wörter. Danach arbeitet die Suche ganz auf deinem Gerät.

## Claude und ChatGPT verbinden

Claude im Web und am Handy und ChatGPT rufen BobNet über das Internet auf. Dafür braucht die App eine öffentliche Adresse. Am einfachsten geht das mit Tailscale:

1. Schalte in den Einstellungen der App **Fernzugriff** ein und starte sie neu.
2. Öffne in BobNet die Seite **KIs** und folge dem Link zu Tailscale. Dort stimmst du einmal zu.
3. Trag die angezeigte Adresse bei Claude oder ChatGPT als eigenen Connector ein.
4. Hol dir auf der Seite **KIs** einen Code und gib ihn auf der Seite ein, die sich beim Verbinden öffnet.

Der Fernzugriff gibt nur den Anschluss für die KIs frei. Deine BobNet-Seite und Home Assistant sind darüber nicht erreichbar. Hast du schon eine eigene öffentliche Adresse mit HTTPS, trag sie stattdessen unter **Öffentliche Adresse** ein und leite sie auf Port 8765.

Ob deine KIs gerade durchkommen, steht auf der Seite **KIs** unter „Kommen deine KIs von außen durch?“. Fällt das Internet aus, verbindet sich BobNet danach von selbst neu, das dauert etwa zwei Minuten. Antwortet nur ein Teil der Eingänge von Tailscale, schlägt ein Teil der Versuche fehl. Ein zweiter Versuch klappt dann meist.

Programme im Heimnetz, zum Beispiel Claude Code, verbindest du mit einem Schlüssel von der Seite **KIs** und der Adresse `http://DEIN-HOME-ASSISTANT:8765/mcp`. Der Schlüssel geht dabei unverschlüsselt durchs Heimnetz.

## Wer darf was?

- **Darf nur lesen:** sucht und liest.
- **Darf vorschlagen, du gibst frei:** neue Einträge warten unter **Zu klären** auf dich. Andere KIs sehen sie erst danach.
- **Darf lesen und schreiben:** trägt direkt ein.

Dazu wählst du, was eine KI sieht:

- **Sieht alles.**
- **Sieht nur Ausgewähltes:** Auf der Seite **KIs** hakst du an, welche Projekte und welche Teile deines Hauses sie sehen darf. Anfangs ist das nichts. Auch dann bekommt sie nur Geräte, gelöste Probleme, Wissen und Versionen, nie Vorlieben, Projektstände, Termine, Entscheidungen oder deine eigenen Einträge. Einzelne Notizen nimmst du mit **Vor fremden KIs verbergen** heraus.

Willst du eine andere KI ausprobieren, trag ihren Dienst in den Einstellungen unter **Erlaubte Dienste** ein. Hake auf der Seite **KIs** „Es ist eine andere KI“ an und wähle, was sie darf und sieht. Eine neue KI darf höchstens 40 Mal pro Stunde schreiben, Claude und ChatGPT 300 Mal.

Keine KI kann endgültig löschen, die Regeln ändern oder etwas in Home Assistant steuern. Was eine KI liest, geht an ihren Anbieter. Schreib deshalb nichts hinein, was dort nicht hin soll.

**Hat eine KI schon Zugriff auf deinen Server?** Dann gib ihr trotzdem einen eigenen Zugang mit Code. Nur so steht im Blog, was sie eingetragen hat, und nur so gelten ihre Rechte. Auf deiner BobNet-Seite kann sie ohne Browser nur nachsehen. Ganz aussperren lässt sie sich nicht: Wer Home Assistant voll steuern darf, kommt auch an die Dateien von BobNet.

## Was BobNet selbst durchsetzt

Regeln stehen nicht nur auf dem Papier. Vor dem ersten Eintrag muss eine KI den Einstieg gelesen haben. Vor einer neuen Notiz muss sie nachgesehen haben, ob es schon etwas dazu gibt, sonst sucht BobNet selbst und zeigt ihr die Treffer. Wer einen Schritt auslässt, steht in der **Auswertung**.

KIs dichten manchmal etwas dazu. Deshalb schicken sie beim Eintragen mit, was du gesagt hast. BobNet vergleicht das und speichert deine Worte nicht. Zahlen und Typen, die du nicht genannt hast, vermerkt es und fragt dich unter **Zu klären**. Erfundenes ohne Zahl erkennt es nicht.

Unter **Zu klären** steht auch, wonach deine KIs vergeblich gesucht haben. Trägt eine KI die Antwort später ein, verschwindet die Frage von selbst. Passt der Wortlaut nicht zusammen, hakt die KI sie ab. Dafür muss sie die Notiz nennen, in der die Antwort steht.

Nicht erzwingen lässt sich, dass eine KI überhaupt an BobNet denkt, alles Wichtige einträgt oder Widersprüche bemerkt.

## Zurücknehmen und sichern

Im **Blog** nimmst du einen einzelnen Schritt, einen ganzen Tag oder alles von einer KI zurück. BobNet zeigt vorher, was sich ändert. Hat danach jemand an einer Notiz weitergeschrieben, bleibt sie unverändert und wird genannt. Das Zurücknehmen ist selbst ein Schritt im Blog und lässt sich zurücknehmen.

Sichert Home Assistant deine Apps, ist BobNet mit Notizen, Bildern und Verlauf dabei. Der Verlauf merkt sich nur Änderungen und bleibt klein. Suchmodell und Suchindex fehlen absichtlich in der Sicherung, BobNet baut sie nach dem Zurückspielen neu auf.

## Bilder

Häng Bilder beim Merken oder in einer Notiz an, auch mit Einfügen, Hineinziehen oder der Handykamera. BobNet verkleinert sie und entfernt Ort und Kameradaten. Schreib dazu, was zu sehen ist, denn die KIs finden Bilder nur über den Text. Kann dein Browser ein Foto im Format HEIC nicht lesen, mach einen Screenshot davon oder stell die Kamera auf JPEG um.

Bilder liegen neben den Notizen, nicht im Verlauf. Gelöschte Bilder sind sofort weg, nur in älteren Sicherungen können sie noch stecken. Achte auf Passwörter oder Kontodaten im Bild: In Texten weist BobNet sie ab, in Bildern kann es sie nicht erkennen. Wie viel Platz Bilder bekommen, steht in den Einstellungen.

## Kurzzeit und Langzeit

Neues landet in der **Kurzzeit**. Öffnet es ein Jahr lang niemand, kommt es ins Archiv, nach einem weiteren Jahr löscht die App es. Wird es an mehreren Tagen gebraucht, steigt es in die **Langzeit** auf.

In der Langzeit bleiben deine eigenen Einträge, Vorlieben, Entscheidungen und alles, wofür eine KI einen guten Grund nennt. Dort löscht nur du. Nach zwei Jahren ohne Nutzung fragt BobNet nach.

Alle Fristen kannst du in den Einstellungen ändern. 0 schaltet eine Frist aus.

Gelöschte Notizen stehen noch im Verlauf und in älteren Backups. So lässt sich ein Fehler zurücknehmen. Etwas wirklich Geheimes gehört deshalb gar nicht erst hinein.

## Daten aus Home Assistant

Mit **Gerätedaten übernehmen** legt BobNet Notizen über Räume, Geräte, Automationen, Skripte, Dashboards und Apps an und gleicht sie stündlich ab. Es liest nur. Messwerte, Anwesenheit, Standorte, Kamerabilder und Zugangsdaten bleiben draußen. Eigene Ergänzungen stehen in eigenen Notizen und werden nie überschrieben.

## Wo liegen die Notizen?

Im Ordner `addon_configs`, Unterordner mit `bobnet` im Namen, darin `notizen` und `bilder`. Du erreichst ihn zum Beispiel über Samba und kannst ihn auch mit Obsidian öffnen. Die Notizen sind in den Backups von Home Assistant enthalten, wenn du BobNet mitsicherst.

## Zusehen

Lass die BobNet-Seite offen, dann siehst du deinen KIs zu. Auf der Startseite zeigt das **Live-Log** jeden Handgriff, auch Suchen und Nachlesen. Trägt eine KI etwas ein, kommt ein neuer Stern dazu und der Eintrag erscheint im Blog, ohne neu zu laden. Hast du in deinem Gerät „Bewegung reduzieren“ eingeschaltet, bleibt die Seite ruhig und aktualisiert sich trotzdem.

## Systemlast

Unter **Mehr** zeigt die Seite **Systemlast**, wie stark Prozessor, Arbeitsspeicher und Speicherplatz deines Home-Assistant-Rechners belegt sind und wie viel davon BobNet braucht. Die Zahlen laufen mit, solange die Seite offen ist. Darunter steht der Verlauf für den letzten Tag, die Woche, den Monat oder die letzten zwölf Monate.

BobNet misst einmal pro Minute und liest dafür nur, was jede App über ihren Rechner sehen kann. Zusätzliche Rechte braucht es nicht. Wie viel andere Apps einzeln verbrauchen, kann es deshalb nicht zeigen. Ist ein Wert auf deinem System nicht zu lesen, steht dort ein Strich.

## Auswertung und Debug-Log

Die Seite **Auswertung** zeigt, wie oft gesucht wird, was nicht gefunden wurde, was abgelehnt wurde und wie viel Text BobNet an die KIs schickt. Das Log bleibt auf dem Gerät und enthält keine Notiztexte und keine Zugangsdaten. Suchtexte verschwinden nach 14 Tagen.

## Wenn etwas nicht klappt

- **Eine KI bekommt keine Verbindung:** Sieh auf der Seite **KIs** nach, ob sie abgewiesen wurde. Codes gelten zehn Minuten und nur einmal.
- **Die Suche findet nur genaue Wörter:** Unter **Mehr** steht, ob das Suchmodell geladen ist.
- **Etwas ist durcheinander:** Nimm im **Blog** den letzten Schritt zurück oder geh unter **Mehr** zu einem Sicherungspunkt.
