"""Gemeinsames Datenmodell für alle Quellen.

Jede Quelle liefert PAItems (Dokumente, Vorgänge, Stellungnahmen, Abstimmungen …)
und Edges (Akteur -> Objekt), damit Ergebnisse direkt in die Mediendaten-Pipeline
oder in eine Netzwerkanalyse (Gephi, networkx) wandern können.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class PAItem:
    source: str            # dip | lobbyregister | abgeordnetenwatch
    item_type: str         # vorgang, vorgangsposition, lobby_org, regelungsvorhaben, stellungnahme, ausschuss_mitglied, abstimmung
    source_id: str
    title: str
    date: str | None = None          # ISO yyyy-mm-dd
    actor: str | None = None         # Urheber / Organisation / Person
    actor_type: str | None = None    # fraktion, ministerium, organisation, mdb, ausschuss
    url: str | None = None
    summary: str | None = None
    status: str | None = None
    topic: str | None = None
    matched_terms: list[str] = field(default_factory=list)
    extra: dict = field(default_factory=dict)

    @property
    def uid(self) -> str:
        return f"{self.source}:{self.item_type}:{self.source_id}"

    def to_row(self) -> dict:
        d = asdict(self)
        d["uid"] = self.uid
        d["matched_terms"] = "; ".join(self.matched_terms)
        d["extra"] = json.dumps(self.extra, ensure_ascii=False)
        return d


@dataclass
class Edge:
    source_node: str       # z. B. "mdb:Dr. Armin Grau" oder "org:R002706"
    target_node: str       # z. B. PAItem.uid
    relation: str          # rede, antrag, stellungnahme_an, regelungsvorhaben, mitglied, federfuehrend …
    source_label: str = ""
    target_label: str = ""
    date: str | None = None
    origin: str = ""       # Quelle, aus der die Kante stammt

    @property
    def key(self) -> str:
        return f"{self.source_node}|{self.relation}|{self.target_node}"
