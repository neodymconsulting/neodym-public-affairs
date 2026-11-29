---
name: monitor
description: Startet das Monitoring eines beliebigen bundespolitischen Themas mit NEODYM Public Affairs und liefert ein Briefing. Verwenden bei /monitor, „monitore …“, „beobachte das Thema …“, „starte ein Monitoring zu …“, „was ist neu bei …“ oder wenn jemand ein Thema wie Krankenhausreform, Wärmepumpe, Bürgergeld oder Cannabis-Gesetz verfolgen will.
---

# /monitor – Thema abrufen

Das Thema steht hinter dem Befehl oder in der Nachricht. Fehlt es, frage in einem Satz danach und tu sonst nichts.

1. **Suchbegriffe ableiten.** Lies `../public-affairs-briefing/references/suchbegriffe.md` und bilde `terms`, `dip_titel_terms` und `lobby_queries`. Denk an Fachbegriff, Alltagsbegriff, Gesetzesnamen samt Abkürzung und einen kurzen Stamm gegen Tippfehler.

2. **Kurz bestätigen lassen.** Zeige die drei Listen als kompakten Block, eine Zeile pro Liste, und frage: „Passt das, oder soll ich etwas ändern?“ Starte erst nach der Antwort. Sagt die Person „mach einfach“ oder hat sie die Begriffe schon genannt, starte sofort.

3. **Neuigkeiten?** Fragt die Person nach dem, was neu ist, oder wurde das Thema in dieser Unterhaltung schon abgerufen, setze `seit` auf das Datum des letzten Abrufs oder auf das Datum, das sie nennt. Sonst ohne `seit`.

4. **Abrufen.** Rufe `pa_monitor_topic` mit Thema, Listen und gegebenenfalls `seit` auf. Lass `ausschuss_terms` leer.

5. **Briefing schreiben** nach `../public-affairs-briefing/SKILL.md`. Mit `seit` zuerst das Delta: was ist neu, mit Links.

6. **Abschluss.** Biete in einer Zeile an, das Thema später mit „was ist neu bei …“ erneut abzurufen.

Bei null Treffern in allen Quellen: Sag das, schlage zwei konkrete alternative Begriffe vor und biete einen zweiten Lauf an. Kein leeres Briefing schreiben.
