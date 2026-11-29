"""abgeordnetenwatch.de – API v2 (CC0, kein Key).

Base: https://www.abgeordnetenwatch.de/api/v2/
Filter: feld=wert, Operatoren feld[cn]=…, Paging range_start/range_end (max 1000).
Antwort: {"meta": {...}, "data": [...]}

Genutzt:
  parliament-periods   -> aktuelle Wahlperiode des Bundestags (parliament=5) ermitteln
  committees           -> themenrelevante Ausschüsse (lokal nach Label gefiltert)
  committee-memberships-> Mitglieder dieser Ausschüsse
  candidacies-mandates   -> Fraktion je Mandat
  polls                -> namentliche Abstimmungen zum Thema (lokal nach Titel/Intro gefiltert)
IDs werden zur Laufzeit aufgelöst, nichts ist hart kodiert außer parliament=5 (Bundestag).
"""
from __future__ import annotations

import logging
import re
from datetime import date

from ..http import Client
from ..models import Edge, PAItem
from ..text import clip, iso_date, match_terms, person_key

log = logging.getLogger(__name__)

BASE = "https://www.abgeordnetenwatch.de/api/v2"
BUNDESTAG = 5
ROLLEN = {"member": "Mitglied", "alternate_member": "stv. Mitglied", "chairperson": "Vorsitz",
          "vice_chairperson": "stv. Vorsitz", "foreperson": "Obleute", "spokesperson": "Fraktionssprecher:in",
          "chairman": "Vorsitz"}


WARNINGS: list[str] = []   # nicht-fatale Probleme des letzten Laufs, landen im Briefing


def _status(e: Exception) -> int | None:
    return getattr(e, "status", None) or getattr(getattr(e, "response", None), "status_code", None)


class AW:
    def __init__(self, **client_kw):
        self.c = Client(BASE, min_interval=0.5, **client_kw)

    def all(self, path: str, params: dict | None = None, page: int = 500, max_items: int = 20000) -> list[dict]:
        out, start = [], 0
        while start < max_items:
            try:
                data = self.c.get(path, {**(params or {}), "range_start": start, "range_end": page})
            except Exception as e:  # noqa: BLE001
                # abgeordnetenwatch antwortet bei leeren Seiten teils mit 404
                if _status(e) == 404 and out:
                    break
                raise
            batch = data.get("data") or []
            out += batch
            total = ((data.get("meta") or {}).get("result") or {}).get("total")
            start += len(batch)
            if not batch or len(batch) < page or (total is not None and start >= total):
                break
        return out

    def current_period(self, parliament: int = BUNDESTAG) -> dict:
        periods = self.all("parliament-periods", {"parliament": parliament, "type": "legislature"})
        today = date.today().isoformat()
        cur = [p for p in periods if (p.get("start_date_period") or "") <= today <= (p.get("end_date_period") or "9999")]
        pick = cur or sorted(periods, key=lambda p: p.get("start_date_period") or "", reverse=True)
        if not pick:
            raise RuntimeError("abgeordnetenwatch: keine Wahlperiode gefunden")
        return pick[0]


    def first_working(self, path: str, variants: list[dict]) -> tuple[list[dict], dict | None]:
        """Probiert Filtervarianten nacheinander; liefert Daten und die Variante, die funktioniert hat."""
        last = None
        for v in variants:
            try:
                data = self.all(path, v)
                log.info("abgeordnetenwatch %s: %d Einträge mit %s", path, len(data), v)
                return data, v
            except Exception as e:  # noqa: BLE001
                last = e
                log.info("abgeordnetenwatch %s mit %s: %s", path, v, e)
        raise last or RuntimeError(path)


def _label_name(label: str) -> str:
    return re.sub(r"\s*\(.*?\)\s*$", "", (label or "").replace("\u00ad", "")).strip()


def _fraction(mandate: dict) -> str | None:
    fm = mandate.get("fraction_membership") or []
    active = [f for f in fm if not f.get("valid_until")] or fm
    if not active:
        return None
    return _label_name((active[0].get("fraction") or {}).get("label", "")) or None


def parse_committees(committees: list[dict], committee_terms: list[str]) -> list[dict]:
    return [c for c in committees if match_terms(c.get("label"), committee_terms)]


