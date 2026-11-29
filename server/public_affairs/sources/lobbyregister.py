"""Lobbyregister des Deutschen Bundestages – API V2 (seit R2.21, 23.06.2025).

Endpoint: GET https://api.lobbyregister.bundestag.de/rest/v2/registerentries?q=<Suchtext>&apikey=<key>
Antwort: {source, sourceUrl, sourceDate, searchParameters, resultCount, totalResultCount, results[]}
Jedes Ergebnis ist der vollständige Registereintrag – die Antworten sind groß (MB-Bereich),
deshalb wird gecacht.

Verifizierte Feldpfade (Stand 29.11.2026):
  registerNumber, lobbyistIdentity.name, activitiesAndInterests.fieldsOfInterest[].de,
  regulatoryProjects.regulatoryProjects[].{title, regulatoryProjectNumber, description},
  statements.statements[].{regulatoryProjectTitle, pdfUrl, recipientGroups[].sendingDate},
  financialExpenses.financialExpensesEuro.{from,to}
Alles Weitere wird defensiv gelesen.
"""
from __future__ import annotations

import hashlib
import re
import logging

from .. import keys
from ..http import Client
from ..models import Edge, PAItem
from ..text import clip, iso_date, match_terms

log = logging.getLogger(__name__)

BASE = "https://api.lobbyregister.bundestag.de/rest/v2"
SEARCH_URL = "https://www.lobbyregister.bundestag.de/suche/{nr}"
RV_URL = "https://www.lobbyregister.bundestag.de/inhalte-der-interessenvertretung/regelungsvorhabensuche/{nr}"


class Lobbyregister:
    def __init__(self, api_key: str | None = None, **client_kw):
        self.key = api_key or keys.get('lobbyregister')
        client_kw.setdefault("cache_ttl", 24 * 3600)
        self.c = Client(BASE, min_interval=1.0, timeout=180, **client_kw)

    def search(self, q: str) -> dict:
        data = self.c.get("registerentries", {"q": q, "apikey": self.key, "format": "json"})
        rc, tc = data.get("resultCount"), data.get("totalResultCount")
        if rc is not None and tc is not None and rc < tc:
            log.warning("Lobbyregister '%s': nur %s von %s Treffern geliefert – Suchbegriff schärfen", q, rc, tc)
        return data


# ---------------------------------------------------------------- Parser

def _s(x) -> str:
    """Macht aus beliebigen JSON-Werten Text. Felder wie `text` oder `title` sind teils Objekte
    (z. B. {"text": …, "de": …}) oder Listen; bevorzugt deutsche/Textschlüssel."""
    if x is None:
        return ""
    if isinstance(x, str):
        return x
    if isinstance(x, dict):
        for k in ("de", "text", "title", "shortTitle", "customTitle", "name"):
            if isinstance(x.get(k), str) and x[k].strip():
                return x[k]
        return " ".join(t for t in (_s(v) for v in x.values()) if t)
    if isinstance(x, list):
        return " ".join(t for t in (_s(v) for v in x) if t)
    return str(x)


def _name(e: dict) -> str:
    li = e.get("lobbyistIdentity") or {}
    if li.get("name"):
        return li["name"]
    parts = [li.get("commonFirstName") or li.get("firstName"), li.get("lastName")]
    return " ".join(p for p in parts if p) or e.get("registerNumber", "?")


def _expenses(e: dict) -> dict:
    fe = e.get("financialExpenses") or {}
    eur = fe.get("financialExpensesEuro") or {}
    return {"von": eur.get("from"), "bis": eur.get("to"),
            "geschaeftsjahr_start": fe.get("relatedFiscalYearStart"),
            "geschaeftsjahr_ende": fe.get("relatedFiscalYearEnd")}


