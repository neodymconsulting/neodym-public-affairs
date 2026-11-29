#!/usr/bin/env python3
"""NEODYM Public Affairs – lokaler MCP-Server (stdio, nur Python-Standardbibliothek).

Tools:
  pa_monitor_topic        Volles Monitoring eines Themas über DIP, Lobbyregister, abgeordnetenwatch
  pa_dip_search           Schnelle Suche nach parlamentarischen Vorgängen (DIP)
  pa_lobbyregister_search Interessenvertreter, Regelungsvorhaben, Stellungnahmen zu einem Begriff
  pa_committee_members    Ausschussbesetzung mit Fraktion und Funktion (abgeordnetenwatch)
  pa_list_topics          Bisher überwachte Themen mit letztem Lauf
  pa_list_committees      Ausschüsse der aktuellen Wahlperiode
  pa_configure_keys       API-Keys lokal speichern / Status anzeigen

Netzwerkziele: search.dip.bundestag.de, api.lobbyregister.bundestag.de,
www.lobbyregister.bundestag.de (nur Open-Data-Seite für den öffentlichen Key), www.abgeordnetenwatch.de.
Lokale Dateien: ~/NEODYM-Public-Affairs/ (Ergebnisse), ~/.config/neodym-public-affairs/keys.json (Keys).
"""
from __future__ import annotations

import json
import logging
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from public_affairs import __version__, keys  # noqa: E402
from public_affairs.pipeline import DATA_DIR, build_config, run, slug  # noqa: E402
from public_affairs.sources import abgeordnetenwatch, dip, lobbyregister  # noqa: E402

logging.basicConfig(stream=sys.stderr, level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger("pa-server")

SUPPORTED_VERSIONS = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"]
MAX_TEXT = 60_000
CACHE = {"cache_dir": DATA_DIR / ".cache"}

STR_LIST = {"type": "array", "items": {"type": "string"}}

TOOLS = [
    {
        "name": "pa_monitor_topic",
        "title": "Thema monitoren (DIP, Lobbyregister, abgeordnetenwatch)",
        "description": (
            "Runs a full public-affairs monitoring pass for one German federal policy topic and returns a Markdown "
            "briefing: parliamentary proceedings (DIP) with documents, speakers and committee referrals; lobby "
            "register entries, regulatory projects and statements with recipients; responsible Bundestag committee "
            "members with party and role; roll-call votes. Results are stored locally, so repeated runs mark items "
            "that are new since the last run. Also writes items.csv, edges.csv and nodes.csv (Gephi) to disk. "
            "For a topic that was monitored before, passing only `topic` re-runs it with the stored configuration."),
        "inputSchema": {
            "type": "object",
            "properties": {
                "topic": {"type": "string", "description": "Name des Themas, z. B. 'Primärversorgungssystem'"},
                "terms": {**STR_LIST, "description": "Relevanzfilter als Teilstrings, z. B. ['Primärversorgung','Primärarzt']"},
                "dip_titel_terms": {**STR_LIST, "description": "Exakte Wortformen für die DIP-Titelsuche (ganze Wörter)"},
                "lobby_queries": {**STR_LIST, "description": "Volltextsuchen im Lobbyregister (max. 3 empfohlen)"},
                "wahlperiode": {"type": "array", "items": {"type": "integer"}, "description": "Standard [21]"},
                "datum_start": {"type": "string", "description": "Frühestes Datum JJJJ-MM-TT"},
                "ausschuss_terms": {**STR_LIST, "description": "Ausschussnamen-Filter. Leer lassen: wird aus der federführenden DIP-Überweisung abgeleitet"},
                "sources": {"type": "array", "items": {"type": "string", "enum": ["dip", "lobbyregister", "abgeordnetenwatch"]}},
            },
            "required": ["topic"],
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True},
    },
    {
        "name": "pa_dip_search",
        "title": "Bundestag-Vorgänge suchen (DIP)",
        "description": "Searches Bundestag proceedings (Anträge, Anfragen, Gesetzentwürfe) whose title contains a word. Whole-word match.",
        "inputSchema": {"type": "object", "properties": {
            "term": {"type": "string"}, "wahlperiode": {"type": "array", "items": {"type": "integer"}},
            "datum_start": {"type": "string"}, "limit": {"type": "integer", "default": 30}}, "required": ["term"]},
        "annotations": {"readOnlyHint": True, "openWorldHint": True},
    },
    {
        "name": "pa_lobbyregister_search",
        "title": "Lobbyregister durchsuchen",
        "description": ("Full-text search in the German Bundestag lobby register. Returns organisations with the "
                        "regulatory projects and statements that carry one of the filter terms in their title (core relevance), plus declared lobbying spend."),
        "inputSchema": {"type": "object", "properties": {
            "q": {"type": "string"}, "filter_terms": {**STR_LIST, "description": "Standard: [q]"},
            "limit": {"type": "integer", "default": 25}}, "required": ["q"]},
        "annotations": {"readOnlyHint": True, "openWorldHint": True},
    },
    {
        "name": "pa_committee_members",
        "title": "Ausschussbesetzung (abgeordnetenwatch)",
        "description": "Lists members of current Bundestag committees whose name contains the given text, with party and role.",
        "inputSchema": {"type": "object", "properties": {"committee": {"type": "string", "default": "Gesundheit"}}},
        "annotations": {"readOnlyHint": True, "openWorldHint": True},
    },
    {
        "name": "pa_list_topics",
        "title": "Überwachte Themen anzeigen",
        "description": "Lists all topics monitored so far on this computer with their search terms, committee, last run and item counts.",
        "inputSchema": {"type": "object", "properties": {}},
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
    },
    {
        "name": "pa_list_committees",
        "title": "Bundestagsausschüsse auflisten",
        "description": "Lists the committees of the current Bundestag term (abgeordnetenwatch.de), to pick the responsible one for a topic.",
        "inputSchema": {"type": "object", "properties": {}},
        "annotations": {"readOnlyHint": True, "openWorldHint": True},
    },
    {
        "name": "pa_configure_keys",
        "title": "API-Keys hinterlegen",
        "description": ("Stores DIP and/or Lobbyregister API keys in a local config file, or reports key status when "
                        "called without arguments. Only call with keys the user provided."),
        "inputSchema": {"type": "object", "properties": {
            "dip_api_key": {"type": "string"}, "lobbyregister_api_key": {"type": "string"}}},
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False},
    },
]


