# Server: NEODYM Public Affairs (Cloudflare Worker)

Remote-MCP-Server für das Plugin `neodym-public-affairs`. Eine Datei (`worker.js`), keine Abhängigkeiten, kein Build-Schritt.

- Endpunkt: `POST /mcp` (MCP Streamable HTTP, zustandslos, JSON-Antworten)
- Infoseite: `GET /`, Statusprüfung: `GET /health`
- Fünf Tools, alle nur lesend: `pa_monitor_topic`, `pa_dip_search`, `pa_lobbyregister_search`, `pa_committee_members`, `pa_list_committees`
- Antworten der Quellen werden im Cloudflare-Cache gehalten (DIP und abgeordnetenwatch 6 h, Lobbyregister 24 h). Anfragen werden nicht gespeichert.

## Einrichten im Cloudflare-Dashboard

Voraussetzung: **Workers Paid** (5 $/Monat). Der kostenlose Tarif erlaubt 10 ms Rechenzeit pro Anfrage; das Auswerten der Lobbyregister-Antworten braucht mehr.

1. **Workers & Pages** › **Create** › Worker aus der Vorlage **Hello world** anlegen, Name `neodym-public-affairs`, **Deploy**.
2. **Edit code**, den Inhalt von `worker.js` komplett einfügen, **Deploy**.
3. **Settings** › **Variables and Secrets** › **Add**, Typ **Secret**:
   - `DIP_API_KEY`: öffentlicher Key von dip.bundestag.de › Hilfe › API, besser ein persönlicher (Mail an parlamentsdokumentation@bundestag.de)
   - `LOBBYREGISTER_API_KEY`: Key von der Open-Data-Seite des Lobbyregisters, besser ein persönlicher (lobbyregister@bundestag.de). Ohne diesen Secret liest der Server den öffentlichen Key selbst von der Open-Data-Seite.
   
   Dann **Deploy**.
4. **Settings** › **Domains & Routes** › **Add** › **Custom Domain**: `pa.neodymconsulting.com`, **Add Custom Domain**.
5. Optional unter **Settings**: CPU-Limit auf 60 000 ms setzen und `workers.dev` abschalten.

## Prüfen

```
https://pa.neodymconsulting.com/health   →  {"ok":true,"version":"1.0.0"}
```

Dann in claude.ai unter Customize › Connectors einen eigenen Connector mit `https://pa.neodymconsulting.com/mcp` hinzufügen und jedes Tool einmal aufrufen. Das verlangt die Einreichung im Verzeichnis.

## Tests

```
node worker/test/worker.test.mjs
```

Offline gegen Fixtures im Format der echten API-Antworten: Protokoll, alle Tools, Briefing, Kern-/Randfilter, Mehrfachversand, Fehlerfälle.

## Wenn ein Key abläuft

Die öffentlichen Bundestags-Keys sind befristet. Lehnt eine Quelle ab, meldet das Briefing „Zugang abgelehnt“. Dann den Secret im Dashboard ersetzen. Mit persönlichen Keys passiert das nicht.
