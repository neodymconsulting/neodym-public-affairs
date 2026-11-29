// Offline-Test des Workers: node worker/test/worker.test.mjs
// Ersetzt fetch durch Fixtures im Format der echten API-Antworten (Live-Abfragen 29.11.2026).
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import worker from "../worker.js";

const F = JSON.parse(readFileSync(new URL("./fixtures.json", import.meta.url)));
const calls = [];

globalThis.fetch = async (input) => {
  const url = new URL(typeof input === "string" ? input : input.url);
  calls.push(url);
  const p = url.searchParams;
  const ok = (body) => new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });
  if (url.host === "search.dip.bundestag.de") {
    assert.equal(p.get("apikey"), "test-dip");
    if (url.pathname.endsWith("/vorgang")) {
      if (p.get("cursor")) return ok({ ...F.DIP_VORGANG, documents: [] });
      return ok(p.get("f.titel") === "Primärversorgung" ? F.DIP_VORGANG : F.EMPTY_DIP);
    }
    if (url.pathname.endsWith("/vorgangsposition")) {
      return ok(p.get("f.vorgang") === "328213" && !p.get("cursor") ? F.DIP_POSITIONEN_328213 : F.EMPTY_DIP);
    }
  }
  if (url.host === "api.lobbyregister.bundestag.de") {
    assert.equal(p.get("apikey"), "test-lobby");
    return ok(F.LOBBY_SEARCH);
  }
  if (url.host === "www.abgeordnetenwatch.de") {
    const path = url.pathname.split("/").pop();
    if (path === "candidacies-mandates" && p.get("type")) return new Response("<html>404</html>", { status: 404 });
    const map = { "parliament-periods": F.AW_PERIODS, "candidacies-mandates": F.AW_MANDATES, committees: F.AW_COMMITTEES,
      "committee-memberships": F.AW_MEMBERSHIPS, polls: F.AW_POLLS };
    if (map[path]) return ok(map[path]);
  }
  throw new Error(`unerwarteter Aufruf ${url}`);
};

const env = { DIP_API_KEY: "test-dip", LOBBYREGISTER_API_KEY: "test-lobby" };
const ctx = { waitUntil() {} };
const rpc = async (body) => {
  const res = await worker.fetch(new Request("https://pa.example/mcp", { method: "POST", headers: { "Content-Type": "application/json", Accept: "application/json, text/event-stream" }, body: JSON.stringify(body) }), env, ctx);
  return { status: res.status, body: res.status === 202 ? null : await res.json() };
};

// --- Protokoll
let r = await rpc({ jsonrpc: "2.0", id: 1, method: "initialize", params: { protocolVersion: "2025-06-18", capabilities: {}, clientInfo: { name: "t", version: "0" } } });
assert.equal(r.body.result.protocolVersion, "2025-06-18");
assert.equal(r.body.result.serverInfo.name, "neodym-public-affairs");
r = await rpc({ jsonrpc: "2.0", method: "notifications/initialized" });
assert.equal(r.status, 202);
r = await rpc({ jsonrpc: "2.0", id: 2, method: "tools/list" });
const tools = r.body.result.tools;
assert.equal(tools.length, 5);
for (const t of tools) {
  assert.ok(t.title, `${t.name} ohne title`);
  assert.equal(t.annotations.readOnlyHint, true, `${t.name} ohne readOnlyHint`);
}
r = await rpc({ jsonrpc: "2.0", id: 3, method: "tools/call", params: { name: "nope", arguments: {} } });
assert.equal(r.body.error.code, -32602);

// --- Briefing
r = await rpc({ jsonrpc: "2.0", id: 4, method: "tools/call", params: { name: "pa_monitor_topic", arguments: {
  topic: "Primärversorgungssystem", terms: ["Primärversorgung", "Primärvers", "Primärarzt", "Patientensteuerung", "Ersteinschätzung"],
  dip_titel_terms: ["Primärversorgung"], lobby_queries: ["Primärversorgungssystem"], seit: "2026-05-01" } } });
