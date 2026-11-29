---
name: themen
description: Zeigt alle mit NEODYM Public Affairs überwachten Themen und aktualisiert sie auf Wunsch gesammelt mit einem Überblick, was neu ist. Verwenden bei /themen, „meine Themen“, „was gibt es Neues“, „aktualisiere alle Themen“, „Wochenupdate“ oder „welche Themen beobachte ich“.
---

# /themen – Überblick und Update

1. Rufe `pa_list_topics` auf. Gibt es keine Themen, sag das und verweise auf `/monitor <Thema>`.

2. Zeige eine Tabelle: Thema | letzter Lauf (Datum) | Objekte | neu beim letzten Lauf | Fehler ja/nein.

3. Will die Person aktualisieren („alle“, „update“, oder sie nennt einzelne Themen), rufe `pa_monitor_topic` für jedes gewählte Thema nur mit `topic` auf, eins nach dem anderen. Ohne klaren Wunsch frage einmal: „Soll ich alle aktualisieren?“

4. Fasse das Ergebnis als **Delta-Überblick** zusammen, nicht als volle Briefings:
   - pro Thema: Zahl neuer Objekte, die 3 wichtigsten Neuigkeiten (neue Vorgänge, neue Positionspapiere, neue Organisationen), jeweils mit Link
   - Themen ohne Neuigkeiten in einer Sammelzeile
   - aufgetretene Quellenfehler

5. Biete an, für ein Thema das volle Briefing zu schreiben.