def _recipients(group: dict) -> list[str]:
    """Sammelt Adressaten aus recipientGroups (V2: getrennt nach parliament/federalGovernment)."""
    out: list[str] = []

    LABEL_KEYS = ("shortTitle", "title", "name", "label", "de")
    SKIP = {"url", "code", "id", "en", "electionPeriod", "sendingDate", "pdfUrl"}

    def walk(x):
        if isinstance(x, dict):
            label = next((x[k] for k in LABEL_KEYS if isinstance(x.get(k), str) and x[k].strip()), None)
            if label:
                out.append(label)
            for k, v in x.items():
                if k not in LABEL_KEYS and k not in SKIP:
                    walk(v)
        elif isinstance(x, list):
            for i in x:
                walk(i)
        elif isinstance(x, str) and x.strip() and not x.startswith("http"):
            out.append(x)   # Adressaten als reine Strings bzw. Codes
    walk({k: v for k, v in group.items() if k not in SKIP})
    # Rückfall: adressiert, aber keine lesbare Bezeichnung gefunden (Schlüssel auf beliebiger Ebene)
    def has(x, key):
        if isinstance(x, dict):
            return bool(x.get(key)) or any(has(v, key) for v in x.values())
        if isinstance(x, list):
            return any(has(i, key) for i in x)
        return False
    if not out:
        if has(group, "parliament"):
            out.append("Bundestag (ohne Detail)")
        if has(group, "federalGovernment"):
            out.append("Bundesregierung (ohne Detail)")
    return list(dict.fromkeys(out))


def _rv_ref_text(rv: dict) -> str:
    """Referenzierte Gesetze/Entwürfe als Freitext (Feldnamen variieren je Version)."""
    bits = []
    for k in ("affectedLaws", "draftBill", "draftBills", "printedMatters", "regulatoryProjectReferences"):
        v = rv.get(k)
        if not v:
            continue
        for x in (v if isinstance(v, list) else [v]):
            if isinstance(x, dict):
                bits.append(_s(x))
            elif isinstance(x, str):
                bits.append(x)
    return " | ".join(b for b in bits if b)


_SGB = [(re.compile(r"Sozialgesetzbuch \(SGB\) Fünftes Buch \(V\)[^/|]*"), "SGB V"),
        (re.compile(r"Sozialgesetzbuch \(SGB\) - Elftes Buch \(XI\)[^/|]*"), "SGB XI")]


def _short_refs(refs: str, n: int = 180) -> str:
    """Kürzt Gesetzesbezüge: SGB-Langtitel -> Kurzform, Dubletten raus, Länge begrenzen."""
    parts = []
    for p in re.split(r"\s*\|\s*", refs or ""):
        for rx, short in _SGB:
            p = rx.sub(short, p).strip()
        if p and p not in parts:
            parts.append(p)
    s = " / ".join(parts)
    return s if len(s) <= n else s[: n - 1].rsplit(" ", 1)[0] + " …"