const res = r.body.result;
assert.equal(res.isError, false, res.content[0].text);
const md = res.content[0].text;
for (const s of ["Primärversorgung gesetzlich verankern", "Ausschuss für Gesundheit (Bundestag) (1×)", "BKK Dachverband",
  "1.840.001–1.850.000 €", "Gesetz für Daten und digitale Innovation", "Patientensteuerung stärken", "Obleute",
  "Ausschuss aus der federführenden Überweisung im DIP übernommen", "Ausschuss für Gesundheit (Vorsitz, Obleute)",
  "2 (2026-02-11 – 2026-05-06)", "Bundestag (ohne Detail)", "Randbezug, nicht im Briefing", "🆕 = neu seit 2026-05-01",
  "Fraktion BÜNDNIS 90/DIE GRÜNEN", "CDU/CSU"]) assert.ok(md.includes(s), `fehlt: ${s}`);
for (const s of ["Pflegereform", "Haushaltsausschuss", "Gesundheitsversorgungsstärkungsgesetz", "Hilfsmittelversorgung",
  "Reform der Notfallversorgung", "­", "foreperson", "Nicht vollständig"]) assert.ok(!md.includes(s), `zu viel: ${s}`);
// neu seit 2026-05-01: nur der Zweitversand vom 06.05. und Vorgang 2026-03-18 nicht
assert.ok(md.includes("Primärversorgungssystem einführen](https://www.lobbyregister.bundestag.de/media/x/SG2605060001.pdf) 🆕"));
assert.ok(!md.includes("Fachkräfte entlasten](https://dip.bundestag.de/vorgang/328213) 🆕"));
// API-Keys tauchen nirgends in der Ausgabe auf
assert.ok(!md.includes("test-dip") && !md.includes("test-lobby"));

// --- Einzeltools
r = await rpc({ jsonrpc: "2.0", id: 5, method: "tools/call", params: { name: "pa_lobbyregister_search", arguments: { q: "Primärversorgungssystem", filter_terms: ["Primärversorgung", "Patientensteuerung"] } } });
const lobby = JSON.parse(r.body.result.content[0].text);
assert.equal(lobby.mit_themenbezug, 2);
assert.ok(!JSON.stringify(lobby).includes("Hilfsmittel"));
r = await rpc({ jsonrpc: "2.0", id: 6, method: "tools/call", params: { name: "pa_list_committees", arguments: {} } });
assert.deepEqual(JSON.parse(r.body.result.content[0].text).ausschuesse, ["Ausschuss für Gesundheit", "Haushaltsausschuss"]);
r = await rpc({ jsonrpc: "2.0", id: 7, method: "tools/call", params: { name: "pa_committee_members", arguments: { committee: "Gesundheit" } } });
const cm = JSON.parse(r.body.result.content[0].text);
assert.equal(cm.ausschuesse[0].mitglieder.find((m) => m.name === "Hans Theiss" && m.rolle === "Vorsitz").fraktion, "CDU/CSU");
r = await rpc({ jsonrpc: "2.0", id: 8, method: "tools/call", params: { name: "pa_dip_search", arguments: { term: "Primärversorgung" } } });
assert.equal(JSON.parse(r.body.result.content[0].text).treffer, 2);

// --- Fehlerfälle
const noKey = await worker.fetch(new Request("https://pa.example/mcp", { method: "POST", body: JSON.stringify({ jsonrpc: "2.0", id: 9, method: "tools/call", params: { name: "pa_dip_search", arguments: { term: "x" } } }) }), {}, ctx);
const nk = await noKey.json();
assert.equal(nk.result.isError, true);
const html = await worker.fetch(new Request("https://pa.example/"), env, ctx);
assert.ok((await html.text()).includes("https://pa.example/mcp"));
const bad = await worker.fetch(new Request("https://pa.example/mcp", { method: "POST", body: "{kaputt" }), env, ctx);
assert.equal(bad.status, 400);

console.log(`worker OK – ${calls.length} Upstream-Aufrufe, Briefing ${md.length} Zeichen`);
