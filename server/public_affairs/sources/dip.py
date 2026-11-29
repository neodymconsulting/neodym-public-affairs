"""DIP – Dokumentations- und Informationssystem für Parlamentsmaterialien.

API: https://search.dip.bundestag.de/api/v1  (Doku: openapi.yaml dort)
Auth: Query-Parameter `apikey` oder Header `Authorization: ApiKey <key>`.
Paging: `cursor` – so lange wiederholen, bis sich der Cursor nicht mehr ändert.
Nutzungsbedingungen: bei kommerzieller Nutzung Quellenangabe mit Link auf dip.bundestag.de.
"""
from __future__ import annotations

import logging
import re
from typing import Iterator

from .. import keys
from ..http import Client
from ..models import Edge, PAItem
from ..text import clip, iso_date, match_terms, person_key

log = logging.getLogger(__name__)

BASE = "https://search.dip.bundestag.de/api/v1"

ABGESCHLOSSEN = re.compile(r"(abgeschlossen|erledigt|beantwortet|verkündet|abgelehnt|zurückgezogen|für erledigt erklärt)", re.I)


class DIP:
    def __init__(self, api_key: str | None = None, **client_kw):
        self.key = api_key or keys.get('dip')
        self.c = Client(BASE, min_interval=0.4, **client_kw)

    def _paged(self, path: str, params: dict, max_pages: int = 20) -> Iterator[dict]:
        params = {**params, "apikey": self.key, "format": "json"}
        cursor = None
        for _ in range(max_pages):
            data = self.c.get(path, {**params, "cursor": cursor})
            docs = data.get("documents", [])
            yield from docs
            new = data.get("cursor")
            if not docs or not new or new == cursor:
                break
            cursor = new

    def vorgaenge(self, term: str, *, wahlperiode: list[int] | None = None,
                  datum_start: str | None = None, vorgangstyp: list[str] | None = None) -> Iterator[dict]:
        params: dict = {"f.titel": term, "f.datum.start": datum_start}
        if wahlperiode:
            params["f.wahlperiode"] = wahlperiode
        if vorgangstyp:
            params["f.vorgangstyp"] = vorgangstyp
        yield from self._paged("vorgang", params)

    def vorgaenge_by_deskriptor(self, deskriptor: str, *, wahlperiode=None, datum_start=None) -> Iterator[dict]:
        params: dict = {"f.deskriptor": deskriptor, "f.datum.start": datum_start}
        if wahlperiode:
            params["f.wahlperiode"] = wahlperiode
        yield from self._paged("vorgang", params)

    def positionen(self, vorgang_id: str | int) -> list[dict]:
        return list(self._paged("vorgangsposition", {"f.vorgang": vorgang_id}))


# ---------------------------------------------------------------- Parser

def vorgang_url(v: dict) -> str:
    return f"https://dip.bundestag.de/vorgang/{v.get('id')}"


def parse_vorgang(v: dict, terms: list[str], topic: str) -> PAItem:
    initiative = v.get("initiative") or []
    sachgebiet = v.get("sachgebiet") or []
    deskriptoren = [d.get("name") for d in (v.get("deskriptor") or []) if d.get("name")]
    text = " ".join([v.get("titel", ""), v.get("abstract", "") or "", " ".join(deskriptoren)])
    return PAItem(
        source="dip", item_type="vorgang", source_id=str(v.get("id")),
        title=v.get("titel", ""), date=iso_date(v.get("datum")),
        actor=", ".join(initiative) or None, actor_type="initiative" if initiative else None,
        url=vorgang_url(v), summary=clip(v.get("abstract")), status=v.get("beratungsstand"),
        topic=topic, matched_terms=match_terms(text, terms),
        extra={"vorgangstyp": v.get("vorgangstyp"), "wahlperiode": v.get("wahlperiode"),
               "sachgebiet": sachgebiet, "deskriptoren": deskriptoren,
               "gesta": v.get("gesta"), "aktualisiert": v.get("aktualisiert"),
               "offen": not bool(ABGESCHLOSSEN.search(v.get("beratungsstand") or ""))},
    )