def parse_entry(e: dict, terms: list[str], topic: str) -> tuple[list[PAItem], list[Edge]]:
    nr = e.get("registerNumber", "")
    name = _name(e)
    fois = [f.get("de") or f.get("code") for f in ((e.get("activitiesAndInterests") or {}).get("fieldsOfInterest") or [])]
    org_uid_node = f"org:{nr}"
    items: list[PAItem] = []
    edges: list[Edge] = []

    rvs = (e.get("regulatoryProjects") or {}).get("regulatoryProjects") or []
    sts = (e.get("statements") or {}).get("statements") or []

    kern_rv_nrs, kern_rv_titles = set(), set()
    for rv in rvs:
        refs = _rv_ref_text(rv)
        rv_title, rv_desc = _s(rv.get("title")), _s(rv.get("description"))
        title_hits = match_terms(" ".join([rv_title, refs]), terms)
        hits = sorted(set(title_hits) | set(match_terms(rv_desc, terms)))
        if not hits:
            continue
        relevanz = "kern" if title_hits else "rand"
        rv_nr = rv.get("regulatoryProjectNumber") or hashlib.sha1(rv_title.encode()).hexdigest()[:10]
        it = PAItem(
            source="lobbyregister", item_type="regelungsvorhaben", source_id=f"{nr}/{rv_nr}",
            title=rv_title, actor=name, actor_type="organisation",
            url=RV_URL.format(nr=rv_nr) if str(rv_nr).startswith("RV") else SEARCH_URL.format(nr=nr),
            summary=clip(rv_desc), topic=topic, matched_terms=hits,
            extra={"registerNumber": nr, "rv_nummer": rv_nr, "bezug": _short_refs(refs), "relevanz": relevanz},
        )
        items.append(it)
        if relevanz == "kern":
            kern_rv_nrs.add(rv_nr)
            kern_rv_titles.add(rv_title.strip().lower())
            edges.append(Edge(org_uid_node, it.uid, "regelungsvorhaben", name, it.title, None, "lobbyregister"))

    for st in sts:
        title = _s(st.get("regulatoryProjectTitle")) or _s(st.get("title"))
        text = " ".join([title, _s(st.get("text")), _s(st.get("description"))])
        hits = match_terms(text, terms)
        title_hits = match_terms(title, terms)
        rvn = _s(st.get("regulatoryProjectNumber"))
        linked = (rvn in kern_rv_nrs) if rvn else (title.strip().lower() in kern_rv_titles)
        if not hits and not linked:
            continue
        relevanz = "kern" if (title_hits or linked) else "rand"
        groups = st.get("recipientGroups") or []
        dates = sorted(d for d in (iso_date(g.get("sendingDate")) for g in groups) if d)
        recips = list(dict.fromkeys(r for g in groups for r in _recipients(g)))
        sid = _s(st.get("statementNumber")) or _s(st.get("pdfUrl")) or title
        sid = sid if str(sid).startswith("SG") else hashlib.sha1(str(sid).encode()).hexdigest()[:12]
        it = PAItem(
            source="lobbyregister", item_type="stellungnahme", source_id=f"{nr}/{sid}",
            title=title, date=dates[0] if dates else None, actor=name, actor_type="organisation",
            url=_s(st.get("pdfUrl")) or None, topic=topic, matched_terms=hits,
            extra={"registerNumber": nr, "adressaten": recips, "versanddaten": dates,
                   "rv_nummer": rvn or None, "relevanz": relevanz,
                   "seiten": st.get("pdfPageCount")},
        )
        items.append(it)
        if relevanz == "kern":
            edges.append(Edge(org_uid_node, it.uid, "stellungnahme", name, title, it.date, "lobbyregister"))
            for r in recips:
                edges.append(Edge(org_uid_node, f"adressat:{r}", "stellungnahme_an", name, r, it.date, "lobbyregister"))

    # Organisation selbst – nur, wenn sie etwas Themenrelevantes eingetragen hat
    if items:
        kern = any(i.extra.get("relevanz") == "kern" for i in items)
        items.insert(0, PAItem(
            source="lobbyregister", item_type="lobby_org", source_id=nr, title=name,
            actor=name, actor_type="organisation", url=SEARCH_URL.format(nr=nr), topic=topic,
            matched_terms=sorted({t for i in items for t in i.matched_terms}),
            status="kern" if kern else "rand",
            extra={"relevanz": "kern" if kern else "rand", "interessenbereiche": [f for f in fois if f], "ausgaben_eur": _expenses(e),
                   "rechtsform": ((e.get("lobbyistIdentity") or {}).get("legalForm") or {}).get("de")
                   if isinstance((e.get("lobbyistIdentity") or {}).get("legalForm"), dict) else None,
                   "n_regelungsvorhaben": sum(1 for i in items if i.item_type == "regelungsvorhaben" and i.extra["relevanz"] == "kern"),
                   "n_stellungnahmen": sum(1 for i in items if i.item_type == "stellungnahme" and i.extra["relevanz"] == "kern"),
                   "n_randbezug": sum(1 for i in items if i.extra.get("relevanz") == "rand")},
        ))
    return items, edges


def collect(cfg: dict, topic: str, terms: list[str], api_key: str | None, **client_kw) -> tuple[list[PAItem], list[Edge]]:
    lr = Lobbyregister(api_key, **client_kw)
    entries: dict[str, dict] = {}
    for q in cfg.get("queries", terms):
        for e in lr.search(q).get("results", []):
            entries.setdefault(e.get("registerNumber"), e)
    log.info("Lobbyregister: %d Registereinträge", len(entries))
    items, edges = [], []
    for e in entries.values():
        i, ed = parse_entry(e, terms, topic)
        items += i
        edges += ed
    return items, edges
