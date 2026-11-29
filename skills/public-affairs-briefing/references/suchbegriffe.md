# Suchbegriffe bauen

## Wie die Quellen suchen

| Quelle | Suche | Folge für die Begriffe |
|---|---|---|
| DIP (`f.titel`) | ganze Wörter im Titel | „Primärarzt“ findet „Primärarztsystem“ nicht. Jede relevante Komposition einzeln aufnehmen. |
| Lobbyregister (`q`) | Volltext über den ganzen Registereintrag | Liefert komplette Einträge (MB-Bereich). Spezifisch bleiben, höchstens drei Suchen. „Gesundheit“ allein ist zu breit. |
| Relevanzfilter (`terms`) | Teilstring, Groß/Klein egal | Wortstämme reichen: „Primärversorgung“ trifft „Primärversorgungssystem“ und „-praxen“. |

## Vorgehen

1. Fachbegriff, Alltagsbegriff, Begriff aus Koalitionsvertrag und Ministerium sammeln (z. B. Primärversorgungssystem / Primärarztsystem / Hausarztmodell).
2. Bekannte Gesetzesnamen und Abkürzungen ergänzen (z. B. GVSG, GeDIG), wenn das Thema an ein Gesetz gekoppelt ist.
3. Umlaute ausschreiben, nicht ersetzen: „Primärärzt“ statt „Primaeraerzt“.
4. Einen kurzen Stamm für Tippfehler in den Registerdaten ergänzen, z. B. „Primärvers“ (im Lobbyregister steht auch „Primärversorungssystem“).
5. Zu allgemeine Wörter weglassen („Reform“, „Versorgung“), sie fluten die Ergebnisse.

## Beispiel: Primärversorgungssystem

```json
{
  "topic": "Primärversorgungssystem",
  "terms": ["Primärversorgung", "Primärvers", "Primärarzt", "primärärzt", "hausarztzentrierte Versorgung", "Patientensteuerung", "Ersteinschätzung"],
  "dip_titel_terms": ["Primärversorgung", "Primärversorgungssystem", "Primärarztsystem", "Primärarztversorgung", "Patientensteuerung", "hausarztzentrierte"],
  "lobby_queries": ["Primärversorgungssystem", "Primärarztsystem", "Primärversorgung"],
  "ausschuss_terms": ["Gesundheit"]
}
```
