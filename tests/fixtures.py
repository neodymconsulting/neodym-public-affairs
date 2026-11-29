"""Offline-Fixtures im Format der echten API-Antworten.

Feldnamen und Beispielwerte stammen aus Live-Abfragen vom 29.11.2026
(DIP Vorgang 328213 / Vorgangspositionen, Lobbyregister-Suche "Primärversorgungssystem").
Gekürzt und an einzelnen Stellen ergänzt (markiert mit # synthetisch), damit alle Zweige getestet werden.
"""

DIP_VORGANG = {
    "numFound": 2, "cursor": "AoE=",
    "documents": [
        {"id": "328213", "typ": "Vorgang", "vorgangstyp": "Antrag", "wahlperiode": 21,
         "titel": "Primärversorgung gesetzlich verankern - Die Versorgung der Patientinnen und Patienten bedarfsgerecht steuern, Fachkräfte entlasten",
         "beratungsstand": "Überwiesen", "datum": "2026-03-18",
         "initiative": ["Fraktion BÜNDNIS 90/DIE GRÜNEN"], "sachgebiet": ["Gesundheit"],
         "deskriptor": [{"name": "Primärversorgung", "typ": "Sachbegriffe"}],
         "abstract": "Primärversorgungspraxen, Patientensteuerung, Ersteinschätzung"},  # abstract synthetisch
        {"id": "324182", "typ": "Vorgang", "vorgangstyp": "Kleine Anfrage", "wahlperiode": 21,
         "titel": "Hausärztliche Strukturen als zentraler Bestandteil einer guten Primärversorgung in Deutschland",
         "beratungsstand": "Beantwortet", "datum": "2025-08-19",
         "initiative": ["Fraktion BÜNDNIS 90/DIE GRÜNEN"]},
    ],
}

DIP_POSITIONEN_328213 = {
    "numFound": 2, "cursor": "AoE=",
    "documents": [
        {"id": "680958", "vorgangsposition": "Antrag", "dokumentart": "Drucksache", "datum": "2025-11-14",
         "titel": "Primärversorgung gesetzlich verankern", "vorgang_id": "328213", "zuordnung": "BT",
         "fundstelle": {"dokumentnummer": "21/2823", "pdf_url": "https://dserver.bundestag.de/btd/21/028/2102823.pdf",
                        "urheber": ["Fraktion BÜNDNIS 90/DIE GRÜNEN"]},
         "aktivitaet_anzeige": [
             {"aktivitaetsart": "Antrag", "titel": "Dr. Armin Grau, MdB, BÜNDNIS 90/DIE GRÜNEN"},
             {"aktivitaetsart": "Antrag", "titel": "Dr. Janosch Dahmen, MdB, BÜNDNIS 90/DIE GRÜNEN"}]},
        {"id": "688800", "vorgangsposition": "Beratung", "dokumentart": "Plenarprotokoll", "datum": "2026-03-18",
         "titel": "Primärversorgung gesetzlich verankern", "vorgang_id": "328213", "zuordnung": "BT",
         "fundstelle": {"dokumentnummer": "21/64", "pdf_url": "https://dserver.bundestag.de/btp/21/21064.pdf#P.7736", "urheber": []},
         "aktivitaet_anzeige": [
             {"aktivitaetsart": "Rede", "titel": "Dr. Armin Grau, MdB, BÜNDNIS 90/DIE GRÜNEN", "seite": "7736B"},
             {"aktivitaetsart": "Rede", "titel": "Dr. Hans Theiss, MdB, CDU/CSU", "seite": "7737B"},
             {"aktivitaetsart": "Rede", "titel": "Joachim Bloch, MdB, AfD", "seite": "7738A"},
             {"aktivitaetsart": "Rede", "titel": "Dr. Lina Seitzl, MdB, SPD", "seite": "7738C"}],
         "ueberweisung": [
             {"ausschuss": "Ausschuss für Gesundheit", "ausschuss_kuerzel": "AfG", "federfuehrung": True},
             {"ausschuss": "Ausschuss für Recht und Verbraucherschutz", "ausschuss_kuerzel": "AfRechtVer", "federfuehrung": False}]},
    ],
}

EMPTY_DIP = {"numFound": 0, "cursor": None, "documents": []}

