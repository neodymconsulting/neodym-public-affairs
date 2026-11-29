---
name: public-affairs-briefing
description: Erstellt Public-Affairs-Briefings und Stakeholder-Mappings zu Themen der deutschen Bundespolitik aus Bundestag (DIP), Lobbyregister und abgeordnetenwatch.de. Verwenden, wenn jemand ein politisches Thema, Gesetzesvorhaben oder eine Reform monitoren will, fragt, wer im Bundestag oder in Verbänden zu einem Thema aktiv ist, welche Stellungnahmen es gibt, wie ein Ausschuss besetzt ist, oder ein Lagebild, Issue-Monitoring oder Stakeholder-Map braucht, etwa „Was tut sich beim Primärversorgungssystem?“ oder „Wer lobbyiert zur Krankenhausreform?“.
---

# Public-Affairs-Briefing

Arbeite mit den Tools des MCP-Servers `neodym-public-affairs`. Antworte in der Sprache der Person, standardmäßig Deutsch.

## Ablauf

1. **Thema schärfen.** Kläre nur, was fehlt: Thema und Zeitraum (Standard: aktuelle 21. Wahlperiode). Den Ausschuss leitet das Tool aus dem DIP ab; frag nicht danach. Frag höchstens einmal nach.

2. **Suchbegriffe bauen.** Lies `references/suchbegriffe.md`. Erzeuge drei Listen:
   - `terms`: kurze Wortstämme als Relevanzfilter (Teilstring-Abgleich)
   - `dip_titel_terms`: vollständige Wortformen, weil DIP nur ganze Wörter im Titel findet
   - `lobby_queries`: höchstens drei spezifische Begriffe für die Volltextsuche im Lobbyregister

   Nenne die Listen der Person in einer Zeile, damit sie korrigieren kann.

3. **Monitoring starten.** Rufe `pa_monitor_topic` mit Thema und Listen auf; `ausschuss_terms` nur setzen, wenn kein Bundestagsvorgang existiert (Auswahl über `pa_list_committees`). Für den geführten Ablauf mit Bestätigung der Begriffe gibt es `/monitor`, für alle Themen auf einmal `/themen`. Für eine schnelle Einzelfrage reichen `pa_dip_search`, `pa_lobbyregister_search` oder `pa_committee_members`.

4. **Bei Key-Fehlern.** Das Plugin bringt die öffentlichen Keys des Bundestags mit. Meldet ein Tool, dass ein Key abgelehnt wurde, ist der öffentliche Key abgelaufen. Gib den Hinweis aus der Meldung weiter: aktueller öffentlicher Key auf der genannten Seite oder ein persönlicher Key per Mail. Rufe `pa_configure_keys` erst auf, wenn die Person den Key in den Chat gibt, und starte dann erneut.

5. **Auswerten, nicht abschreiben.** Das Tool liefert ein Roh-Briefing. Schreibe daraus eine Analyse nach `references/briefing-aufbau.md`. Trenne strikt zwischen dem, was in den Quellen steht, und deiner Einordnung. Kennzeichne Einordnungen als solche.

6. **Quellen und Dateien.** Verlinke jede Aussage auf den Vorgang, die Drucksache oder den Registereintrag aus dem Tool-Ergebnis. Nenne am Ende den Ergebnisordner und die Gephi-Dateien `nodes.csv`/`edges.csv`. Setze die Quellenzeile aus dem Briefing (Pflicht bei kommerzieller Nutzung der DIP-Daten).

## Wiederholte Läufe

Läuft dasselbe Thema erneut, markiert das Tool Neues mit 🆕. Stelle dann das Delta an den Anfang: Was ist seit dem letzten Lauf passiert? Ist nichts neu, sage das in einem Satz.

## Grenzen offen benennen

- Referentenentwürfe stehen nicht im DIP, erst Regierungsentwürfe. Vor dem Kabinett zeigt das Lobbyregister die Vorphase.
- Fehlt eine Quelle im Ergebnis (Fehlerzeile), sage welche und was dadurch fehlt.
- Lobby-Ausgaben sind Selbstangaben in Spannen und beziehen sich auf die gesamte Interessenvertretung der Organisation, nicht auf das Thema.
- Keine Prognosen über Abstimmungsverhalten und keine Bewertung von Parteien. Beschreibe Positionen so, wie die Akteure sie selbst formulieren.
