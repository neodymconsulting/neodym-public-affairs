"""API-Keys.

Reihenfolge je Quelle:
1. Umgebungsvariable (DIP_API_KEY, LOBBYREGISTER_API_KEY)
2. lokale Datei ~/.config/neodym-public-affairs/keys.json (wird über das Tool pa_configure_keys geschrieben)
3. nur Lobbyregister: den aktuell veröffentlichten öffentlichen Key von der offiziellen
   Open-Data-Seite des Bundestags lesen (lobbyregister.bundestag.de › Open Data/API)
4. eingebauter öffentlicher Key (PUBLIC_KEYS)

Die eingebauten Keys sind die öffentlichen, befristeten Schlüssel, die der Deutsche Bundestag
ohne Registrierung für alle bereitstellt (DIP: dip.bundestag.de › Hilfe › API; Lobbyregister:
Open-Data-Seite). Sie werden vom Bundestag regelmäßig getauscht. Für Dauerbetrieb einen persönlichen
Key anfordern: parlamentsdokumentation@bundestag.de bzw. lobbyregister@bundestag.de.
"""
from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path

from .http import get_text

log = logging.getLogger(__name__)

CONFIG_DIR = Path(os.getenv("PA_CONFIG_DIR", Path.home() / ".config" / "neodym-public-affairs"))
KEY_FILE = CONFIG_DIR / "keys.json"
LOBBY_OPEN_DATA = "https://www.lobbyregister.bundestag.de/informationen-und-hilfe/open-data-1049716"
DIP_KEY_HELP = "https://dip.bundestag.de/über-dip/hilfe/api"

ENV = {"dip": "DIP_API_KEY", "lobbyregister": "LOBBYREGISTER_API_KEY"}

# Öffentliche Schlüssel des Bundestags, Stand 29.11.2026 (befristet, werden getauscht)
PUBLIC_KEYS = {
    "dip": "R2BZaee.DjdCyihKZMf8AOjtScubP2EVydegzjmBIQ",
    "lobbyregister": "5bHB2zrUuHR6YdPoZygQhWfg2CBrjUOi",
}


class MissingKey(RuntimeError):
    pass


def _file() -> dict:
    try:
        return json.loads(KEY_FILE.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save(**keys: str | None) -> list[str]:
    data = _file()
    changed = []
    for src, val in keys.items():
        if val:
            data[src] = val.strip()
            changed.append(src)
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    KEY_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    try:
        KEY_FILE.chmod(0o600)
    except OSError:
        pass
    return changed


def _lobby_public_key() -> str | None:
    try:
        html = get_text(LOBBY_OPEN_DATA)
    except Exception as e:  # noqa: BLE001
        log.warning("Öffentlicher Lobbyregister-Key nicht abrufbar: %s", e)
        return None
    m = re.search(r"API-Key lautet:?\s*(?:<[^>]+>\s*)*([A-Za-z0-9]{24,64})", html)
    return m.group(1) if m else None


def get(source: str) -> str:
    val = os.getenv(ENV[source]) or _file().get(source)
    if val:
        return val
    if source == "lobbyregister":
        val = _lobby_public_key()
        if val:
            return val
    if PUBLIC_KEYS.get(source):
        return PUBLIC_KEYS[source]
    raise MissingKey(f"Kein {source}-Key verfügbar. Persönlichen oder aktuellen öffentlichen Key mit pa_configure_keys eintragen.")


def expired_hint(source: str) -> str:
    """Hinweis für HTTP 401/403: eingebauter öffentlicher Key vermutlich abgelaufen."""
    page = DIP_KEY_HELP if source == "dip" else LOBBY_OPEN_DATA
    return (f"Der {source}-Key wurde abgelehnt. Öffentliche Keys des Bundestags sind befristet. "
            f"Aktuellen Key von {page} holen oder einen persönlichen anfordern und mit pa_configure_keys eintragen.")


def status() -> dict:
    f = _file()
    return {src: ("Umgebungsvariable" if os.getenv(env) else "gespeichert" if f.get(src) else
                  "automatisch (offizielle Open-Data-Seite), sonst eingebauter öffentlicher Key" if src == "lobbyregister"
                  else "eingebauter öffentlicher Key")
            for src, env in ENV.items()}