LOBBY_SEARCH = {
    "source": "Deutscher Bundestag, Lobbyregister", "resultCount": 2, "totalResultCount": 2,
    "results": [
        {"registerNumber": "R002706", "lobbyistIdentity": {"name": "BKK Dachverband e.V."},
         "activitiesAndInterests": {"fieldsOfInterest": [{"code": "FOI_HEALTH_CARE", "de": "Gesundheitsversorgung"}]},
         "financialExpenses": {"financialExpensesEuro": {"from": 1840001, "to": 1850000},
                               "relatedFiscalYearStart": "2025-01-01", "relatedFiscalYearEnd": "2025-12-31"},
         "regulatoryProjects": {"regulatoryProjects": [
             {"regulatoryProjectNumber": "RV0099001", "title": "Primärversorgungssystem einführen",  # synthetisch
              "description": "Verbindliche Ersteinschätzung und Steuerung durch Primärversorgungspraxen."},
             {"regulatoryProjectNumber": "RV0099002", "title": "Pflegereform", "description": {"de": "Pflegeversicherung"}},
             {"regulatoryProjectNumber": "RV0099003", "title": {"de": "Patientensteuerung stärken"}, "description": None},
             {"regulatoryProjectNumber": "RV0099004", "title": "Reform der Notfallversorgung",   # Randbezug
              "description": "Verzahnung mit dem künftigen Primärversorgungssystem."}]},
         "statements": {"statements": [
             {"regulatoryProjectNumber": "RV0099001", "regulatoryProjectTitle": "Primärversorgungssystem einführen",
              "pdfUrl": "https://www.lobbyregister.bundestag.de/media/x/SG2602110016.pdf",
              "text": {"text": "Wir fordern eine verbindliche Ersteinschätzung.", "textType": "STATEMENT"},  # Objekt wie im Live-Lauf
              "recipientGroups": [{"sendingDate": "2026-02-11",
                                   "recipients": {"federalGovernment": [{"title": "Bundesministerium für Gesundheit", "shortTitle": "BMG"}],
                                                  "parliament": [{"title": "Mitglieder des Bundestages", "shortTitle": "MdB"}]}}]},
             {"regulatoryProjectNumber": "RV0099001", "regulatoryProjectTitle": "Primärversorgungssystem einführen",  # Zweitversand
              "pdfUrl": "https://www.lobbyregister.bundestag.de/media/x/SG2605060001.pdf",
              "recipientGroups": [{"sendingDate": "2026-05-06", "recipients": {"parliament": [{"code": "MEMBERS_OF_PARLIAMENT"}]}}]},
             {"regulatoryProjectTitle": "Modernisierung der Hilfsmittelversorgung",   # Randbezug wie im Live-Lauf
              "text": {"text": "… auch für die künftige Primärversorgung relevant …"},
              "pdfUrl": "https://www.lobbyregister.bundestag.de/media/y/SG2611170009.pdf",
              "recipientGroups": [{"sendingDate": "2026-11-16", "recipients": {"federalGovernment": [{"shortTitle": "BKAmt"}]}}]}]}},
        {"registerNumber": "R001211", "lobbyistIdentity": {"name": "Verbraucherzentrale Bundesverband e.V."},
         "regulatoryProjects": {"regulatoryProjects": [
             {"regulatoryProjectNumber": "RV0022920", "title": "Primärversorgungssystem patientenorientiert ausgestalten",
              "description": "Steuerung darf Patient:innen nicht bevormunden, sondern muss auf Freiwilligkeit basieren.",
              "draftBill": {"title": "Gesetz für Daten und digitale Innovation im Gesundheitswesen"}}]},
         "statements": {"statements": []}},
    ],
}

AW_PERIODS = {"meta": {"result": {"total": 2}}, "data": [
    {"id": 128, "label": "Bundestag 2021 - 2025", "start_date_period": "2021-09-26", "end_date_period": "2025-03-24"},
    {"id": 161, "label": "Bundestag 2025 - 2029", "start_date_period": "2025-03-25", "end_date_period": "2029-03-24"}]}  # IDs synthetisch

AW_MANDATES = {"meta": {"result": {"total": 3}}, "data": [
    {"id": 1, "label": "Armin Grau (Bundestag 2025 - 2029)", "fraction_membership": [{"fraction": {"label": "BÜNDNIS 90/\u00adDIE GRÜNEN (Bundestag 2025 - 2029)"}}]},
    {"id": 2, "label": "Hans Theiss (Bundestag 2025 - 2029)", "fraction_membership": [{"fraction": {"label": "CDU/CSU (Bundestag 2025 - 2029)"}}]},
    {"id": 3, "label": "Lina Seitzl (Bundestag 2025 - 2029)", "fraction_membership": [{"fraction": {"label": "SPD (Bundestag 2025 - 2029)"}}]}]}

AW_COMMITTEES = {"meta": {"result": {"total": 2}}, "data": [
    {"id": 900, "label": "Ausschuss für Gesundheit"}, {"id": 901, "label": "Haushaltsausschuss"}]}

AW_MEMBERSHIPS = {"meta": {"result": {"total": 3}}, "data": [
    {"id": 1, "committee_role": "member", "candidacy_mandate": {"id": 1, "label": "Armin Grau (Bundestag 2025 - 2029)"}},
    {"id": 2, "committee_role": "chairperson", "candidacy_mandate": {"id": 2, "label": "Hans Theiss (Bundestag 2025 - 2029)"}},
    {"id": 4, "committee_role": "foreperson", "candidacy_mandate": {"id": 2, "label": "Hans Theiss (Bundestag 2025 - 2029)"}},
    {"id": 3, "committee_role": "alternate_member", "candidacy_mandate": {"id": 3, "label": "Lina Seitzl (Bundestag 2025 - 2029)"}}]}

AW_POLLS = {"meta": {"result": {"total": 1}}, "data": [
    {"id": 6001, "label": "Gesundheitsversorgungsstärkungsgesetz", "field_poll_date": "2025-01-30",
     "field_intro": "<p>Ohne Bezug zum Testthema</p>"}]}
