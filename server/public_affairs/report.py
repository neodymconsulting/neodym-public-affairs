"""Markdown-Briefing aus den gesammelten Items."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date

from .models import PAItem


def _md(s: str | None) -> str:
    return (s or "").replace("\u00ad", "").replace("|", "/").replace("\n", " ").strip()


def _link(text: str, url: str | None) -> str:
    return f"[{_md(text)}]({url})" if url else _md(text)


def _eur(x: dict) -> str:
    v, b = x.get("von"), x.get("bis")
    if v is None and b is None:
        return "–"
    if not v and not b:
        return "0 €"
    f = lambda n: f"{n:,.0f}".replace(",", ".") if isinstance(n, (int, float)) else str(n)
    return f"{f(v)}–{f(b)} €"


def briefing(topic: str, items: list[PAItem], new_uids: set[str], people: dict, errors: list[str],
             cfg: dict) -> str:
    by = defaultdict(list)
    for it in items:
        by[it.item_type].append(it)
    neu = lambda it: " 🆕" if it.uid in new_uids else ""
    L: list[str] = []
    L.append(f"# Public-Affairs-Briefing: {topic}")
    L.append(f"Stand {date.today().strftime('%d.%m.%Y')} · Quellen: DIP, Lobbyregister, abgeordnetenwatch.de\n")

    # ---- Überblick
    L.append("## Überblick\n")
    L.append("| Quelle | Objekt | Kernbezug | davon neu |")
    L.append("|---|---|---:|---:|")
    labels = {"vorgang": ("DIP", "Parlamentarische Vorgänge"), "vorgangsposition": ("DIP", "Dokumente/Beratungen"),
              "lobby_org": ("Lobbyregister", "Interessenvertreter mit Themenbezug"),
              "regelungsvorhaben": ("Lobbyregister", "Eingetragene Regelungsvorhaben"),
              "stellungnahme": ("Lobbyregister", "Stellungnahmen/Gutachten"),
              "ausschuss_mitglied": ("abgeordnetenwatch", "Ausschussmitgliedschaften"),
              "abstimmung": ("abgeordnetenwatch", "Namentliche Abstimmungen")}
    for k, (src, lab) in labels.items():
        rows = [i for i in by[k] if i.extra.get("relevanz", "kern") == "kern"]
        L.append(f"| {src} | {lab} | {len(rows)} | {sum(1 for i in rows if i.uid in new_uids)} |")
    if errors:
        L.append("\n> ⚠️ Nicht vollständig: " + " · ".join(errors))
    L.append("")

    # ---- Parlament
    L.append("## Parlament (DIP)\n")
    vg = sorted(by["vorgang"], key=lambda i: i.date or "", reverse=True)
    if vg:
        L.append("| Datum | Typ | Vorgang | Initiative | Stand |")
        L.append("|---|---|---|---|---|")
        for v in vg:
            L.append(f"| {v.date or ''} | {_md(v.extra.get('vorgangstyp'))} | {_link(v.title, v.url)}{neu(v)} | "
                     f"{_md(v.actor)} | {_md(v.status)} |")
        offen = [v for v in vg if v.extra.get("offen")]
        if offen:
            L.append(f"\n**Offen:** {len(offen)} von {len(vg)} Vorgängen sind nicht abgeschlossen.")
        ff = Counter(f"{u['ausschuss']} ({u.get('kammer', 'Bundestag')})" for p in by["vorgangsposition"]
                     for u in p.extra.get("ueberweisung", []) if u.get("federfuehrend"))
        if ff:
            L.append("**Federführend überwiesen an:** " + ", ".join(f"{a} ({n}×)" for a, n in ff.most_common()))
    else:
        L.append("Keine Vorgänge mit den Suchbegriffen im Titel gefunden. "
                 "Hinweis: Referentenentwürfe stehen erst als Regierungsentwurf im DIP.")
    L.append("")

    # ---- Personen
    aktive = [p for p in people.values() if p["aktivitaeten"]]
    if aktive:
        L.append("### Wer spricht im Bundestag zum Thema\n")
        L.append("| Person | Fraktion / Funktion | Aktivitäten | Ausschuss |")
        L.append("|---|---|---|---|")
        for p in sorted(aktive, key=lambda p: -len(p["aktivitaeten"])):
            arts = Counter(a["art"] for a in p["aktivitaeten"])
            L.append(f"| {_md(p['name'])} | {_md(p['fraktion'])} | "
                     f"{', '.join(f'{k} {v}×' for k, v in arts.items())} | {_md('; '.join(p['ausschuesse'])) or '–'} |")
        L.append("")

    # ---- Lobbyregister
    L.append("## Interessenvertretung (Lobbyregister)\n")
    kern = lambda i: i.extra.get("relevanz", "kern") == "kern"
    alle_orgs = by["lobby_org"]
    orgs = [o for o in alle_orgs if kern(o)]
    rand_items = [i for k in ("regelungsvorhaben", "stellungnahme") for i in by[k] if not kern(i)]
    if orgs:
        papiere = defaultdict(set); versand = Counter()
        for s_ in by["stellungnahme"]:
            if kern(s_):
                papiere[s_.actor].add((s_.title or "").strip().lower()); versand[s_.actor] += 1
        orgs = sorted(orgs, key=lambda o: -(o.extra["n_regelungsvorhaben"] + len(papiere[o.title])))
        L.append("| Organisation | Regelungsvorhaben | Positionspapiere (Versände) | Lobby-Ausgaben (Geschäftsjahr) |")
        L.append("|---|---:|---:|---|")
        for o in orgs:
            L.append(f"| {_link(o.title, o.url)}{neu(o)} | {o.extra['n_regelungsvorhaben']} | "
                     f"{len(papiere[o.title])} ({versand[o.title]}) | {_eur(o.extra['ausgaben_eur'])} |")
        L.append("\n### Regelungsvorhaben im Wortlaut der Verbände\n")
        for r in sorted((r for r in by["regelungsvorhaben"] if kern(r)), key=lambda r: r.actor or ""):
            bezug = f" — Bezug: {_md(r.extra['bezug'])}" if r.extra.get("bezug") else ""
            L.append(f"- **{_md(r.actor)}**: {_link(r.title, r.url)}{neu(r)}{bezug}")
        st = [s for s in by["stellungnahme"] if kern(s)]
        if st:
            grp: dict = {}
            for s_ in st:
                g = grp.setdefault((s_.actor, (s_.title or "").strip().lower()), {"items": [], "adr": []})
                g["items"].append(s_)
                g["adr"] += [a for a in s_.extra.get("adressaten", []) if a not in g["adr"]]
            rows = sorted(grp.values(), key=lambda g: max(i.date or "" for i in g["items"]), reverse=True)
            L.append(f"\n### Positionspapiere (neueste zuerst; {len(rows)} Papiere, {len(st)} Versände)\n")
            L.append("| Zuletzt versandt | Organisation | Papier | Versände | Adressaten |")
            L.append("|---|---|---|---:|---|")
            for g in rows[: cfg.get("max_stellungnahmen", 40)]:
                its = sorted(g["items"], key=lambda i: i.date or "", reverse=True)
                first, last = its[-1], its[0]
                spanne = f" ({first.date} – {last.date})" if len(its) > 1 and first.date != last.date else ""
                isneu = any(i.uid in new_uids for i in its)
                L.append(f"| {last.date or ''} | {_md(last.actor)} | {_link(last.title or 'PDF', last.url)}{' 🆕' if isneu else ''} | "
                         f"{len(its)}{spanne} | {_md(', '.join(g['adr'][:5])) or '–'} |")
            adr = Counter(a for s in st for a in s.extra.get("adressaten", []))
            if adr:
                L.append("\n**Häufigste Adressaten:** " + ", ".join(f"{a} ({n})" for a, n in adr.most_common(8)))
        if rand_items:
            n_org = len({i.actor for i in rand_items})
            L.append(f"\n*Randbezug, nicht im Briefing:* {len(rand_items)} weitere Einträge von {n_org} Organisationen, "
                     "in denen ein Suchbegriff nur im Fließtext vorkommt (z. B. Notfallreform, ePA, GKV-Finanzen). "
                     "Vollständig in `items.csv`, Spalte `extra` → `relevanz: rand`.")
    else:
        L.append("Keine Registereinträge mit Themenbezug gefunden.")
    L.append("")

    # ---- Ausschuss
    am = by["ausschuss_mitglied"]
    if am:
        L.append("## Zuständige Ausschüsse (abgeordnetenwatch)\n")
        if (cfg.get("abgeordnetenwatch") or {}).get("ausschuss_quelle") == "aus DIP abgeleitet":
            L.append("*Ausschuss aus der federführenden Überweisung im DIP übernommen.*\n")
        for aus, members in sorted(defaultdict(list, {k: [m for m in am if m.extra["ausschuss"] == k]
                                                      for k in {m.extra["ausschuss"] for m in am}}).items()):
            ordentlich = {m.extra.get("mandat_id"): m for m in members if m.status != "stv. Mitglied"}
            frak = Counter(m.extra.get("fraktion") or "?" for m in ordentlich.values())
            L.append(f"**{_md(aus)}** – {len(ordentlich)} ordentliche Mitglieder nach Fraktion: "
                     + ", ".join(f"{k} {v}" for k, v in frak.most_common()))
            rollen: dict = {}
            for m in members:
                rs = [r for r in [m.status] + m.extra.get("weitere_rollen", []) if r not in ("Mitglied", "stv. Mitglied")]
                if rs:
                    e = rollen.setdefault(m.extra.get("mandat_id"), {"name": m.actor, "fraktion": m.extra.get("fraktion"), "rollen": []})
                    e["rollen"] += [r for r in rs if r not in e["rollen"]]
            if rollen:
                order = {"Vorsitz": 0, "stv. Vorsitz": 1, "Obleute": 2, "Fraktionssprecher:in": 3}
                L.append("Funktionen: " + "; ".join(
                    f"{_md(e['name'])} ({', '.join(sorted(e['rollen'], key=lambda r: order.get(r, 9)))}, {_md(e['fraktion'])})"
                    for e in sorted(rollen.values(), key=lambda e: min(order.get(r, 9) for r in e["rollen"]))))
            L.append("")

    if by["abstimmung"]:
        L.append("## Namentliche Abstimmungen\n")
        for a in sorted(by["abstimmung"], key=lambda a: a.date or "", reverse=True):
            L.append(f"- {a.date or ''}: {_link(a.title, a.url)} – {_md(a.status)}{neu(a)}")
        L.append("")

    L.append("## Methodik\n")
    L.append(f"Suchbegriffe: {', '.join(cfg.get('terms', []))}. DIP: Titelsuche über `f.titel`, plus Positionen je Vorgang. "
             "Lobbyregister: Volltextsuche (`q`). Kernbezug = Suchbegriff im Titel des Regelungsvorhabens oder im "
             "referenzierten Gesetz/Antrag, bzw. Stellungnahme zu einem solchen Vorhaben; Randbezug = Begriff nur im "
             "Fließtext. Mehrfach versandte Papiere zählen einmal, die Versände stehen daneben. "
             "abgeordnetenwatch: aktuelle Wahlperiode, Ausschüsse nach Label. "
             "🆕 = seit dem letzten Lauf neu.\n")
    L.append("Quellen: Deutscher Bundestag, DIP (dip.bundestag.de); Deutscher Bundestag, Lobbyregister "
             "(lobbyregister.bundestag.de); abgeordnetenwatch.de (CC0).")
    return "\n".join(L)