def parse_memberships(committee: dict, memberships: list[dict], fractions: dict[int, str | None],
                      topic: str) -> tuple[list[PAItem], list[Edge]]:
    items, edges = [], []
    cname = committee.get("label", "")
    for m in memberships:
        cm = m.get("candidacy_mandate") or {}
        name = _label_name(cm.get("label", ""))
        frak = fractions.get(cm.get("id"))
        role = ROLLEN.get(m.get("committee_role") or "member", m.get("committee_role"))
        extra_roles = m.get("committee_roles_additional") or []
        if isinstance(extra_roles, str):
            extra_roles = [extra_roles]
        extra_roles = [ROLLEN.get(r, r) for r in extra_roles if isinstance(r, str)]
        it = PAItem(
            source="abgeordnetenwatch", item_type="ausschuss_mitglied",
            source_id=f"{committee.get('id')}/{cm.get('id')}/{m.get('id')}", title=f"{name} – {cname}",
            actor=name, actor_type="mdb", status=role, topic=topic,
            url=cm.get("abgeordnetenwatch_url") or (m.get("abgeordnetenwatch_url")),
            extra={"ausschuss": cname, "ausschuss_id": committee.get("id"), "fraktion": frak,
                   "rolle": role, "weitere_rollen": extra_roles, "mandat_id": cm.get("id"), "person_key": person_key(name)},
        )
        items.append(it)
        edges.append(Edge(f"person:{person_key(name)}", f"ausschuss:{cname}", "ausschuss",
                          f"{name} ({frak})" if frak else name, cname, None, "abgeordnetenwatch"))
    return items, edges


def parse_polls(polls: list[dict], terms: list[str], topic: str) -> list[PAItem]:
    out = []
    for p in polls:
        text = " ".join([p.get("label", ""), p.get("field_intro", "") or ""])
        hits = match_terms(text, terms)
        if not hits:
            continue
        out.append(PAItem(
            source="abgeordnetenwatch", item_type="abstimmung", source_id=str(p.get("id")),
            title=p.get("label", ""), date=iso_date(p.get("field_poll_date")),
            url=p.get("abgeordnetenwatch_url"), summary=clip(p.get("field_intro")),
            status="angenommen" if p.get("field_accepted") else ("abgelehnt" if p.get("field_accepted") is False else None),
            topic=topic, matched_terms=hits,
            extra={"themen": [t.get("label") for t in (p.get("field_topics") or []) if isinstance(t, dict)]},
        ))
    return out


def collect(cfg: dict, topic: str, terms: list[str], **client_kw) -> tuple[list[PAItem], list[Edge]]:
    aw = AW(**client_kw)
    period = aw.current_period(cfg.get("parliament", BUNDESTAG))
    pid = period["id"]
    log.info("abgeordnetenwatch: Wahlperiode %s (%s)", pid, period.get("label"))

    WARNINGS.clear()

    try:
        mandates, _ = aw.first_working("candidacies-mandates", [
            {"parliament_period": pid, "type": "mandate"},
            {"parliament_period": pid},
        ])
        fractions = {m.get("id"): _fraction(m) for m in mandates}
    except Exception as e:  # noqa: BLE001 – Fraktion kommt dann aus DIP
        fractions = {}
        WARNINGS.append(f"Mandate/Fraktionen nicht abrufbar ({e}); Fraktion wird aus DIP übernommen")

    all_comms, _ = aw.first_working("committees", [
        {"field_legislature": pid},
    ])
    aterms = cfg.get("ausschuss_terms") or []
    committees = parse_committees(all_comms, aterms) if aterms else []
    if not aterms:
        WARNINGS.append("kein zuständiger Ausschuss bekannt (keine DIP-Überweisung, kein ausschuss_terms gesetzt)")
    elif not committees:
        WARNINGS.append("kein Ausschuss passt zu " + ", ".join(aterms))
    items, edges = [], []
    for c in committees:
        try:
            ms, _ = aw.first_working("committee-memberships", [
                {"committee": c["id"]},
            ])
        except Exception as e:  # noqa: BLE001
            WARNINGS.append(f"Mitglieder von {c.get('label')} nicht abrufbar ({e})")
            continue
        i, e = parse_memberships(c, ms, fractions, topic)
        items += i
        edges += e

    if cfg.get("abstimmungen", True):
        try:
            polls, _ = aw.first_working("polls", [{"field_legislature": pid}])
            items += parse_polls(polls, terms, topic)
        except Exception as e:  # noqa: BLE001
            WARNINGS.append(f"Abstimmungen nicht abrufbar ({e})")
    return items, edges