def _aktivitaet_person(a: dict) -> tuple[str, str]:
    """'Dr. Armin Grau, MdB, BÜNDNIS 90/DIE GRÜNEN' -> (Name, Zusatz)."""
    titel = a.get("titel") or ""
    parts = [p.strip() for p in titel.split(",")]
    name = parts[0] if parts else titel
    rest = ", ".join(parts[1:])
    return name, rest


def parse_positionen(vorgang: PAItem, positionen: list[dict]) -> tuple[list[PAItem], list[Edge]]:
    items, edges = [], []
    for p in positionen:
        fs = p.get("fundstelle") or {}
        urheber = fs.get("urheber") or p.get("urheber") or []
        if isinstance(urheber, list):
            urheber = ", ".join(u if isinstance(u, str) else (u.get("titel") or u.get("bezeichnung") or "") for u in urheber)
        it = PAItem(
            source="dip", item_type="vorgangsposition", source_id=str(p.get("id")),
            title=f"{p.get('vorgangsposition', '')}: {p.get('titel', '')}".strip(": "),
            date=iso_date(p.get("datum")), actor=urheber or None,
            actor_type="urheber" if urheber else None,
            url=fs.get("pdf_url"), topic=vorgang.topic, matched_terms=vorgang.matched_terms,
            status=vorgang.status,
            extra={"vorgang_uid": vorgang.uid, "vorgangsposition": p.get("vorgangsposition"),
                   "dokumentart": p.get("dokumentart"), "dokumentnummer": fs.get("dokumentnummer"),
                   "zuordnung": p.get("zuordnung"),
                   "aktivitaeten": [{"art": a.get("aktivitaetsart"), "person": _aktivitaet_person(a)[0],
                                     "zusatz": _aktivitaet_person(a)[1], "seite": a.get("seite")}
                                    for a in (p.get("aktivitaet_anzeige") or [])],
                   "ueberweisung": [{"ausschuss": u.get("ausschuss"), "kuerzel": u.get("ausschuss_kuerzel"),
                                     "kammer": "Bundesrat" if p.get("zuordnung") == "BR" else "Bundestag",
                                     "federfuehrend": u.get("federfuehrung")}
                                    for u in (p.get("ueberweisung") or [])]},
        )
        items.append(it)
        for a in it.extra["aktivitaeten"]:
            if not a["person"]:
                continue
            edges.append(Edge(f"person:{person_key(a['person'])}", vorgang.uid, (a["art"] or "aktivitaet").lower(),
                              source_label=f"{a['person']} ({a['zusatz']})" if a["zusatz"] else a["person"],
                              target_label=vorgang.title, date=it.date, origin="dip"))
        for u in it.extra["ueberweisung"]:
            if u["ausschuss"]:
                edges.append(Edge(f"ausschuss:{u['ausschuss']}", vorgang.uid,
                                  "federfuehrend" if u["federfuehrend"] else "mitberatend",
                                  source_label=u["ausschuss"], target_label=vorgang.title,
                                  date=it.date, origin="dip"))
    return items, edges


def collect(cfg: dict, topic: str, terms: list[str], api_key: str | None, **client_kw) -> tuple[list[PAItem], list[Edge]]:
    dip = DIP(api_key, **client_kw)
    wp = cfg.get("wahlperiode")
    start = cfg.get("datum_start")
    raw: dict[str, dict] = {}
    for term in cfg.get("titel_terms", terms):
        for v in dip.vorgaenge(term, wahlperiode=wp, datum_start=start, vorgangstyp=cfg.get("vorgangstyp")):
            raw.setdefault(str(v["id"]), v)
    for d in cfg.get("deskriptoren", []):
        for v in dip.vorgaenge_by_deskriptor(d, wahlperiode=wp, datum_start=start):
            raw.setdefault(str(v["id"]), v)
    log.info("DIP: %d Vorgänge", len(raw))

    items, edges = [], []
    for v in raw.values():
        vi = parse_vorgang(v, terms, topic)
        items.append(vi)
        for ini in (v.get("initiative") or []):
            edges.append(Edge(f"initiative:{ini}", vi.uid, "initiative", ini, vi.title, vi.date, "dip"))
        if cfg.get("positionen", True):
            pi, pe = parse_positionen(vi, dip.positionen(v["id"]))
            items += pi
            edges += pe
    return items, edges
