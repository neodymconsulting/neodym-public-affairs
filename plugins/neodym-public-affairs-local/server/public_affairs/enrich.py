"""Verknüpft die Quellen: DIP-Redner/Antragsteller <-> Ausschussmitglieder (abgeordnetenwatch)."""
from __future__ import annotations

import re
import unicodedata
from collections import defaultdict

from .models import PAItem
from .text import person_key

def _norm(t: str) -> str:
    """Vereinheitlicht Unicode (NFC) und Sonder-Bindestriche, damit Ländernamen sicher erkannt werden."""
    t = unicodedata.normalize("NFC", t)
    for ch in ("\u2010", "\u2011", "\u2012", "\u2013", "\u00a0"):
        t = t.replace(ch, "-" if ch != "\u00a0" else " ")
    return t.replace("\u00ad", "").strip()


LAENDER = ('Baden-Württemberg', 'Bayern', 'Berlin', 'Brandenburg', 'Bremen', 'Hamburg', 'Hessen', 'Mecklenburg-Vorpommern', 'Niedersachsen', 'Nordrhein-Westfalen', 'Rheinland-Pfalz', 'Saarland', 'Sachsen', 'Sachsen-Anhalt', 'Schleswig-Holstein', 'Thüringen')


def link_people(items: list[PAItem]) -> dict[str, dict]:
    """Liefert pro Person: Fraktion, Ausschussrolle(n) und DIP-Aktivitäten zum Thema."""
    people: dict[str, dict] = defaultdict(lambda: {"name": None, "fraktion": None, "ausschuesse": set(),
                                                    "aktivitaeten": [], "zusatz": None})
    for it in items:
        if it.item_type == "ausschuss_mitglied":
            p = people[it.extra["person_key"]]
            p["name"] = p["name"] or it.actor
            p["fraktion"] = p["fraktion"] or it.extra.get("fraktion")
            rl = p.setdefault("_rollen", {}).setdefault(it.extra["ausschuss"], [])
            for r in [it.extra["rolle"]] + it.extra.get("weitere_rollen", []):
                if r not in rl:
                    rl.append(r)
        elif it.item_type == "vorgangsposition":
            for a in it.extra.get("aktivitaeten", []):
                if not a.get("person"):
                    continue
                p = people[person_key(a["person"])]
                p["name"] = p["name"] or a["person"]
                p["zusatz"] = p["zusatz"] or a.get("zusatz")
                p["aktivitaeten"].append({"art": a.get("art"), "datum": it.date, "titel": it.title,
                                          "url": it.url, "seite": a.get("seite")})
    for p in people.values():
        for aus, rs in p.pop("_rollen", {}).items():
            order = {"Vorsitz": 0, "stv. Vorsitz": 1, "Obleute": 2, "Fraktionssprecher:in": 3}
            rs = sorted([r for r in rs if r != "Mitglied"], key=lambda r: order.get(r, 9)) or ["Mitglied"]
            p["ausschuesse"].add(f"{aus} ({', '.join(rs)})")
        p["ausschuesse"] = sorted(p["ausschuesse"])
        if not p["fraktion"] and p["zusatz"]:
            # "MdB, BÜNDNIS 90/DIE GRÜNEN" -> Fraktion; sonst Funktion übernehmen ("Minister, Baden-Württemberg")
            z = _norm(p["zusatz"])
            if "MdB" in z:
                p["fraktion"] = z.split(",")[-1].strip() or None
            else:
                letters = lambda t: re.sub(r"[^a-zäöüß]", "", t.lower())  # unsichtbare Zeichen im DIP ignorieren
                land = next((l for l in LAENDER if letters(l) in letters(z)), None)
                p["fraktion"] = (f"Landesregierung {land} (Bundesrat)" if land and len(letters(z)) <= len(letters(land)) + 3 else z) or None
        if p["fraktion"]:
            p["fraktion"] = p["fraktion"].replace("\u00ad", "")
    return dict(people)
