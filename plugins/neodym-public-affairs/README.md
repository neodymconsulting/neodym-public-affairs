# NEODYM Public Affairs

Public-Affairs-Monitoring für die deutsche Bundespolitik, direkt in Claude. Gemacht für Public-Affairs-Teams in Unternehmen und Verbänden, Agenturen und Government Relations. Du nennst ein Thema, Claude stellt ein belegtes Briefing aus drei offenen Quellen zusammen:

- **Bundestag (DIP):** Anträge, Anfragen und Gesetzentwürfe mit Drucksachen, Plenarberatungen, Rednerinnen und Rednern sowie Ausschussüberweisungen
- **Lobbyregister des Bundestags:** Interessenvertreter, eingetragene Regelungsvorhaben, Positionspapiere mit Versanddaten und Adressaten, angegebene Lobby-Ausgaben
- **abgeordnetenwatch.de:** Besetzung des zuständigen Ausschusses mit Fraktion und Funktion, namentliche Abstimmungen

Funktioniert in claude.ai, in der Desktop-App, auf dem Handy und in Claude Code. Keine API-Keys, kein Konto: In den Claude-Apps nach der Installation einmal den Connector verbinden, in Claude Code läuft es sofort.

## Installation

Aus dem Claude-Verzeichnis, oder über den NEODYM-Marketplace: in claude.ai unter Customize › Plugins › Hinzufügen › Marketplace hinzufügen `neodymconsulting/neodym-public-affairs` eintragen. In Claude Code:

```
/plugin install neodym-public-affairs --marketplace neodymconsulting/neodym-public-affairs
```

## Nutzung

- **`/monitor <Thema>`** ruft ein Thema ab. Claude schlägt passende Suchbegriffe vor, du bestätigst oder korrigierst, dann kommt das Briefing. Den zuständigen Bundestagsausschuss übernimmt das Plugin aus der federführenden Überweisung im DIP.
- **„Was ist neu bei [Thema] seit [Datum]?“** markiert alles ab diesem Datum als neu und stellt es an den Anfang.

Oder ganz normal fragen:

> Was tut sich beim Primärversorgungssystem? Erstelle ein Briefing.

> Welche Verbände haben Positionspapiere zur Krankenhausreform an den Bundestag geschickt?

> Wer sitzt im Gesundheitsausschuss, und wer davon hat zum Thema geredet?

Jede Aussage im Briefing ist mit der Drucksache, dem Vorgang oder dem Registereintrag verlinkt. Lobbyregister-Treffer werden getrennt: Kernbezug (Begriff im Titel des Vorhabens) kommt ins Briefing, Randbezug (Begriff nur im Fließtext) wird nur gezählt. Mehrfach versandte Positionspapiere zählen einmal, die Versände stehen daneben.

## Werkzeuge

Alle Werkzeuge lesen nur, keines verändert Daten.

| Tool | Zweck |
|---|---|
| `pa_monitor_topic` | Briefing zu einem Thema aus allen drei Quellen, optional mit „neu seit“ |
| `pa_dip_search` | Bundestagsvorgänge, deren Titel ein Wort enthält |
| `pa_lobbyregister_search` | Organisationen, Regelungsvorhaben und Positionspapiere zu einem Begriff |
| `pa_committee_members` | Ausschussbesetzung mit Fraktion und Rolle |
| `pa_list_committees` | Ausschüsse der aktuellen Wahlperiode |

## Wie es funktioniert

Das Plugin bringt zwei Skills mit, die Claude anleiten, und verbindet sich mit dem NEODYM-Server unter `https://pa.neodymconsulting.com/mcp`. Der Server fragt die drei öffentlichen Quellen ab und bereitet die Ergebnisse auf. Der Quelltext des Servers liegt offen im Repository unter [`worker/`](https://github.com/neodymconsulting/neodym-public-affairs/tree/main/worker).

## Datenschutz

**Verantwortlich:** Matthias Wagner (NEODYM), kontakt@neodymconsulting.com, Impressum auf [neodymconsulting.com](https://neodymconsulting.com).

**Welche Daten erhoben werden:** Der Server erhält nur die Werkzeug-Aufrufe, die Claude sendet: Themenname, Suchbegriffe, Datumsangaben und Ausschussnamen. Er erhält keine Gesprächsinhalte, keine Dateien und keine Angaben zu deinem Claude-Konto. Wie jeder Webserver sieht er technisch die IP-Adresse der Anfrage; diese kommt von Anthropics Infrastruktur, nicht von deinem Gerät.

**Öffentliche Daten über Dritte:** Die Quellen enthalten bereits veröffentlichte Personendaten: Namen und Funktionen von Abgeordneten und Regierungsmitgliedern sowie Namen von im Lobbyregister eingetragenen Interessenvertretern. Der Server gibt sie mit Link auf die Originalquelle wieder und legt keine eigenen Profile an.

**Wofür und wie lange:** Die Suchbegriffe werden ausschließlich verwendet, um die Quellen abzufragen. Der Server speichert keine Anfragen und keine Nutzerprofile. Die Antworten der öffentlichen Quellen werden bis zu 24 Stunden im Cloudflare-Cache vorgehalten, damit gleiche Abfragen die Quellen nicht erneut belasten; sie enthalten keine Daten über dich. Es gibt kein Tracking und keine Werbung.

**Weitergabe an Dritte:** Die Suchbegriffe gehen an die drei Datenquellen: Deutscher Bundestag (search.dip.bundestag.de, api.lobbyregister.bundestag.de, www.lobbyregister.bundestag.de) und abgeordnetenwatch.de (Parlamentwatch e.V.). Betrieben wird der Server bei Cloudflare, Inc. als Auftragsverarbeiter. Sonst gibt niemand die Daten weiter.

**Aufbewahrung:** keine Speicherung von Anfragen; Cache der öffentlichen Quelldaten höchstens 24 Stunden; technische Protokolle bei Cloudflare nach deren Standardfristen.

**Kontakt und Rechte:** Fragen, Auskunft oder Widerspruch an kontakt@neodymconsulting.com. Die ausführliche Datenschutzerklärung: [Datenschutzerklärung NEODYM Public Affairs](https://github.com/neodymconsulting/neodym-public-affairs/blob/main/docs/datenschutz-public-affairs.md).

## Grenzen

- Referentenentwürfe stehen nicht im DIP, erst der Regierungsentwurf. Vorher zeigt das Lobbyregister die Vorphase.
- Die DIP-Titelsuche findet ganze Wörter; Claude erzeugt deshalb mehrere Wortformen.
- Lobby-Ausgaben sind Selbstangaben in Spannen und gelten für die gesamte Interessenvertretung einer Organisation.
- Es gibt keinen gespeicherten Verlauf. Neuigkeiten fragst du über ein Datum ab („neu seit …“).

## Nutzungsbedingungen der Daten

Die Daten gehören den Anbietern. DIP verlangt bei kommerzieller Nutzung eine Quellenangabe mit Link auf dip.bundestag.de. Für das Lobbyregister gilt „© Deutscher Bundestag“ mit Pflicht zur Quellenangabe. abgeordnetenwatch.de stellt die Daten unter CC0 bereit. Jedes Briefing enthält die Quellenzeile.

## Über NEODYM

Entwickelt von Matthias Wagner, NEODYM. Kommunikationsstrategie mit klaren Zielen, Daten und Belegen: Medienanalyse, Public Affairs und Datenmanagement aus Berlin. [neodymconsulting.com](https://neodymconsulting.com) · kontakt@neodymconsulting.com

Lizenz: MIT
