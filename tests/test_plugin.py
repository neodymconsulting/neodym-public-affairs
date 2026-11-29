"""Offline-Tests: Pipeline mit Fixtures + MCP-Protokoll über stdio.
Ausführen: python3 tests/test_plugin.py
"""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))
sys.path.insert(0, str(ROOT / "tests"))

import fixtures as F  # noqa: E402
from public_affairs import http  # noqa: E402
from public_affairs.pipeline import build_config, run  # noqa: E402

os.environ["DIP_API_KEY"] = "test-dip"
os.environ["LOBBYREGISTER_API_KEY"] = "test-lobby"


def fake_get(self, path, params=None):
    params = params or {}
    if "dip" in self.base_url:
        assert params.get("apikey") == "test-dip"
        if path == "vorgang":
            if params.get("cursor"):
                return {**F.DIP_VORGANG, "documents": []}
            return F.DIP_VORGANG if params.get("f.titel") == "Primärversorgung" else F.EMPTY_DIP
        if path == "vorgangsposition":
            return F.DIP_POSITIONEN_328213 if params["f.vorgang"] == "328213" and not params.get("cursor") else F.EMPTY_DIP
    if "lobbyregister" in self.base_url:
        assert params.get("apikey") == "test-lobby"
        return F.LOBBY_SEARCH
    if "abgeordnetenwatch" in self.base_url:
        if path == "candidacies-mandates" and params.get("type"):
            err = RuntimeError("404 Not Found")
            err.status = 404  # wie im Live-Lauf
            raise err
        return {"parliament-periods": F.AW_PERIODS, "candidacies-mandates": F.AW_MANDATES, "committees": F.AW_COMMITTEES,
                "committee-memberships": F.AW_MEMBERSHIPS, "polls": F.AW_POLLS}[path]
    raise AssertionError(path)


def test_pipeline():
    real = http.Client.get
    http.Client.get = fake_get
    out = Path(tempfile.mkdtemp())
    try:
        cfg = build_config("Primärversorgungssystem",
                           ["Primärversorgung", "Primärarzt", "Patientensteuerung", "Ersteinschätzung"],
                           dip_titel_terms=["Primärversorgung", "Primärarztsystem"],
                           lobby_queries=["Primärversorgungssystem"])
        r = run(cfg, out, use_cache=False)
        md = r["markdown"]
        assert not r["errors"], r["errors"]
        assert r["new"] == r["items"] > 0
        for s in ("Primärversorgung gesetzlich verankern", "Ausschuss für Gesundheit (Vorsitz, Obleute)", "BKK Dachverband",
                  "1.840.001–1.850.000 €", "Obleute", "Randbezug, nicht im Briefing", "Ausschuss für Gesundheit (Bundestag)", "2 (2026-02-11 – 2026-05-06)", "1 (2)", "Patientensteuerung stärken", "Gesetz für Daten und digitale Innovation"):
            assert s in md, s
        for s in ("Pflegereform", "Haushaltsausschuss", "Gesundheitsversorgungsstärkungsgesetz", "Hilfsmittelversorgung", "Reform der Notfallversorgung", "\u00ad", "foreperson"):
            assert s not in md, s
        assert run(cfg, out, use_cache=False)["new"] == 0
        print("pipeline OK:", r["items"], "Items,", r["edges"], "Kanten")
    finally:
        http.Client.get = real
        shutil.rmtree(out)


def test_mcp_stdio():
    cfgdir = tempfile.mkdtemp()
    env = {**os.environ, "PA_CONFIG_DIR": cfgdir, "PA_DATA_DIR": tempfile.mkdtemp()}
    env.pop("DIP_API_KEY"); env.pop("LOBBYREGISTER_API_KEY")
    msgs = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "pa_configure_keys", "arguments": {}}},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "pa_dip_search", "arguments": {"term": "Primärversorgung"}}},
        {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "pa_configure_keys", "arguments": {"dip_api_key": "abc"}}},
        {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "nope", "arguments": {}}},
    ]
    p = subprocess.run([sys.executable, str(ROOT / "server" / "server.py")], input="\n".join(json.dumps(m) for m in msgs) + "\n",
                       capture_output=True, text=True, env=env, timeout=30)
    res = {r["id"]: r for r in map(json.loads, p.stdout.splitlines())}
    assert set(res) == {1, 2, 3, 4, 5, 6}, p.stdout + p.stderr  # keine Antwort auf Notification
    assert res[1]["result"]["protocolVersion"] == "2025-06-18"
    assert len(res[2]["result"]["tools"]) == 7
    assert "fehlt" in res[3]["result"]["content"][0]["text"]
    assert res[4]["result"]["isError"] and "DIP-Key" in res[4]["result"]["content"][0]["text"]
    assert "Gespeichert: dip" in res[5]["result"]["content"][0]["text"]
    assert oct(Path(cfgdir, "keys.json").stat().st_mode)[-3:] == "600"
    assert res[6]["error"]["code"] == -32602
    print("mcp stdio OK")


def test_chat_tools():
    """/monitor und /themen: Ausschuss aus DIP, Themenliste, Wiederholung mit gespeicherter Konfiguration."""
    data = Path(tempfile.mkdtemp())
    os.environ["PA_DATA_DIR"] = str(data)
    import importlib
    import public_affairs.pipeline as pl
    importlib.reload(pl)
    sys.path.insert(0, str(ROOT / "server"))
    import server as srv
    importlib.reload(srv)
    real = http.Client.get
    http.Client.get = fake_get
    try:
        assert "Noch keine Themen" in srv.t_topics({})
        try:
            srv.t_monitor({"topic": "Unbekannt"})
            raise AssertionError("ohne terms muss ein neues Thema scheitern")
        except ValueError as e:
            assert "Suchbegriffe" in str(e)
        out = srv.t_monitor({"topic": "Primärversorgungssystem", "terms": ["Primärversorgung", "Patientensteuerung"],
                             "dip_titel_terms": ["Primärversorgung"], "lobby_queries": ["Primärversorgungssystem"]})
        assert "Ausschuss aus der federführenden Überweisung im DIP übernommen" in out, out[:500]
        assert "Ausschuss für Gesundheit" in out and "Fehler:" not in out
        topics = json.loads(srv.t_topics({}))["themen"]
        assert topics[0]["thema"] == "Primärversorgungssystem" and topics[0]["ausschuss"] == ["Ausschuss für Gesundheit"]
        again = srv.t_monitor({"topic": "Primärversorgungssystem"})
        assert again.startswith("Wiederholter Lauf") and "davon 0 neu" in again
        assert json.loads(srv.t_committees({}))["ausschuesse"] == ["Ausschuss für Gesundheit", "Haushaltsausschuss"]
        print("chat tools OK")
    finally:
        http.Client.get = real
        shutil.rmtree(data)


if __name__ == "__main__":
    test_pipeline()
    test_mcp_stdio()
    test_chat_tools()
