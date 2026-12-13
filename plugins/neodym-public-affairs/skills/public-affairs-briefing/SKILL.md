---
name: public-affairs-briefing
description: Erstellt Public-Affairs-Briefings und Stakeholder-Mappings zu Themen der deutschen Bundespolitik aus Bundestag (DIP), Lobbyregister und abgeordnetenwatch. Verwenden, wenn jemand ein politisches Thema, Gesetzesvorhaben oder eine Reform monitoren will, fragt, wer im Bundestag oder in Verbänden zu einem Thema aktiv ist, welche Stellungnahmen es gibt, wie ein Ausschuss besetzt ist, oder ein Lagebild, Issue-Monitoring oder eine Stakeholder-Map braucht, etwa „Was tut sich beim Primärversorgungssystem?“ oder „Wer lobbyiert zur Krankenhausreform?“.
---

# Public-Affairs-Briefing

Arbeite mit den Tools des Connectors `neodym-public-affairs`. Antworte in der Sprache der Person, standardmäßig Deutsch.

## Ablauf

1. **Thema schärfen.** Kläre nur, was fehlt: Thema und, falls es um Neuigkeiten geht, seit wann. Den Ausschuss leitet das Tool aus dem DIP ab; frag nicht danach. Frag höchstens einmal nach.

2. **Suchbegriffe bauen.** Lies `references/suchbegriffe.md`. Erzeuge drei Listen:
   - `terms`: kurze Wortstämme als Relevanzfilter (Teilstring-Abgleich)
   - `dip_titel_terms`: vollständige Wortformen, weil DIP nur ganze Wörter im Titel findet
   - `lobby_queries`: höchstens drei spezifische Begriffe für die Volltextsuche im Lobbyregister

   Nenne die Listen der Person in einer Zeile, damit sie korrigieren kann.

3. **Abrufen.** Rufe `pa_monitor_topic` mit Thema und Listen auf. Setze `seit` (JJJJ-MM-TT), wenn die Person wissen will, was neu ist; dann markiert das Tool neuere Einträge mit 🆕. `ausschuss_terms` nur setzen, wenn kein Bundestagsvorgang existiert (Auswahl über `pa_list_committees`). Für Einzelfragen reichen `pa_dip_search`, `pa_lobbyregister_search` oder `pa_committee_members`.

4. **Fehlerzeilen ernst nehmen.** Meldet das Briefing, dass eine Quelle fehlt oder ein Key abgelehnt wurde, sag das offen und nenne, was dadurch im Bild fehlt. Ein abgelehnter Key liegt am Server: verweise auf den Kontakt, den die Fehlerzeile nennt.

5. **Auswerten, nicht abschreiben.** Das Tool liefert ein Roh-Briefing. Schreibe daraus eine Analyse nach `references/briefing-aufbau.md`. Trenne strikt zwischen dem, was in den Quellen steht, und deiner Einordnung. Kennzeichne Einordnungen als solche.

6. **Quellen.** Verlinke jede Aussage auf den Vorgang, die Drucksache oder den Registereintrag aus dem Tool-Ergebnis. Übernimm die Quellenzeile aus dem Briefing; bei kommerzieller Nutzung der DIP-Daten ist sie Pflicht.

## Grenzen offen benennen

- Referentenentwürfe stehen nicht im DIP, erst Regierungsentwürfe. Vor dem Kabinett zeigt das Lobbyregister die Vorphase.
- Lobby-Ausgaben sind Selbstangaben in Spannen und beziehen sich auf die gesamte Interessenvertretung der Organisation, nicht auf das Thema.
- Mehrfach versandte Papiere sind eine Position, nicht mehrere. Zähle Papiere, nicht Versände.
- Keine Prognosen über Abstimmungsverhalten und keine Bewertung von Parteien. Beschreibe Positionen so, wie die Akteure sie selbst formulieren.
