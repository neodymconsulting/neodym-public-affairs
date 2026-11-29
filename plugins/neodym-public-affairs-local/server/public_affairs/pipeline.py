"""Orchestrierung: Themen-Konfiguration -> Quellen abfragen -> speichern -> Briefing."""
from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path

from .enrich import link_people
from .models import Edge, PAItem
from .report import briefing
from .sources import abgeordnetenwatch, dip, lobbyregister
from .store import Store

log = logging.getLogger(__name__)

DATA_DIR = Path(os.getenv("PA_DATA_DIR", Path.home() / "NEODYM-Public-Affairs"))
SOURCES = ("dip", "lobbyregister", "abgeordnetenwatch")


def slug(s: str) -> str:
    s = s.lower().translate(str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"}))
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def build_config(topic: str, terms: list[str], *, dip_titel_terms: list[str] | None = None,
                 lobby_queries: list[str] | None = None, wahlperiode: list[int] | None = None,
                 datum_start: str | None = None, ausschuss_terms: list[str] | None = None,
                 positionen: bool = True, abstimmungen: bool = True) -> dict:
    return {
        "topic": topic, "slug": slug(topic), "terms": terms,
        "dip": {"titel_terms": dip_titel_terms or terms, "wahlperiode": wahlperiode or [21],
                "datum_start": datum_start, "positionen": positionen},
        "lobbyregister": {"queries": lobby_queries or terms[:3]},
        "abgeordnetenwatch": {"ausschuss_terms": ausschuss_terms or [], "abstimmungen": abstimmungen},
        "max_stellungnahmen": 40,
    }


def federfuehrende_ausschuesse(items: list[PAItem]) -> list[str]:
    """Federführende Bundestagsausschüsse aus den DIP-Vorgangspositionen, häufigste zuerst."""
    from collections import Counter
    c = Counter(u["ausschuss"] for it in items if it.item_type == "vorgangsposition"
                for u in it.extra.get("ueberweisung", [])
                if u.get("federfuehrend") and u.get("kammer", "Bundestag") == "Bundestag" and u.get("ausschuss"))
    return [a for a, _ in c.most_common(2)]


def load_topic(path: Path) -> dict:
    cfg = json.loads(path.read_text(encoding="utf-8"))
    cfg.setdefault("slug", slug(cfg["topic"]))
    return cfg


def run(cfg: dict, out_root: Path | None = None, sources: list[str] | None = None, use_cache: bool = True) -> dict:
    out_root = out_root or DATA_DIR
    topic, terms = cfg["topic"], cfg["terms"]
    outdir = out_root / cfg["slug"]
    client_kw = {"cache_dir": out_root / ".cache"} if use_cache else {}
    sources = sources or list(SOURCES)

    items: list[PAItem] = []
    edges: list[Edge] = []
    errors: list[str] = []
    jobs = {
        "dip": lambda: dip.collect(cfg.get("dip", {}), topic, terms, None, **client_kw),
        "lobbyregister": lambda: lobbyregister.collect(cfg.get("lobbyregister", {}), topic, terms, None, **client_kw),
        "abgeordnetenwatch": lambda: abgeordnetenwatch.collect(cfg.get("abgeordnetenwatch", {}), topic, terms, **client_kw),
    }
    # DIP zuerst, damit abgeordnetenwatch den federführenden Ausschuss übernehmen kann
    sources = sorted(sources, key=lambda n: SOURCES.index(n) if n in SOURCES else 9)
    for name in sources:
        if name == "abgeordnetenwatch" and not (cfg.get("abgeordnetenwatch") or {}).get("ausschuss_terms"):
            derived = federfuehrende_ausschuesse(items)
            cfg.setdefault("abgeordnetenwatch", {})["ausschuss_terms"] = derived
            cfg["abgeordnetenwatch"]["ausschuss_quelle"] = "aus DIP abgeleitet" if derived else "keiner gefunden"
            log.info("Ausschuss aus DIP abgeleitet: %s", derived or "–")
        try:
            i, e = jobs[name]()
            log.info("%s: %d Items, %d Kanten", name, len(i), len(e))
            items += i
            edges += e
            if name == "abgeordnetenwatch":
                errors += [f"abgeordnetenwatch (teilweise): {w}" for w in abgeordnetenwatch.WARNINGS]
        except Exception as ex:  # eine Quelle darf ausfallen, der Rest läuft weiter
            log.warning("%s fehlgeschlagen: %s", name, ex)
            if isinstance(ex, PermissionError) and name in ("dip", "lobbyregister"):
                from . import keys
                errors.append(f"{name}: {keys.expired_hint(name)}")
            else:
                errors.append(f"{name}: {type(ex).__name__}: {str(ex)[:200]}")

    uniq: dict[str, PAItem] = {}
    for it in items:
        if it.uid in uniq:
            uniq[it.uid].matched_terms = sorted(set(uniq[it.uid].matched_terms) | set(it.matched_terms))
        else:
            uniq[it.uid] = it
    items = list(uniq.values())

    store = Store(outdir / "public_affairs.sqlite")
    new = store.upsert_items(items)
    store.upsert_edges(edges, topic)
    store.log_run(topic, len(items), len(new), errors)
    files = store.export_csv(outdir, topic)

    (outdir / "topic.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    md = briefing(topic, items, new, link_people(items), errors, cfg)
    report = outdir / "briefing.md"
    report.write_text(md, encoding="utf-8")
    return {"items": len(items), "new": len(new), "edges": len(edges), "errors": errors,
            "report": report, "markdown": md, "outdir": outdir,
            "files": files + [outdir / "public_affairs.sqlite", outdir / "topic.json"]}