def _clip(s: str) -> str:
    return s if len(s) <= MAX_TEXT else s[:MAX_TEXT] + "\n\n[… gekürzt – vollständiges Briefing in der Datei]"


def _stored(topic: str) -> dict | None:
    f = DATA_DIR / slug(topic) / "topic.json"
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def t_monitor(a: dict) -> str:
    if not a.get("terms"):
        cfg = _stored(a["topic"])
        if not cfg:
            raise ValueError(f"Thema '{a['topic']}' ist neu – bitte Suchbegriffe (terms) angeben.")
        cfg.get("abgeordnetenwatch", {}).pop("ausschuss_quelle", None)
        res = run(cfg, sources=a.get("sources"))
        return _monitor_text(res, wiederholt=True)
    cfg = build_config(a["topic"], a["terms"], dip_titel_terms=a.get("dip_titel_terms"),
                       lobby_queries=a.get("lobby_queries"), wahlperiode=a.get("wahlperiode"),
                       datum_start=a.get("datum_start"), ausschuss_terms=a.get("ausschuss_terms"))
    res = run(cfg, sources=a.get("sources"))
    return _monitor_text(res)


def _monitor_text(res: dict, wiederholt: bool = False) -> str:
    head = [("Wiederholter Lauf mit gespeicherter Konfiguration. " if wiederholt else "") + f"{res['items']} Objekte, davon {res['new']} neu seit dem letzten Lauf; {res['edges']} Netzwerk-Kanten.",
            f"Ordner: {res['outdir']}", "Dateien: " + ", ".join(Path(f).name for f in res["files"])]
    if res["errors"]:
        head.append("Fehler: " + " | ".join(res["errors"]))
    return _clip("\n".join(head) + "\n\n" + res["markdown"])


def t_dip(a: dict) -> str:
    client = dip.DIP(**CACHE)
    out = []
    for v in client.vorgaenge(a["term"], wahlperiode=a.get("wahlperiode") or [21], datum_start=a.get("datum_start")):
        out.append({"datum": v.get("datum"), "typ": v.get("vorgangstyp"), "titel": v.get("titel"),
                    "initiative": v.get("initiative"), "stand": v.get("beratungsstand"), "url": dip.vorgang_url(v)})
        if len(out) >= a.get("limit", 30):
            break
    return json.dumps({"treffer": len(out), "vorgaenge": out, "quelle": "Deutscher Bundestag, DIP (dip.bundestag.de)"},
                      ensure_ascii=False, indent=1)


def t_lobby(a: dict) -> str:
    terms = a.get("filter_terms") or [a["q"]]
    data = lobbyregister.Lobbyregister(**CACHE).search(a["q"])
    orgs = []
    for e in data.get("results", []):
        items, _ = lobbyregister.parse_entry(e, terms, a["q"])
        if not items:
            continue
        org = items[0]
        if org.extra.get("relevanz") != "kern":
            continue
        items = [i for i in items if i.extra.get("relevanz", "kern") == "kern"]
        orgs.append({"organisation": org.title, "register": org.source_id, "url": org.url,
                     "ausgaben_eur": org.extra.get("ausgaben_eur"),
                     "regelungsvorhaben": [{"titel": i.title, "url": i.url, "bezug": i.extra.get("bezug")}
                                           for i in items if i.item_type == "regelungsvorhaben"],
                     "stellungnahmen": [{"zu": i.title, "datum": i.date, "pdf": i.url, "adressaten": i.extra.get("adressaten")}
                                        for i in items if i.item_type == "stellungnahme"]})
        if len(orgs) >= a.get("limit", 25):
            break
    return json.dumps({"suchtreffer_gesamt": data.get("totalResultCount"), "mit_themenbezug": len(orgs),
                       "organisationen": orgs, "quelle": "Deutscher Bundestag, Lobbyregister (lobbyregister.bundestag.de)"},
                      ensure_ascii=False, indent=1)


