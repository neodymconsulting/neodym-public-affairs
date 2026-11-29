# NEODYM Public Affairs

![NEODYM Public Affairs](.claude-plugin/icon.png)

Public-Affairs-Monitoring für die deutsche Bundespolitik, direkt in Claude. Du nennst ein Thema, Claude stellt ein belegtes Briefing aus drei offenen Quellen zusammen:

- **Bundestag (DIP):** Anträge, Anfragen und Gesetzentwürfe mit Drucksachen, Plenarberatungen, Rednerinnen und Rednern sowie Ausschussüberweisungen
- **Lobbyregister des Bundestags:** Interessenvertreter, eingetragene Regelungsvorhaben, Stellungnahmen mit Versanddatum und Adressaten, angegebene Lobby-Ausgaben
- **abgeordnetenwatch.de:** Besetzung des zuständigen Ausschusses mit Fraktion und Funktion, namentliche Abstimmungen

Wiederholte Läufe zeigen, was seit dem letzten Mal neu ist. Jedes Ergebnis liegt auch als Tabelle (Excel, Power BI) und als Akteursnetzwerk für Gephi vor.

## Installation

- **claude.ai / Cowork:** Customize › Plugins › Hinzufügen › Marketplace hinzufügen, Repository `neodymconsulting/neodym-public-affairs` eintragen, dann das Plugin installieren.
- **Claude Code:**

```
/plugin install neodym-public-affairs --marketplace neodymconsulting/neodym-public-affairs
```

## Nutzung

Zwei Befehle im Chat, für jedes bundespolitische Thema:

- **`/monitor <Thema>`** richtet ein Thema ein oder aktualisiert es. Claude schlägt passende Suchbegriffe vor, du bestätigst oder korrigierst, dann kommt das Briefing. Den zuständigen Bundestagsausschuss übernimmt das Plugin aus der federführenden Überweisung.
- **`/themen`** zeigt alle Themen, die du beobachtest, und aktualisiert sie auf Wunsch gesammelt, mit einem Überblick, was seit dem letzten Lauf neu ist.

Oder ganz normal fragen:

> Was tut sich beim Primärversorgungssystem? Erstelle ein Briefing.

> Welche Verbände haben Stellungnahmen zur Krankenhausreform an den Bundestag geschickt?

> Wer sitzt im Gesundheitsausschuss, und wer davon hat zum Thema geredet?

Jede Aussage im Briefing ist mit der Drucksache, dem Vorgang oder dem Registereintrag verlinkt. Lobbyregister-Treffer werden getrennt: Kernbezug (Begriff im Titel des Vorhabens) kommt ins Briefing, Randbezug (Begriff nur im Fließtext) bleibt in der Tabelle. Mehrfach versandte Positionspapiere zählen einmal, die Versände stehen daneben.

## Voraussetzungen

