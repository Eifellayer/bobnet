# KI-Anmeldungen: Kompatibilität und Prüfliste

BobNet nutzt einen gemeinsamen Streamable-HTTP-MCP-Endpunkt mit OAuth, dynamischer Client-Registrierung (DCR), PKCE und einem einmaligen Kopplungscode. Die erlaubten Rücksprung-Hosts bleiben eine Einstellung des Besitzers. Eine weitere KI erhält erst nach einer eigenen Kopplung die gewählte Rolle; diese Liste ist keine Zugangsfreigabe zu Notizen.

## Anbieter für die ersten Tests

| Anbieter | Unterstützter Zugang | Stand |
| --- | --- | --- |
| Claude | Eigener Remote-MCP-Connector mit OAuth | Bereits mit BobNet verbunden; Referenz für Regressionstests. |
| ChatGPT | Eigener MCP-Connector mit OAuth | Bereits mit BobNet verbunden; Referenz für Regressionstests. |
| Gemini | Eigene MCP-App, DCR oder manuelle OAuth-Client-Daten | Callback-Host `oauth-redirect.googleusercontent.com` identifiziert. Die URL-Vorprüfung scheitert in der bisherigen BobNet-Version; erneuter echter Test nötig. |
| Grok | Eigene MCP-Connectoren bzw. Remote-MCP über die API | Konkreter OAuth-Callback im persönlichen Konto noch nicht verifiziert. |
| Meta AI / Muse | MCP-Connectoren je nach Produkt, Konto und Verfügbarkeit | Kein erfolgreicher echter BobNet-Test; keine Standardfreigabe. |
| Microsoft Copilot | MCP mit OAuth/DCR in Copilot Studio bzw. Microsoft 365 | Kein bestätigter allgemeiner persönlicher Copilot-Web-Connector. Callback-Host je nach Produkt prüfen. |

## Discovery-Korrektur

Die ursprüngliche App unterstützt POST /mcp mit erfolgreicher OAuth-Discovery (401 plus WWW-Authenticate) und die pfadspezifische Resource-Metadata. Zusätzliche HEAD- und GET-Vorprüfungen ohne Authorization-Header liefern nun dieselbe OAuth-Challenge. Der Root-Metadatenpfad liefert exakt dieselbe Antwort wie der pfadspezifische Pfad. Beide Änderungen sind rein öffentliche Metadaten; POST /mcp und die Zugriffskontrollen sind unverändert. Authentifizierte HEAD-/GET-Anfragen bleiben beim bestehenden MCP-Transport. Ohne öffentliche Adresse bleiben die neuen Discovery-Funktionen deaktiviert.

Für eine vollständige Prüfung je Anbieter eignen sich die Server-Protokolle der Discovery, ein einmaliger Kopplungscode mit Leserecht, die Werkzeugliste, eine harmlose Leseanfrage und anschließend der Test der Sperrung. Unbekannte Callback-Hosts bleiben geschlossen. Ein funktionierender OAuth-Test im lokalen Testdienst ist kein Nachweis, dass ein Anbieter mit einer eigenen URL-Vorprüfung im Web tatsächlich funktioniert.

## Quellen

- [Google: Custom Apps](https://support.google.com/gemini/answer/17209137), [MCP-Registrierungsfehler](https://developers.google.com/connected-apps/gpc/troubleshooting), [Transportanforderungen](https://developers.google.com/connected-apps/mcp/server-optimization)
- [OpenAI: Eigene MCP-Server verbinden](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt)
- [Grok: Connectoren](https://docs.grok.com/grok/connectors), [Remote-MCP-API](https://docs.grok.com/developers/tools/remote-mcp)
- [Meta: Connector-Entwicklerprogramm](https://dev.meta.ai/products/connectors)
- [Microsoft: MCP in Copilot Studio](https://learn.microsoft.com/microsoft-copilot-studio/mcp-add-existing-server-to-agent)
