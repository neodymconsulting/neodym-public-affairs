# Datenschutzerklärung – NEODYM Public Affairs (Plugin und Connector)

*Stand: 29. November 2026*

## 1. Verantwortlicher

Matthias Wagner (NEODYM), Kontakt: kontakt@neodymconsulting.com. Vollständige Anschrift im Impressum auf neodymconsulting.com.

## 2. Worum es geht

NEODYM Public Affairs ist ein Werkzeug für Claude (Plugin und MCP-Connector). Es ruft öffentliche Daten aus dem Dokumentations- und Informationssystem des Bundestags (DIP), dem Lobbyregister des Bundestags und von abgeordnetenwatch.de ab und bereitet sie als Briefing auf. Der Server läuft unter pa.neodymconsulting.com.

## 3. Welche Daten verarbeitet werden

Der Server erhält ausschließlich die Werkzeug-Aufrufe, die Claude im Auftrag der nutzenden Person sendet:

- Themenname, Suchbegriffe, Datumsangaben, Ausschussnamen, Auswahl der Quellen

Der Server erhält **keine** Gesprächsinhalte, keine hochgeladenen Dateien, keine Namen, E-Mail-Adressen oder Kontodaten der Nutzenden. Technisch bedingt verarbeitet der Hosting-Anbieter die IP-Adresse der anfragenden Verbindung; diese Verbindung stammt von der Infrastruktur von Anthropic, nicht vom Gerät der nutzenden Person.

## 3a. Öffentliche Daten über Dritte

Die abgerufenen Quellen enthalten personenbezogene Daten, die dort bereits öffentlich sind: Namen, Funktionen und Fraktionszugehörigkeit von Abgeordneten und Regierungsmitgliedern, Redebeiträge und Anfragen im Bundestag sowie Namen von im Lobbyregister eingetragenen Interessenvertreterinnen und -vertretern samt ihren Eintragungen. Der Server gibt diese Angaben unverändert und mit Link auf die Originalquelle wieder. Er legt keine eigenen Profile an und speichert diese Daten nicht über den in Abschnitt 5 genannten Cache hinaus. Rechtsgrundlage ist Art. 6 Abs. 1 lit. f DSGVO (berechtigtes Interesse an der Information über öffentliche politische Vorgänge); die Daten werden von den Quellen auf gesetzlicher Grundlage veröffentlicht (u. a. Lobbyregistergesetz). Betroffene können sich mit Fragen jederzeit an kontakt@neodymconsulting.com wenden; Berichtigungen erfolgen an der jeweiligen Quelle.

## 4. Zweck und Rechtsgrundlage

Die Suchbegriffe werden ausschließlich verwendet, um die genannten öffentlichen Quellen abzufragen und das Ergebnis zurückzugeben (Art. 6 Abs. 1 lit. b DSGVO, Bereitstellung des angefragten Dienstes; hilfsweise lit. f, berechtigtes Interesse am sicheren Betrieb).

## 5. Speicherung und Löschung

- Anfragen und Suchbegriffe werden nicht gespeichert. Es gibt keine Nutzerprofile, kein Tracking und keine Werbung.
- Die Antworten der öffentlichen Quellen werden im Cache des Hosting-Anbieters höchstens 24 Stunden vorgehalten. Sie enthalten keine Daten über die nutzende Person, wohl aber die in Abschnitt 3a genannten öffentlichen Daten über Dritte.
- Technische Protokolle des Hosting-Anbieters werden nach dessen Standardfristen gelöscht.

## 6. Empfänger und Auftragsverarbeitung

- **Hosting:** Cloudflare, Inc., 101 Townsend St, San Francisco, CA 94107, USA, als Auftragsverarbeiter. Übermittlung in die USA auf Grundlage des EU-U.S. Data Privacy Framework bzw. der EU-Standardvertragsklauseln.
- **Datenquellen:** Deutscher Bundestag (search.dip.bundestag.de, api.lobbyregister.bundestag.de, www.lobbyregister.bundestag.de) und Parlamentwatch e.V. (abgeordnetenwatch.de). Diese erhalten die Suchbegriffe als Teil der Abfrage.
- **Anthropic:** Die Nutzung von Claude selbst unterliegt der Datenschutzerklärung von Anthropic.

## 7. Rechte der Betroffenen

Auskunft, Berichtigung, Löschung, Einschränkung, Datenübertragbarkeit und Widerspruch nach Art. 15–21 DSGVO: formlos an kontakt@neodymconsulting.com. Beschwerderecht bei einer Datenschutzaufsichtsbehörde, etwa der Berliner Beauftragten für Datenschutz und Informationsfreiheit.

## 8. Änderungen

Ändert sich der Funktionsumfang, wird diese Erklärung angepasst. Die jeweils aktuelle Fassung steht unter https://github.com/neodymconsulting/neodym-public-affairs/blob/main/docs/datenschutz-public-affairs.md.
