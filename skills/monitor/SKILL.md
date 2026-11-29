---
name: monitor
description: Startet das Monitoring eines beliebigen bundespolitischen Themas mit NEODYM Public Affairs und liefert ein Briefing. Verwenden bei /monitor, „monitore …“, „beobachte das Thema …“, „starte ein Monitoring zu …“ oder wenn jemand ein neues Thema wie Krankenhausreform, Wärmepumpe, Bürgergeld oder Cannabis-Gesetz verfolgen will.
---

# /monitor – Thema einrichten oder aktualisieren

Das Thema steht hinter dem Befehl oder in der Nachricht. Fehlt es, frage in einem Satz danach und tu sonst nichts.

1. **Bekanntes Thema?** Rufe `pa_list_topics` auf. Ist das Thema schon eingerichtet, rufe `pa_monitor_topic` nur mit `topic` auf (gespeicherte Konfiguration) und gehe zu Schritt 5.

2. **Suchbegriffe ableiten.** Lies `../public-affairs-briefing/references/suchbegriffe.md` und bilde `terms`, `dip_titel_terms` und `lobby_queries`. Denk an Fachbegriff, Alltagsbegriff, Gesetzesnamen samt Abkürzung und einen kurzen Stamm gegen Tippfehler.

3. **Kurz bestätigen lassen.** Zeige die drei Listen als kompakten Block, eine Zeile pro Liste, und frage: „Passt das, oder soll ich etwas ändern?“ Starte erst nach der Antwort. Sagt die Person „mach einfach“ oder hat sie vorher schon Begriffe genannt, starte sofort.

4. **Starten.** Rufe `pa_monitor_topic` mit Thema und Listen auf. Lass `ausschuss_terms` leer, dann übernimmt das Tool den federführenden Ausschuss aus dem DIP. Nur wenn das Thema noch gar nicht im Bundestag ist und die Person den Ausschuss wissen will, wähle ihn mit `pa_list_committees` aus und übergib ihn.

5. **Briefing schreiben** nach `../public-affairs-briefing/SKILL.md` (Abschnitte, Belege, Grenzen). Bei Wiederholung zuerst das Delta.

6. **Abschluss.** Nenne in einer Zeile den Ergebnisordner und dass `/themen` alle Themen auf einmal aktualisiert.

Bei Treffern null in allen Quellen: Sag das, schlage zwei konkrete alternative Begriffe vor und biete einen zweiten Lauf an. Kein leeres Briefing schreiben.