def t_committee(a: dict) -> str:
    aw = abgeordnetenwatch.AW(**CACHE)
    period = aw.current_period()
    try:
        mandates, _ = aw.first_working("candidacies-mandates", [{"parliament_period": period["id"], "type": "mandate"},
                                                                 {"parliament_period": period["id"]}])
        fr = {m.get("id"): abgeordnetenwatch._fraction(m) for m in mandates}
    except Exception:  # noqa: BLE001 – Besetzung trotzdem liefern, nur ohne Fraktion
        fr = {}
    comms = abgeordnetenwatch.parse_committees(aw.all("committees", {"field_legislature": period["id"]}),
                                               [a.get("committee") or "Gesundheit"])
    out = []
    for c in comms:
        items, _ = abgeordnetenwatch.parse_memberships(c, aw.all("committee-memberships", {"committee": c["id"]}), fr, "")
        out.append({"ausschuss": c.get("label"),
                    "mitglieder": [{"name": i.actor, "fraktion": i.extra.get("fraktion"), "rolle": i.status} for i in items]})
    return json.dumps({"wahlperiode": period.get("label"), "ausschuesse": out, "quelle": "abgeordnetenwatch.de (CC0)"},
                      ensure_ascii=False, indent=1)


def t_topics(a: dict) -> str:
    import sqlite3
    out = []
    for f in sorted(DATA_DIR.glob("*/topic.json")):
        try:
            cfg = json.loads(f.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        info = {"thema": cfg.get("topic"), "suchbegriffe": cfg.get("terms"),
                "ausschuss": (cfg.get("abgeordnetenwatch") or {}).get("ausschuss_terms"), "ordner": str(f.parent)}
        db = f.parent / "public_affairs.sqlite"
        if db.exists():
            con = sqlite3.connect(db)
            row = con.execute("SELECT run_at, n_items, n_new, errors FROM runs ORDER BY run_at DESC LIMIT 1").fetchone()
            con.close()
            if row:
                info.update({"letzter_lauf": row[0], "objekte": row[1], "neu_beim_letzten_lauf": row[2],
                             "fehler": row[3] or None})
        out.append(info)
    return json.dumps({"themen": out, "datenordner": str(DATA_DIR)}, ensure_ascii=False, indent=1) if out else \
        "Noch keine Themen überwacht."


def t_committees(a: dict) -> str:
    aw = abgeordnetenwatch.AW(**CACHE)
    period = aw.current_period()
    comms, _ = aw.first_working("committees", [{"field_legislature": period["id"]}])
    labels = sorted({c.get("label", "") for c in comms if c.get("label")})
    return json.dumps({"wahlperiode": period.get("label"), "ausschuesse": labels}, ensure_ascii=False, indent=1)


def t_keys(a: dict) -> str:
    changed = keys.save(dip=a.get("dip_api_key"), lobbyregister=a.get("lobbyregister_api_key"))
    msg = f"Gespeichert: {', '.join(changed)}. " if changed else ""
    return msg + "Status: " + json.dumps(keys.status(), ensure_ascii=False)


HANDLERS = {"pa_monitor_topic": t_monitor, "pa_dip_search": t_dip, "pa_lobbyregister_search": t_lobby,
            "pa_committee_members": t_committee, "pa_list_topics": t_topics,
            "pa_list_committees": t_committees, "pa_configure_keys": t_keys}


def handle(msg: dict) -> dict | None:
    mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
    if mid is None:  # Notification
        return None
    try:
        if method == "initialize":
            req = params.get("protocolVersion")
            result = {"protocolVersion": req if req in SUPPORTED_VERSIONS else SUPPORTED_VERSIONS[0],
                      "capabilities": {"tools": {"listChanged": False}},
                      "serverInfo": {"name": "neodym-public-affairs", "title": "NEODYM Public Affairs", "version": __version__}}
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            name, args = params.get("name"), params.get("arguments") or {}
            if name not in HANDLERS:
                return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"Unbekanntes Tool: {name}"}}
            try:
                text, is_err = HANDLERS[name](args), False
            except keys.MissingKey as e:
                text, is_err = str(e), True
            except PermissionError as e:
                src = "lobbyregister" if "lobbyregister" in str(e) else "dip"
                text, is_err = keys.expired_hint(src), True
            except Exception as e:  # noqa: BLE001 – Fehler als Tool-Ergebnis, damit Claude reagieren kann
                log.error("Tool %s: %s", name, traceback.format_exc())
                text, is_err = f"{type(e).__name__}: {e}", True
            result = {"content": [{"type": "text", "text": text}], "isError": is_err}
        else:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Methode nicht unterstützt: {method}"}}
    except Exception as e:  # noqa: BLE001
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32603, "message": str(e)}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def main() -> None:
    # MCP spricht UTF-8. Windows nutzt für stdin/stdout sonst die Systemcodepage (cp1252) und verstümmelt Umlaute.
    for stream in (sys.stdin, sys.stdout):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            out = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        else:
            out = handle(msg)
        if out is not None:
            sys.stdout.write(json.dumps(out, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
