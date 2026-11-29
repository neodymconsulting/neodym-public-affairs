# NEODYM Public Affairs

Public-Affairs-Monitoring für die deutsche Bundespolitik in Claude: parlamentarische Vorgänge aus dem DIP, das Lobbyregister des Bundestags und die Ausschussbesetzung von abgeordnetenwatch.de, zu jedem Thema als belegtes Briefing.

## Inhalt

| Ordner | Was | Für wen |
|---|---|---|
| [`plugins/neodym-public-affairs`](plugins/neodym-public-affairs) | Plugin mit Skills, verbindet sich mit dem NEODYM-Server | claude.ai, Desktop-App, Handy, Claude Code |
| [`plugins/neodym-public-affairs-local`](plugins/neodym-public-affairs-local) | Lokale Fassung mit eigenem Python-Server, Verlauf und CSV-/Gephi-Export | Claude Code auf dem eigenen Rechner |
| [`worker`](worker) | Quelltext des NEODYM-Servers (Cloudflare Worker) | Betrieb und Transparenz |
| [`docs`](docs) | Datenschutzerklärung | alle |

## Installieren

Marketplace hinzufügen: in claude.ai unter Customize › Plugins › Hinzufügen › Marketplace hinzufügen `neodymconsulting/neodym-public-affairs` eintragen. In Claude Code:

```
/plugin install neodym-public-affairs --marketplace neodymconsulting/neodym-public-affairs
```

Dann `/monitor <Thema>`, zum Beispiel `/monitor Krankenhausreform`.

## Datenschutz

Der Server speichert keine Anfragen und erhält keine Gesprächsinhalte. Details: [plugins/neodym-public-affairs/README.md#datenschutz](plugins/neodym-public-affairs/README.md#datenschutz) und [docs/datenschutz-public-affairs.md](docs/datenschutz-public-affairs.md).

## Über NEODYM

Matthias Wagner, NEODYM – Kommunikationsstrategie mit klaren Zielen, Daten und Belegen. [neodymconsulting.com](https://neodymconsulting.com) · kontakt@neodymconsulting.com

Lizenz: MIT