- Claude Code oder Cowork auf deinem eigenen Rechner. Das Plugin startet einen lokalen Server; im Web-Chat auf claude.ai läuft dieser nicht.
- Python 3.10 oder neuer, aufrufbar als `python3`. Keine zusätzlichen Pakete nötig. Unter Windows prüfen mit `python3 --version` in PowerShell; fehlt der Befehl, Python über den [Python Install Manager](https://www.python.org/downloads/) oder den Microsoft Store installieren.

## API-Keys

Das Plugin funktioniert ohne Einrichtung. Es enthält die öffentlichen Schlüssel, die der Deutsche Bundestag für DIP und Lobbyregister ohne Registrierung für alle bereitstellt (Stand November 2026).

Diese öffentlichen Schlüssel sind befristet und werden vom Bundestag getauscht. Deshalb gilt diese Reihenfolge:

1. persönlicher Key aus der Umgebungsvariable `DIP_API_KEY` bzw. `LOBBYREGISTER_API_KEY` oder per Chat hinterlegt
2. nur Lobbyregister: der aktuell veröffentlichte Key von der [Open-Data-Seite](https://www.lobbyregister.bundestag.de/informationen-und-hilfe/open-data-1049716)
3. der eingebaute öffentliche Key

Lehnt eine Quelle den Key ab, sagt Claude, wo es den aktuellen gibt. Für Dauerbetrieb lohnt ein persönlicher, unbefristeter Key: DIP formlos per Mail an parlamentsdokumentation@bundestag.de, Lobbyregister an lobbyregister@bundestag.de. abgeordnetenwatch.de braucht keinen Key.

## Welche Daten wohin gehen

Das Plugin sendet nur Suchbegriffe und Abfrageparameter, keine Gesprächsinhalte, und nur an diese Adressen:

| Ziel | Zweck |
|---|---|
| `search.dip.bundestag.de` | Vorgänge und Vorgangspositionen, mit deinem DIP-Key |
| `api.lobbyregister.bundestag.de` | Suche im Lobbyregister, mit Key |
| `www.lobbyregister.bundestag.de` | nur die Open-Data-Seite, um den öffentlichen Key zu lesen, wenn keiner hinterlegt ist |
| `www.abgeordnetenwatch.de` | Wahlperiode, Ausschüsse, Mitgliedschaften, Abstimmungen |

Lokal schreibt das Plugin:

- `~/NEODYM-Public-Affairs/<thema>/`: `briefing.md`, `items.csv`, `edges.csv`, `nodes.csv`, `public_affairs.sqlite` (Verlauf), `topic.json`, außerdem einen Antwort-Cache in `~/NEODYM-Public-Affairs/.cache/`
- `~/.config/neodym-public-affairs/keys.json`: nur, wenn du eigene Keys hinterlegst (Dateirechte 600)

Ordner ändern mit `PA_DATA_DIR` und `PA_CONFIG_DIR`. Es gibt keine Telemetrie und keine weiteren Server.

## Werkzeuge

| Tool | Zweck |
|---|---|
| `pa_monitor_topic` | Monitoring eines Themas; schreibt Briefing und Dateien. Nur mit Themenname: Wiederholung mit gespeicherten Einstellungen |
| `pa_list_topics` | bisher beobachtete Themen mit letztem Lauf |
| `pa_dip_search` | schnelle Suche nach Bundestagsvorgängen |
| `pa_lobbyregister_search` | Organisationen, Regelungsvorhaben und Stellungnahmen zu einem Begriff |
| `pa_committee_members` | Ausschussbesetzung mit Fraktion und Rolle |
| `pa_list_committees` | Ausschüsse der aktuellen Wahlperiode |
| `pa_configure_keys` | Keys lokal speichern oder Status anzeigen |

## Grenzen

- Referentenentwürfe stehen nicht im DIP, erst der Regierungsentwurf. Vorher zeigt das Lobbyregister die Vorphase.
- Die DIP-Titelsuche findet ganze Wörter; das Plugin erzeugt deshalb mehrere Wortformen.
- Lobby-Ausgaben sind Selbstangaben in Spannen und gelten für die gesamte Interessenvertretung einer Organisation.

## Nutzungsbedingungen der Daten

Die Daten gehören den Anbietern. DIP verlangt bei kommerzieller Nutzung eine Quellenangabe mit Link auf dip.bundestag.de. Für das Lobbyregister gilt „© Deutscher Bundestag“ mit Pflicht zur Quellenangabe. abgeordnetenwatch.de stellt die Daten unter CC0 bereit. Jedes Briefing enthält die Quellenzeile.

## Über NEODYM

Entwickelt von Matthias Wagner, NEODYM. Kommunikationsstrategie mit klaren Zielen, Daten und Belegen – Medienanalyse, Public Affairs und Datenmanagement aus Berlin: [neodymconsulting.com](https://neodymconsulting.com) · kontakt@neodymconsulting.com

Lizenz: MIT
