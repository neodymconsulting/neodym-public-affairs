"""SQLite-Ablage mit first_seen/last_seen, damit jeder Lauf ein Delta liefert."""
from __future__ import annotations

import csv
import sqlite3
from pathlib import Path

from .models import Edge, PAItem, now_iso

ITEM_COLS = ["uid", "source", "item_type", "source_id", "title", "date", "actor", "actor_type",
             "url", "summary", "status", "topic", "matched_terms", "extra"]

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS items (
  {", ".join(c + (" TEXT PRIMARY KEY" if c == "uid" else " TEXT") for c in ITEM_COLS)},
  first_seen TEXT, last_seen TEXT
);
CREATE TABLE IF NOT EXISTS edges (
  key TEXT PRIMARY KEY, source_node TEXT, target_node TEXT, relation TEXT,
  source_label TEXT, target_label TEXT, date TEXT, origin TEXT, topic TEXT,
  first_seen TEXT, last_seen TEXT
);
CREATE TABLE IF NOT EXISTS runs (run_at TEXT, topic TEXT, n_items INT, n_new INT, errors TEXT);
"""


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def upsert_items(self, items: list[PAItem]) -> set[str]:
        """Schreibt Items; gibt die UIDs zurück, die in diesem Lauf neu sind."""
        ts = now_iso()
        existing = {r[0] for r in self.db.execute("SELECT uid FROM items")}
        new = set()
        for it in items:
            row = it.to_row()
            if it.uid not in existing:
                new.add(it.uid)
            self.db.execute(
                f"""INSERT INTO items ({", ".join(ITEM_COLS)}, first_seen, last_seen)
                    VALUES ({", ".join("?" * len(ITEM_COLS))}, ?, ?)
                    ON CONFLICT(uid) DO UPDATE SET
                    {", ".join(f"{c}=excluded.{c}" for c in ITEM_COLS if c != "uid")}, last_seen=excluded.last_seen""",
                [row[c] for c in ITEM_COLS] + [ts, ts])
        self.db.commit()
        return new

    def upsert_edges(self, edges: list[Edge], topic: str) -> None:
        ts = now_iso()
        for e in edges:
            self.db.execute(
                """INSERT INTO edges VALUES (?,?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(key) DO UPDATE SET last_seen=excluded.last_seen,
                   source_label=excluded.source_label, target_label=excluded.target_label""",
                (e.key, e.source_node, e.target_node, e.relation, e.source_label, e.target_label,
                 e.date, e.origin, topic, ts, ts))
        self.db.commit()

    def log_run(self, topic: str, n_items: int, n_new: int, errors: list[str]) -> None:
        self.db.execute("INSERT INTO runs VALUES (?,?,?,?,?)", (now_iso(), topic, n_items, n_new, " | ".join(errors)))
        self.db.commit()

    def export_csv(self, outdir: Path, topic: str) -> list[Path]:
        outdir.mkdir(parents=True, exist_ok=True)
        paths = []
        for table, name in (("items", "items.csv"), ("edges", "edges.csv")):
            rows = self.db.execute(f"SELECT * FROM {table} WHERE topic=?", (topic,)).fetchall()
            p = outdir / name
            with p.open("w", newline="", encoding="utf-8-sig") as f:   # utf-8-sig: Excel/Power BI lesen Umlaute korrekt
                if rows:
                    w = csv.writer(f, delimiter=";")
                    w.writerow(rows[0].keys())
                    w.writerows([tuple(r) for r in rows])
            paths.append(p)
        # Gephi-Knotenliste
        nodes = {}
        for r in self.db.execute("SELECT * FROM edges WHERE topic=?", (topic,)):
            nodes.setdefault(r["source_node"], (r["source_label"], r["source_node"].split(":")[0]))
            nodes.setdefault(r["target_node"], (r["target_label"], r["target_node"].split(":")[0]))
        p = outdir / "nodes.csv"
        with p.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["Id", "Label", "Typ"])
            w.writerows([(k, v[0], v[1]) for k, v in nodes.items()])
        paths.append(p)
        return paths
