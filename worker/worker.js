/**
 * NEODYM Public Affairs – Remote-MCP-Server (Cloudflare Worker, eine Datei, ohne Build-Schritt)
 *
 * Endpunkt: POST /mcp  (MCP Streamable HTTP, zustandslos, JSON-Antworten)
 * Quellen:  DIP (search.dip.bundestag.de), Lobbyregister (api.lobbyregister.bundestag.de),
 *           abgeordnetenwatch.de (www.abgeordnetenwatch.de/api/v2)
 * Secrets:  DIP_API_KEY, LOBBYREGISTER_API_KEY (im Cloudflare-Dashboard als Secret hinterlegen)
 *
 * Datenschutz: Der Server speichert keine Gesprächsinhalte und keine Nutzerdaten. Er gibt nur
 * Suchbegriffe an die drei öffentlichen Quellen weiter und puffert deren Antworten bis zu 24 h
 * im Cloudflare-Cache. Lizenz: MIT. © Matthias Wagner (NEODYM), https://neodymconsulting.com
 */

const VERSION = "1.0.3";
const SERVER_NAME = "neodym-public-affairs";
const PROTOCOL_VERSIONS = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"];
const UA = `neodym-public-affairs/${VERSION} (+https://neodymconsulting.com)`;
const DIP = "https://search.dip.bundestag.de/api/v1";
const LOBBY = "https://api.lobbyregister.bundestag.de/rest/v2";
const LOBBY_OPEN_DATA = "https://www.lobbyregister.bundestag.de/informationen-und-hilfe/open-data-1049716";
const AW = "https://www.abgeordnetenwatch.de/api/v2";
const BUNDESTAG = 5;
const DOCS_URL = "https://github.com/neodymconsulting/neodym-public-affairs";

// ------------------------------------------------------------------ Text-Helfer

const norm = (t) => (t ?? "").toString().normalize("NFC").replace(/[‐-–]/g, "-").replace(/ /g, " ").replace(/­/g, "");

function asText(x) {
  if (x === null || x === undefined) return "";
  if (typeof x === "string") return x;
  if (Array.isArray(x)) return x.map(asText).filter(Boolean).join(" ");
  if (typeof x === "object") {
    for (const k of ["de", "text", "title", "shortTitle", "customTitle", "name"]) {
      if (typeof x[k] === "string" && x[k].trim()) return x[k];
    }
    return Object.values(x).map(asText).filter(Boolean).join(" ");
  }
  return String(x);
}

const stripHtml = (s) => norm(s).replace(/<[^>]+>/g, " ").replace(/&nbsp;/g, " ").replace(/&amp;/g, "&").replace(/\s+/g, " ").trim();

function clip(s, n = 400) {
  s = stripHtml(s);
  if (s.length <= n) return s;
  const cut = s.slice(0, n - 1);
  return cut.slice(0, cut.lastIndexOf(" ")) + " …";
}

function matchTerms(text, terms) {
  if (!text) return [];
  const t = norm(text).toLowerCase();
  return terms.filter((term) => t.includes(norm(term).toLowerCase()));
}

function isoDate(s) {
  if (!s) return null;
  const m = String(s).match(/^(\d{4}-\d{2}-\d{2})/);
  if (m) return m[1];
  const d = String(s).match(/^(\d{2})\.(\d{2})\.(\d{4})/);
  return d ? `${d[3]}-${d[2]}-${d[1]}` : null;
}

function personKey(name) {
  return norm(name)
    .replace(/\(.*?\)/g, "")
    .replace(/\b(Dr\.|Prof\.|Dipl\.-\w+\.?|h\.\s?c\.|med\.|rer\.\s?\w+\.)\s*/gi, "")
    .split(",")[0]
    .replace(/\s+/g, " ")
    .trim()
    .toLowerCase();
}

const labelName = (label) => norm(label).replace(/\s*\(.*?\)\s*$/, "").trim();

// ------------------------------------------------------------------ HTTP mit Cache und Retry

class SourceError extends Error {
  constructor(source, msg, status) {
    super(msg);
    this.source = source;
    this.status = status;
  }
}

function buildUrl(base, path, params) {
  const u = new URL(`${base}/${path.replace(/^\//, "")}`);
  for (const [k, v] of Object.entries(params || {})) {
    if (v === null || v === undefined || v === "") continue;
    for (const item of Array.isArray(v) ? v : [v]) u.searchParams.append(k, String(item));
  }
  return u;
}

async function getJson(ctx, source, base, path, params, { ttl = 6 * 3600, secretParam = null } = {}) {
  const url = buildUrl(base, path, params);
  // Cache-Schlüssel ohne API-Key
  const keyUrl = new URL(url);
  if (secretParam) keyUrl.searchParams.delete(secretParam);
  const cacheKey = new Request(`https://cache.neodym-pa.internal/${encodeURIComponent(keyUrl.toString())}`);
  const cache = typeof caches !== "undefined" ? caches.default : null;
  if (cache) {
    const hit = await cache.match(cacheKey);
    if (hit) return hit.json();
  }
  let delay = 1000;
  for (let attempt = 0; attempt < 4; attempt++) {
    let res;
    try {
      res = await fetch(url.toString(), { headers: { "User-Agent": UA, Accept: "application/json" } });
    } catch (e) {
      if (attempt < 3) { await sleep(delay); delay *= 2; continue; }
      throw new SourceError(source, `${source} nicht erreichbar: ${e.message}`);
    }
    if (res.ok) {
      const text = await res.text();
      const data = JSON.parse(text);
      if (cache && ctx) {
        ctx.waitUntil(cache.put(cacheKey, new Response(text, {
          headers: { "Content-Type": "application/json", "Cache-Control": `max-age=${ttl}` },
        })));
      }
      return data;
    }
    if ([429, 500, 502, 503, 504].includes(res.status) && attempt < 3) {
      const ra = Number(res.headers.get("Retry-After"));
      await sleep(Number.isFinite(ra) && ra > 0 ? ra * 1000 : delay);
      delay *= 2;
      continue;
    }
    throw new SourceError(source, `HTTP ${res.status} bei ${source}`, res.status);
  }
  throw new SourceError(source, `${source}: keine Antwort`);
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// ------------------------------------------------------------------ Keys

async function lobbyKey(env) {
  if (env.LOBBYREGISTER_API_KEY) return env.LOBBYREGISTER_API_KEY;
  // Rückfall: aktuell veröffentlichten öffentlichen Key von der offiziellen Open-Data-Seite lesen
  try {
    const html = await (await fetch(LOBBY_OPEN_DATA, { headers: { "User-Agent": UA } })).text();
    const m = html.match(/API-Key lautet:?\s*(?:<[^>]+>\s*)*([A-Za-z0-9]{24,64})/);
    if (m) return m[1];
  } catch (_) { /* unten Fehler */ }
  throw new SourceError("lobbyregister", "Kein Lobbyregister-Key konfiguriert");
}

function dipKey(env) {
  if (env.DIP_API_KEY) return env.DIP_API_KEY;
  throw new SourceError("dip", "Kein DIP-Key konfiguriert (Secret DIP_API_KEY)");
}

// ------------------------------------------------------------------ DIP

const ABGESCHLOSSEN = /(abgeschlossen|erledigt|beantwortet|verkündet|abgelehnt|zurückgezogen|für erledigt erklärt)/i;

async function dipPaged(ctx, env, path, params, maxPages = 20) {
  const out = [];
  let cursor = null;
  for (let i = 0; i < maxPages; i++) {
    const data = await getJson(ctx, "dip", DIP, path, { ...params, apikey: dipKey(env), format: "json", cursor },
      { secretParam: "apikey" });
    const docs = data.documents || [];
    out.push(...docs);
    if (!docs.length || !data.cursor || data.cursor === cursor) break;
    cursor = data.cursor;
  }
  return out;
}

const vorgangUrl = (v) => `https://dip.bundestag.de/vorgang/${v.id}`;

function parseVorgang(v, terms, topic) {
  const initiative = v.initiative || [];
  const deskriptoren = (v.deskriptor || []).map((d) => d.name).filter(Boolean);
  const text = [v.titel || "", v.abstract || "", deskriptoren.join(" ")].join(" ");
  return item({
    source: "dip", item_type: "vorgang", source_id: String(v.id), title: v.titel || "",
    date: isoDate(v.datum), actor: initiative.join(", ") || null, url: vorgangUrl(v),
    summary: clip(v.abstract), status: v.beratungsstand || null, topic, matched_terms: matchTerms(text, terms),
    extra: {
      vorgangstyp: v.vorgangstyp, wahlperiode: v.wahlperiode, sachgebiet: v.sachgebiet || [], deskriptoren,
      offen: !ABGESCHLOSSEN.test(v.beratungsstand || ""),
    },
  });
}

function splitAktivitaet(a) {
  const parts = (a.titel || "").split(",").map((p) => p.trim());
  return [parts[0] || "", parts.slice(1).join(", ")];
}

function parsePositionen(vorgang, positionen) {
  const items = [];
  for (const p of positionen) {
    const fs = p.fundstelle || {};
    let urheber = fs.urheber || p.urheber || [];
    if (Array.isArray(urheber)) urheber = urheber.map((u) => (typeof u === "string" ? u : u.titel || u.bezeichnung || "")).join(", ");
    items.push(item({
      source: "dip", item_type: "vorgangsposition", source_id: String(p.id),
      title: `${p.vorgangsposition || ""}: ${p.titel || ""}`.replace(/^:\s*|:\s*$/g, ""),
      date: isoDate(p.datum), actor: urheber || null, url: fs.pdf_url || null, topic: vorgang.topic,
      matched_terms: vorgang.matched_terms, status: vorgang.status,
      extra: {
        vorgang_uid: vorgang.uid, dokumentnummer: fs.dokumentnummer, zuordnung: p.zuordnung,
        aktivitaeten: (p.aktivitaet_anzeige || []).map((a) => {
          const [person, zusatz] = splitAktivitaet(a);
          return { art: a.aktivitaetsart, person, zusatz, seite: a.seite };
        }),
        ueberweisung: (p.ueberweisung || []).map((u) => ({
          ausschuss: u.ausschuss, kuerzel: u.ausschuss_kuerzel, federfuehrend: u.federfuehrung,
          kammer: p.zuordnung === "BR" ? "Bundesrat" : "Bundestag",
        })),
      },
    }));
  }
  return items;
}

async function collectDip(ctx, env, cfg, topic, terms) {
  const raw = new Map();
  for (const term of cfg.titel_terms || terms) {
    for (const v of await dipPaged(ctx, env, "vorgang", {
      "f.titel": term, "f.wahlperiode": cfg.wahlperiode || [21], "f.datum.start": cfg.datum_start,
    })) if (!raw.has(String(v.id))) raw.set(String(v.id), v);
  }
  const items = [];
  // Positionen parallel abrufen (max. 6 gleichzeitige Verbindungen pro Worker)
  const vorgaenge = [...raw.values()].slice(0, 40);
  const positionen = await mapLimit(vorgaenge, 5, (v) => dipPaged(ctx, env, "vorgangsposition", { "f.vorgang": v.id }));
  vorgaenge.forEach((v, i) => {
    const vi = parseVorgang(v, terms, topic);
    items.push(vi, ...parsePositionen(vi, positionen[i]));
  });
  return items;
}

async function mapLimit(arr, limit, fn) {
  const out = new Array(arr.length);
  let i = 0;
  const worker = async () => { while (i < arr.length) { const k = i++; out[k] = await fn(arr[k]); } };
  await Promise.all(Array.from({ length: Math.min(limit, arr.length) }, worker));
  return out;
}

// ------------------------------------------------------------------ Lobbyregister

const RV_URL = (nr) => `https://www.lobbyregister.bundestag.de/inhalte-der-interessenvertretung/regelungsvorhabensuche/${nr}`;
const ORG_URL = (nr) => `https://www.lobbyregister.bundestag.de/suche/${nr}`;

// Eintragsstand laut API: Version und gültig ab (registerEntryDetails), sonst letzte Änderung des Kontos
function eintragsstand(e) {
  const d = e.registerEntryDetails || {};
  const ab = d.validFromDate || (e.accountDetails || {}).lastUpdateDate || null;
  return { version: d.version ?? null, gueltig_ab: ab ? String(ab).slice(0, 10) : null };
}
const deDate = (iso) => (iso ? iso.split("-").reverse().join(".") : "");
const standText = (nr, st) => [nr, st && st.version != null ? `Version ${st.version}` : "", st && st.gueltig_ab ? `Stand ${deDate(st.gueltig_ab)}` : ""].filter(Boolean).join(", ");
// Vom Lobbyregister erbetene Quellenangabe und Hinweis (Mail des Referats ZR 4, Dezember 2026)
const heuteDE = () => new Date().toLocaleDateString("de-DE", { timeZone: "Europe/Berlin", day: "2-digit", month: "2-digit", year: "numeric" });
const QUELLE_LOBBY = () => `Quelle: Lobbyregister für die Interessenvertretung gegenüber dem Deutschen Bundestag und der Bundesregierung, Deutscher Bundestag, https://www.lobbyregister.bundestag.de, abgerufen am ${heuteDE()}.`;
const HINWEIS_LOBBY = "Die Angaben im Lobbyregister tragen die Interessenvertreterinnen und Interessenvertreter selbst ein. Nach § 4 Absatz 3 Satz 2 LobbyRG sind sie allein für ihre Einträge verantwortlich.";

function orgName(e) {
  const li = e.lobbyistIdentity || {};
  if (li.name) return asText(li.name);
  return [li.commonFirstName || li.firstName, li.lastName].filter(Boolean).join(" ") || e.registerNumber || "?";
}

function recipients(group) {
  const LABEL = ["shortTitle", "title", "name", "label", "de"];
  const SKIP = new Set(["url", "code", "id", "en", "electionPeriod", "sendingDate", "pdfUrl"]);
  const out = [];
  const walk = (x) => {
    if (Array.isArray(x)) return x.forEach(walk);
    if (x && typeof x === "object") {
      const lab = LABEL.map((k) => x[k]).find((v) => typeof v === "string" && v.trim());
      if (lab) out.push(lab);
      for (const [k, v] of Object.entries(x)) if (!LABEL.includes(k) && !SKIP.has(k)) walk(v);
    } else if (typeof x === "string" && x.trim() && !x.startsWith("http")) out.push(x);
  };
  walk(Object.fromEntries(Object.entries(group).filter(([k]) => !SKIP.has(k))));
  const has = (x, key) => Array.isArray(x) ? x.some((i) => has(i, key))
    : x && typeof x === "object" ? (Array.isArray(x[key]) ? x[key].length > 0 : !!x[key]) || Object.values(x).some((v) => has(v, key)) : false;
  if (!out.length) {
    if (has(group, "parliament")) out.push("Bundestag (ohne Detail)");
    if (has(group, "federalGovernment")) out.push("Bundesregierung (ohne Detail)");
  }
  return [...new Set(out)];
}

function shortRefs(refs, n = 180) {
  const parts = [];
  for (let p of (refs || "").split(/\s*\|\s*/)) {
    p = p.replace(/Sozialgesetzbuch \(SGB\) Fünftes Buch \(V\)[^/|]*/g, "SGB V")
      .replace(/Sozialgesetzbuch \(SGB\) - Elftes Buch \(XI\)[^/|]*/g, "SGB XI").trim();
    if (p && !parts.includes(p)) parts.push(p);
  }
  const s = parts.join(" / ");
  return s.length <= n ? s : s.slice(0, s.slice(0, n - 1).lastIndexOf(" ")) + " …";
}

function rvRefText(rv) {
  const bits = [];
  for (const k of ["affectedLaws", "draftBill", "draftBills", "printedMatters", "regulatoryProjectReferences"]) {
    const v = rv[k];
    if (!v) continue;
    for (const x of Array.isArray(v) ? v : [v]) bits.push(asText(x));
  }
  return bits.filter(Boolean).join(" | ");
}

async function hashId(s) {
  const buf = await crypto.subtle.digest("SHA-1", new TextEncoder().encode(s));
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("").slice(0, 12);
}

async function parseEntry(e, terms, topic) {
  const nr = e.registerNumber || "";
  const name = orgName(e);
  const items = [];
  const rvs = (e.regulatoryProjects || {}).regulatoryProjects || [];
  const sts = (e.statements || {}).statements || [];
  const kernNrs = new Set();
  const kernTitles = new Set();

  for (const rv of rvs) {
    const refs = rvRefText(rv);
    const title = asText(rv.title);
    const desc = asText(rv.description);
    const titleHits = matchTerms(`${title} ${refs}`, terms);
    const hits = [...new Set([...titleHits, ...matchTerms(desc, terms)])];
    if (!hits.length) continue;
    const relevanz = titleHits.length ? "kern" : "rand";
    const rvNr = rv.regulatoryProjectNumber || (await hashId(title));
    items.push(item({
      source: "lobbyregister", item_type: "regelungsvorhaben", source_id: `${nr}/${rvNr}`, title, actor: name,
      url: String(rvNr).startsWith("RV") ? RV_URL(rvNr) : ORG_URL(nr), summary: clip(desc), topic, matched_terms: hits,
      extra: { registerNumber: nr, rv_nummer: rvNr, bezug: shortRefs(refs), relevanz },
    }));
    if (relevanz === "kern") { kernNrs.add(rvNr); kernTitles.add(title.trim().toLowerCase()); }
  }

  for (const st of sts) {
    const title = asText(st.regulatoryProjectTitle) || asText(st.title);
    const hits = matchTerms([title, asText(st.text), asText(st.description)].join(" "), terms);
    const titleHits = matchTerms(title, terms);
    const rvn = asText(st.regulatoryProjectNumber);
    const linked = rvn ? kernNrs.has(rvn) : kernTitles.has(title.trim().toLowerCase());
    if (!hits.length && !linked) continue;
    const relevanz = titleHits.length || linked ? "kern" : "rand";
    const groups = st.recipientGroups || [];
    const dates = groups.map((g) => isoDate(g.sendingDate)).filter(Boolean).sort();
    const adressaten = [...new Set(groups.flatMap(recipients))];
    let sid = asText(st.statementNumber) || asText(st.pdfUrl) || title;
    if (!sid.startsWith("SG")) sid = await hashId(sid);
    items.push(item({
      source: "lobbyregister", item_type: "stellungnahme", source_id: `${nr}/${sid}`, title,
      date: dates[0] || null, actor: name, url: asText(st.pdfUrl) || null, topic, matched_terms: hits,
      extra: { registerNumber: nr, adressaten, versanddaten: dates, rv_nummer: rvn || null, relevanz },
    }));
  }

  if (items.length) {
    const kern = items.some((i) => i.extra.relevanz === "kern");
    const fe = (e.financialExpenses || {});
    const eur = fe.financialExpensesEuro || {};
    items.unshift(item({
      source: "lobbyregister", item_type: "lobby_org", source_id: nr, title: name, actor: name, url: ORG_URL(nr), topic,
      matched_terms: [...new Set(items.flatMap((i) => i.matched_terms))].sort(),
      extra: {
        relevanz: kern ? "kern" : "rand",
        ausgaben_eur: { von: eur.from ?? null, bis: eur.to ?? null },
        n_regelungsvorhaben: items.filter((i) => i.item_type === "regelungsvorhaben" && i.extra.relevanz === "kern").length,
        n_stellungnahmen: items.filter((i) => i.item_type === "stellungnahme" && i.extra.relevanz === "kern").length,
        eintragsstand: eintragsstand(e),
      },
    }));
  }
  return items;
}

async function lobbySearch(ctx, env, q) {
  return getJson(ctx, "lobbyregister", LOBBY, "registerentries", { q, apikey: await lobbyKey(env), format: "json" },
    { ttl: 24 * 3600, secretParam: "apikey" });
}

async function collectLobby(ctx, env, cfg, topic, terms) {
  const entries = new Map();
  for (const q of (cfg.queries || terms.slice(0, 3)).slice(0, 3)) {
    const data = await lobbySearch(ctx, env, q);
    for (const e of data.results || []) if (!entries.has(e.registerNumber)) entries.set(e.registerNumber, e);
  }
  const items = [];
  for (const e of entries.values()) items.push(...(await parseEntry(e, terms, topic)));
  return items;
}

// ------------------------------------------------------------------ abgeordnetenwatch

const ROLLEN = {
  member: "Mitglied", alternate_member: "stv. Mitglied", chairperson: "Vorsitz", vice_chairperson: "stv. Vorsitz",
  foreperson: "Obleute", spokesperson: "Fraktionssprecher:in", chairman: "Vorsitz",
};
const ROLLEN_ORDER = { Vorsitz: 0, "stv. Vorsitz": 1, Obleute: 2, "Fraktionssprecher:in": 3 };

async function awAll(ctx, path, params, page = 500, max = 20000) {
  const out = [];
  for (let start = 0; start < max;) {
    let data;
    try {
      data = await getJson(ctx, "abgeordnetenwatch", AW, path, { ...params, range_start: start, range_end: page });
    } catch (e) {
      if (e.status === 404 && out.length) break; // leere Folgeseite
      throw e;
    }
    const batch = data.data || [];
    out.push(...batch);
    start += batch.length;
    const total = ((data.meta || {}).result || {}).total;
    if (!batch.length || batch.length < page || (total != null && start >= total)) break;
  }
  return out;
}

async function currentPeriod(ctx) {
  const periods = await awAll(ctx, "parliament-periods", { parliament: BUNDESTAG, type: "legislature" });
  const today = new Date().toISOString().slice(0, 10);
  const cur = periods.filter((p) => (p.start_date_period || "") <= today && today <= (p.end_date_period || "9999"));
  const pick = cur.length ? cur : periods.sort((a, b) => (b.start_date_period || "").localeCompare(a.start_date_period || ""));
  if (!pick.length) throw new SourceError("abgeordnetenwatch", "keine Wahlperiode gefunden");
  return pick[0];
}

function fraction(m) {
  const fm = m.fraction_membership || [];
  const active = fm.filter((f) => !f.valid_until);
  const f = (active.length ? active : fm)[0];
  return f ? labelName((f.fraction || {}).label || "") || null : null;
}

async function fractions(ctx, pid, warnings) {
  for (const params of [{ parliament_period: pid, type: "mandate" }, { parliament_period: pid }]) {
    try {
      const ms = await awAll(ctx, "candidacies-mandates", params);
      return new Map(ms.map((m) => [m.id, fraction(m)]));
    } catch (_) { /* nächste Variante */ }
  }
  warnings.push("Fraktionen nicht abrufbar, Fraktion kommt aus dem DIP");
  return new Map();
}

function parseMemberships(committee, memberships, frac, topic) {
  const cname = committee.label || "";
  return memberships.map((m) => {
    const cm = m.candidacy_mandate || {};
    const name = labelName(cm.label || "");
    let extraRoles = m.committee_roles_additional || [];
    if (typeof extraRoles === "string") extraRoles = [extraRoles];
    return item({
      source: "abgeordnetenwatch", item_type: "ausschuss_mitglied", source_id: `${committee.id}/${cm.id}/${m.id}`,
      title: `${name} – ${cname}`, actor: name, status: ROLLEN[m.committee_role || "member"] || m.committee_role, topic,
      extra: {
        ausschuss: cname, fraktion: frac.get(cm.id) || null, mandat_id: cm.id, person_key: personKey(name),
        weitere_rollen: extraRoles.filter((r) => typeof r === "string").map((r) => ROLLEN[r] || r),
      },
    });
  });
}

function parsePolls(polls, terms, topic) {
  return polls.flatMap((p) => {
    const hits = matchTerms(`${p.label || ""} ${p.field_intro || ""}`, terms);
    if (!hits.length) return [];
    return [item({
      source: "abgeordnetenwatch", item_type: "abstimmung", source_id: String(p.id), title: p.label || "",
      date: isoDate(p.field_poll_date), url: p.abgeordnetenwatch_url || null, summary: clip(p.field_intro),
      status: p.field_accepted === true ? "angenommen" : p.field_accepted === false ? "abgelehnt" : null, topic,
      matched_terms: hits,
    })];
  });
}

async function collectAw(ctx, cfg, topic, terms, warnings) {
  const period = await currentPeriod(ctx);
  const pid = period.id;
  const comms = await awAll(ctx, "committees", { field_legislature: pid });
  const aterms = cfg.ausschuss_terms || [];
  const committees = aterms.length ? comms.filter((c) => matchTerms(c.label, aterms).length) : [];
  if (!aterms.length) warnings.push("kein zuständiger Ausschuss bekannt (keine federführende Überweisung im DIP)");
  else if (!committees.length) warnings.push(`kein Ausschuss passt zu ${aterms.join(", ")}`);
  const items = [];
  if (committees.length) {
    const frac = await fractions(ctx, pid, warnings);
    for (const c of committees) {
      try {
        items.push(...parseMemberships(c, await awAll(ctx, "committee-memberships", { committee: c.id }), frac, topic));
      } catch (e) { warnings.push(`Mitglieder von ${c.label} nicht abrufbar`); }
    }
  }
  if (cfg.abstimmungen !== false) {
    try { items.push(...parsePolls(await awAll(ctx, "polls", { field_legislature: pid }), terms, topic)); }
    catch (_) { warnings.push("Abstimmungen nicht abrufbar"); }
  }
  return items;
}

// ------------------------------------------------------------------ Datenmodell und Verknüpfung

function item(o) {
  const it = { date: null, actor: null, url: null, summary: null, status: null, matched_terms: [], extra: {}, ...o };
  it.uid = `${it.source}:${it.item_type}:${it.source_id}`;
  return it;
}

const LAENDER = ["Baden-Württemberg", "Bayern", "Berlin", "Brandenburg", "Bremen", "Hamburg", "Hessen",
  "Mecklenburg-Vorpommern", "Niedersachsen", "Nordrhein-Westfalen", "Rheinland-Pfalz", "Saarland", "Sachsen",
  "Sachsen-Anhalt", "Schleswig-Holstein", "Thüringen"];

function linkPeople(items) {
  const people = new Map();
  const get = (k) => {
    if (!people.has(k)) people.set(k, { name: null, fraktion: null, rollen: new Map(), aktivitaeten: [], zusatz: null });
    return people.get(k);
  };
  for (const it of items) {
    if (it.item_type === "ausschuss_mitglied") {
      const p = get(it.extra.person_key);
      p.name ||= it.actor;
      p.fraktion ||= it.extra.fraktion;
      const rl = p.rollen.get(it.extra.ausschuss) || [];
      for (const r of [it.status, ...(it.extra.weitere_rollen || [])]) if (r && !rl.includes(r)) rl.push(r);
      p.rollen.set(it.extra.ausschuss, rl);
    } else if (it.item_type === "vorgangsposition") {
      for (const a of it.extra.aktivitaeten || []) {
        if (!a.person) continue;
        const p = get(personKey(a.person));
        p.name ||= a.person;
        p.zusatz ||= a.zusatz;
        p.aktivitaeten.push({ art: a.art, datum: it.date });
      }
    }
  }
  for (const p of people.values()) {
    p.ausschuesse = [...p.rollen.entries()].map(([aus, rs]) => {
      const r = rs.filter((x) => x !== "Mitglied").sort((a, b) => (ROLLEN_ORDER[a] ?? 9) - (ROLLEN_ORDER[b] ?? 9));
      return `${aus} (${(r.length ? r : ["Mitglied"]).join(", ")})`;
    }).sort();
    if (!p.fraktion && p.zusatz) {
      const z = norm(p.zusatz);
      if (z.includes("MdB")) p.fraktion = z.split(",").pop().trim() || null;
      else {
        // nur Buchstaben vergleichen: DIP-Texte enthalten teils unsichtbare oder abweichende Bindestriche
        const letters = (t) => t.toLowerCase().replace(/[^a-zäöüß]/g, "");
        const land = LAENDER.find((l) => letters(z).includes(letters(l)));
        p.fraktion = land && letters(z).length <= letters(land).length + 3 ? `Landesregierung ${land} (Bundesrat)` : z;
      }
    }
    if (p.fraktion) p.fraktion = norm(p.fraktion);
  }
  return people;
}

function federfuehrend(items) {
  const c = new Map();
  for (const it of items) {
    if (it.item_type !== "vorgangsposition") continue;
    for (const u of it.extra.ueberweisung || []) {
      if (u.federfuehrend && u.kammer === "Bundestag" && u.ausschuss) c.set(u.ausschuss, (c.get(u.ausschuss) || 0) + 1);
    }
  }
  return [...c.entries()].sort((a, b) => b[1] - a[1]).slice(0, 2).map(([a]) => a);
}

// ------------------------------------------------------------------ Briefing

const md = (s) => norm(s).replace(/\|/g, "/").replace(/\n/g, " ").trim();
const link = (t, u) => (u ? `[${md(t)}](${u})` : md(t));
const fmtNum = (n) => (typeof n === "number" ? n.toLocaleString("de-DE", { maximumFractionDigits: 0 }) : String(n));
function eur(x) {
  if (x.von == null && x.bis == null) return "–";
  if (!x.von && !x.bis) return "0 €";
  return `${fmtNum(x.von)}–${fmtNum(x.bis)} €`;
}
const counter = (arr) => {
  const m = new Map();
  for (const a of arr) m.set(a, (m.get(a) || 0) + 1);
  return [...m.entries()].sort((a, b) => b[1] - a[1]);
};

function briefing(topic, items, people, errors, cfg, seit) {
  const by = {};
  for (const it of items) (by[it.item_type] ||= []).push(it);
  const B = (k) => by[k] || [];
  const isNew = (it) => !!(seit && it.date && it.date >= seit);
  const neu = (it) => (isNew(it) ? " 🆕" : "");
  const kern = (i) => (i.extra.relevanz || "kern") === "kern";
  const L = [];
  const heute = new Date().toLocaleDateString("de-DE", { timeZone: "Europe/Berlin" });
  L.push(`# Public-Affairs-Briefing: ${topic}`);
  L.push(`Stand ${heute} · Quellen: DIP, Lobbyregister, abgeordnetenwatch.de${seit ? ` · 🆕 = neu seit ${seit}` : ""}\n`);

  L.push("## Überblick\n");
  L.push(`| Quelle | Objekt | Kernbezug |${seit ? " davon neu |" : ""}`);
  L.push(`|---|---|---:|${seit ? "---:|" : ""}`);
  const labels = [["vorgang", "DIP", "Parlamentarische Vorgänge"], ["vorgangsposition", "DIP", "Dokumente/Beratungen"],
    ["lobby_org", "Lobbyregister", "Interessenvertreter mit Themenbezug"],
    ["regelungsvorhaben", "Lobbyregister", "Eingetragene Regelungsvorhaben"],
    ["stellungnahme", "Lobbyregister", "Stellungnahmen (Versände)"],
    ["ausschuss_mitglied", "abgeordnetenwatch", "Ausschussmitgliedschaften"],
    ["abstimmung", "abgeordnetenwatch", "Namentliche Abstimmungen"]];
  for (const [k, src, lab] of labels) {
    const rows = B(k).filter(kern);
    L.push(`| ${src} | ${lab} | ${rows.length} |${seit ? ` ${rows.filter(isNew).length} |` : ""}`);
  }
  if (errors.length) L.push(`\n> ⚠️ Nicht vollständig: ${errors.join(" · ")}`);
  L.push("");

  L.push("## Parlament (DIP)\n");
  const vg = [...B("vorgang")].sort((a, b) => (b.date || "").localeCompare(a.date || ""));
  if (vg.length) {
    L.push("| Datum | Typ | Vorgang | Initiative | Stand |", "|---|---|---|---|---|");
    for (const v of vg.slice(0, 40)) L.push(`| ${v.date || ""} | ${md(v.extra.vorgangstyp)} | ${link(v.title, v.url)}${neu(v)} | ${md(v.actor)} | ${md(v.status)} |`);
    const offen = vg.filter((v) => v.extra.offen);
    if (offen.length) L.push(`\n**Offen:** ${offen.length} von ${vg.length} Vorgängen sind nicht abgeschlossen.`);
    const ff = counter(B("vorgangsposition").flatMap((p) => (p.extra.ueberweisung || []).filter((u) => u.federfuehrend).map((u) => `${u.ausschuss} (${u.kammer})`)));
    if (ff.length) L.push(`**Federführend überwiesen an:** ${ff.map(([a, n]) => `${a} (${n}×)`).join(", ")}`);
  } else {
    L.push("Keine Vorgänge mit den Suchbegriffen im Titel gefunden. Hinweis: Referentenentwürfe stehen erst als Regierungsentwurf im DIP.");
  }
  L.push("");

  const aktive = [...people.values()].filter((p) => p.aktivitaeten.length).sort((a, b) => b.aktivitaeten.length - a.aktivitaeten.length);
  if (aktive.length) {
    L.push("### Wer spricht im Bundestag zum Thema\n", "| Person | Fraktion / Funktion | Aktivitäten | Ausschuss |", "|---|---|---|---|");
    for (const p of aktive) {
      const arts = counter(p.aktivitaeten.map((a) => a.art)).map(([k, v]) => `${k} ${v}×`).join(", ");
      L.push(`| ${md(p.name)} | ${md(p.fraktion)} | ${arts} | ${md(p.ausschuesse.join("; ")) || "–"} |`);
    }
    L.push("");
  }

  L.push("## Interessenvertretung (Lobbyregister)\n");
  let orgs = B("lobby_org").filter(kern);
  const rand = [...B("regelungsvorhaben"), ...B("stellungnahme")].filter((i) => !kern(i));
  if (orgs.length) {
    const st = B("stellungnahme").filter(kern);
    const papiere = new Map();
    const versand = new Map();
    for (const s of st) {
      if (!papiere.has(s.actor)) papiere.set(s.actor, new Set());
      papiere.get(s.actor).add((s.title || "").trim().toLowerCase());
      versand.set(s.actor, (versand.get(s.actor) || 0) + 1);
    }
    const np = (o) => (papiere.get(o.title) || new Set()).size;
    orgs = orgs.sort((a, b) => (b.extra.n_regelungsvorhaben + np(b)) - (a.extra.n_regelungsvorhaben + np(a)));
    const CAP = cfg.max_eintraege || 25;
    L.push("| Organisation | Regelungsvorhaben | Positionspapiere (Versände) | Lobby-Ausgaben (Geschäftsjahr) |", "|---|---:|---:|---|");
    for (const o of orgs.slice(0, CAP)) L.push(`| ${link(o.title, o.url)}${neu(o)}<br>${md(standText(o.source_id, o.extra.eintragsstand))} | ${o.extra.n_regelungsvorhaben} | ${np(o)} (${versand.get(o.title) || 0}) | ${eur(o.extra.ausgaben_eur)} |`);
    if (orgs.length > CAP) L.push(`\n*… und ${orgs.length - CAP} weitere Organisationen mit Kernbezug (über pa_lobbyregister_search abrufbar).*`);
    L.push("\n### Regelungsvorhaben im Wortlaut der Verbände\n");
    const rvs = B("regelungsvorhaben").filter(kern);
    const bezugKurz = (b) => {
      const x = (b || "").split(" / ").filter((t) => t && t !== "SGB V" && t !== "SGB XI").join(" / ");
      return x.length > 90 ? x.slice(0, x.slice(0, 89).lastIndexOf(" ")) + " …" : x;
    };
    for (const o of orgs.slice(0, CAP)) {
      const mine = rvs.filter((r) => r.actor === o.title);
      if (!mine.length) continue;
      const shown = mine.slice(0, 3).map((r) => `${link(r.title, r.url)}${neu(r)}${bezugKurz(r.extra.bezug) ? ` (Bezug: ${md(bezugKurz(r.extra.bezug))})` : ""}`);
      L.push(`- **${md(o.title)}**: ${shown.join("; ")}${mine.length > 3 ? ` (+${mine.length - 3} weitere)` : ""}`);
    }
    if (st.length) {
      const grp = new Map();
      for (const s of st) {
        const key = `${s.actor}|${(s.title || "").trim().toLowerCase()}`;
        if (!grp.has(key)) grp.set(key, { items: [], adr: [] });
        const g = grp.get(key);
        g.items.push(s);
        for (const a of s.extra.adressaten || []) if (!g.adr.includes(a)) g.adr.push(a);
      }
      const rows = [...grp.values()].map((g) => ({ ...g, items: g.items.sort((a, b) => (b.date || "").localeCompare(a.date || "")) }))
        .sort((a, b) => (b.items[0].date || "").localeCompare(a.items[0].date || ""));
      L.push(`\n### Positionspapiere (neueste zuerst; ${rows.length} Papiere, ${st.length} Versände)\n`);
      L.push("| Zuletzt versandt | Organisation | Papier | Versände | Adressaten |", "|---|---|---|---:|---|");
      for (const g of rows.slice(0, cfg.max_eintraege || 25)) {
        const last = g.items[0];
        const first = g.items[g.items.length - 1];
        const spanne = g.items.length > 1 && first.date !== last.date ? ` (${first.date} – ${last.date})` : "";
        L.push(`| ${last.date || ""} | ${md(last.actor)} | ${link(last.title || "PDF", last.url)}${g.items.some(isNew) ? " 🆕" : ""} | ${g.items.length}${spanne} | ${md(g.adr.slice(0, 5).join(", ")) || "–"} |`);
      }
      if (rows.length > (cfg.max_eintraege || 25)) L.push(`\n*… und ${rows.length - (cfg.max_eintraege || 25)} ältere Positionspapiere.*`);
      const adr = counter(st.flatMap((s) => s.extra.adressaten || []));
      if (adr.length) L.push(`\n**Häufigste Adressaten:** ${adr.slice(0, 8).map(([a, n]) => `${a} (${n})`).join(", ")}`);
    }
    if (rand.length) {
      L.push(`\n*Randbezug, nicht im Briefing:* ${rand.length} weitere Einträge von ${new Set(rand.map((i) => i.actor)).size} Organisationen, in denen ein Suchbegriff nur im Fließtext vorkommt.`);
    }
  } else {
    L.push("Keine Registereinträge mit Themenbezug gefunden.");
  }
  L.push("");

  const am = B("ausschuss_mitglied");
  if (am.length) {
    L.push("## Zuständige Ausschüsse (abgeordnetenwatch)\n");
    if (cfg.ausschuss_quelle === "aus DIP abgeleitet") L.push("*Ausschuss aus der federführenden Überweisung im DIP übernommen.*\n");
    for (const aus of [...new Set(am.map((m) => m.extra.ausschuss))].sort()) {
      const members = am.filter((m) => m.extra.ausschuss === aus);
      const ordentlich = new Map(members.filter((m) => m.status !== "stv. Mitglied").map((m) => [m.extra.mandat_id, m]));
      const frak = counter([...ordentlich.values()].map((m) => m.extra.fraktion || "?"));
      L.push(`**${md(aus)}** – ${ordentlich.size} ordentliche Mitglieder nach Fraktion: ${frak.map(([k, v]) => `${k} ${v}`).join(", ")}`);
      const rollen = new Map();
      for (const m of members) {
        const rs = [m.status, ...(m.extra.weitere_rollen || [])].filter((r) => r && r !== "Mitglied" && r !== "stv. Mitglied");
        if (!rs.length) continue;
        if (!rollen.has(m.extra.mandat_id)) rollen.set(m.extra.mandat_id, { name: m.actor, fraktion: m.extra.fraktion, rollen: [] });
        const e = rollen.get(m.extra.mandat_id);
        for (const r of rs) if (!e.rollen.includes(r)) e.rollen.push(r);
      }
      if (rollen.size) {
        const o = (r) => ROLLEN_ORDER[r] ?? 9;
        L.push("Funktionen: " + [...rollen.values()].sort((a, b) => Math.min(...a.rollen.map(o)) - Math.min(...b.rollen.map(o)))
          .map((e) => `${md(e.name)} (${e.rollen.sort((a, b) => o(a) - o(b)).join(", ")}, ${md(e.fraktion)})`).join("; "));
      }
      L.push("");
    }
  }

  if (B("abstimmung").length) {
    L.push("## Namentliche Abstimmungen\n");
    for (const a of B("abstimmung").sort((x, y) => (y.date || "").localeCompare(x.date || ""))) L.push(`- ${a.date || ""}: ${link(a.title, a.url)} – ${md(a.status)}${neu(a)}`);
    L.push("");
  }

  L.push("## Methodik\n");
  L.push(`Suchbegriffe: ${(cfg.terms || []).join(", ")}. DIP: Titelsuche über \`f.titel\`, plus Positionen je Vorgang. Lobbyregister: Volltextsuche (\`q\`). Kernbezug = Suchbegriff im Titel des Regelungsvorhabens oder im referenzierten Gesetz/Antrag, bzw. Stellungnahme zu einem solchen Vorhaben; Randbezug = Begriff nur im Fließtext. Mehrfach versandte Papiere zählen einmal, die Versände stehen daneben. abgeordnetenwatch: aktuelle Wahlperiode, Ausschüsse nach Label.${seit ? ` 🆕 = Datum ab ${seit}.` : ""}\n`);
  L.push("Quellen: Deutscher Bundestag, DIP (dip.bundestag.de); abgeordnetenwatch.de (CC0). Werkzeug: NEODYM Public Affairs (neodymconsulting.com).\n");
  L.push(QUELLE_LOBBY() + " " + HINWEIS_LOBBY + " Registernummer und Eintragsstand stehen bei jeder Organisation.");
  return L.join("\n");
}

// ------------------------------------------------------------------ Tools

const STR_LIST = { type: "array", items: { type: "string" } };
const RO = { readOnlyHint: true, destructiveHint: false, openWorldHint: true };

const TOOLS = [
  {
    name: "pa_monitor_topic",
    title: "Thema monitoren (DIP, Lobbyregister, abgeordnetenwatch)",
    description: "Builds a public-affairs briefing in Markdown for one German federal policy topic: Bundestag proceedings (DIP) with documents, speakers and committee referrals; lobby register organisations, regulatory projects and position papers with recipients and declared spend; members and roles of the responsible committee; roll-call votes. Pass `seit` (YYYY-MM-DD) to mark items dated on or after that day as new.",
    inputSchema: {
      type: "object",
      properties: {
        topic: { type: "string", description: "Name des Themas, z. B. 'Primärversorgungssystem'" },
        terms: { ...STR_LIST, description: "Relevanzfilter als Teilstrings (Wortstämme)" },
        dip_titel_terms: { ...STR_LIST, description: "Exakte Wortformen für die DIP-Titelsuche (ganze Wörter)" },
        lobby_queries: { ...STR_LIST, description: "Volltextsuchen im Lobbyregister, höchstens 3" },
        wahlperiode: { type: "array", items: { type: "integer" }, description: "Standard [21]" },
        ausschuss_terms: { ...STR_LIST, description: "Ausschussfilter. Leer lassen: wird aus der federführenden DIP-Überweisung abgeleitet" },
        seit: { type: "string", description: "Markiert Einträge ab diesem Datum (JJJJ-MM-TT) als neu" },
        quellen: { type: "array", items: { type: "string", enum: ["dip", "lobbyregister", "abgeordnetenwatch"] } },
        max_eintraege: { type: "integer", description: "Höchstzahl Organisationen und Positionspapiere im Briefing (Standard 25, max. 60)" },
      },
      required: ["topic", "terms"],
    },
    annotations: RO,
  },
  {
    name: "pa_dip_search",
    title: "Bundestag-Vorgänge suchen (DIP)",
    description: "Searches Bundestag proceedings (Anträge, Anfragen, Gesetzentwürfe) whose title contains a word. Whole-word match.",
    inputSchema: { type: "object", properties: { term: { type: "string" }, wahlperiode: { type: "array", items: { type: "integer" } }, datum_start: { type: "string" }, limit: { type: "integer", default: 30 } }, required: ["term"] },
    annotations: RO,
  },
  {
    name: "pa_lobbyregister_search",
    title: "Lobbyregister durchsuchen",
    description: "Full-text search in the German Bundestag lobby register. Returns organisations with the regulatory projects and position papers that carry one of the filter terms in their title, plus declared lobbying spend.",
    inputSchema: { type: "object", properties: { q: { type: "string" }, filter_terms: { ...STR_LIST, description: "Standard: [q]" }, limit: { type: "integer", default: 25 } }, required: ["q"] },
    annotations: RO,
  },
  {
    name: "pa_committee_members",
    title: "Ausschussbesetzung (abgeordnetenwatch)",
    description: "Lists members of current Bundestag committees whose name contains the given text, with party and role.",
    inputSchema: { type: "object", properties: { committee: { type: "string", default: "Gesundheit" } } },
    annotations: RO,
  },
  {
    name: "pa_list_committees",
    title: "Bundestagsausschüsse auflisten",
    description: "Lists the committees of the current Bundestag term, to pick the responsible one for a topic.",
    inputSchema: { type: "object", properties: {} },
    annotations: RO,
  },
];

const QUELLE = { dip: "Deutscher Bundestag, DIP (dip.bundestag.de)", lobbyregister: "Deutscher Bundestag, Lobbyregister (lobbyregister.bundestag.de)", abgeordnetenwatch: "abgeordnetenwatch.de (CC0)" };

async function toolMonitor(a, env, ctx) {
  const topic = String(a.topic || "").trim();
  const terms = (a.terms || []).map(String).filter(Boolean);
  if (!topic || !terms.length) throw new Error("topic und terms sind Pflicht");
  const cfg = {
    topic, terms,
    dip: { titel_terms: a.dip_titel_terms?.length ? a.dip_titel_terms : terms, wahlperiode: a.wahlperiode?.length ? a.wahlperiode : [21] },
    lobby: { queries: a.lobby_queries?.length ? a.lobby_queries : terms.slice(0, 3) },
    aw: { ausschuss_terms: a.ausschuss_terms || [] },
    max_eintraege: Math.min(Math.max(Number(a.max_eintraege) || 25, 5), 60),
  };
  const quellen = a.quellen?.length ? a.quellen : ["dip", "lobbyregister", "abgeordnetenwatch"];
  const errors = [];
  const items = [];
  // DIP und Lobbyregister parallel; abgeordnetenwatch danach (braucht den Ausschuss aus dem DIP)
  const jobs = [];
  if (quellen.includes("dip")) jobs.push(collectDip(ctx, env, cfg.dip, topic, terms).then((r) => items.push(...r)).catch((e) => errors.push(errText("dip", e))));
  if (quellen.includes("lobbyregister")) jobs.push(collectLobby(ctx, env, cfg.lobby, topic, terms).then((r) => items.push(...r)).catch((e) => errors.push(errText("lobbyregister", e))));
  await Promise.all(jobs);
  if (quellen.includes("abgeordnetenwatch")) {
    if (!cfg.aw.ausschuss_terms.length) {
      cfg.aw.ausschuss_terms = federfuehrend(items);
      if (cfg.aw.ausschuss_terms.length) cfg.ausschuss_quelle = "aus DIP abgeleitet";
    }
    const warnings = [];
    try { items.push(...(await collectAw(ctx, cfg.aw, topic, terms, warnings))); }
    catch (e) { errors.push(errText("abgeordnetenwatch", e)); }
    errors.push(...warnings.map((w) => `abgeordnetenwatch (teilweise): ${w}`));
  }
  const uniq = new Map();
  for (const it of items) {
    if (uniq.has(it.uid)) uniq.get(it.uid).matched_terms = [...new Set([...uniq.get(it.uid).matched_terms, ...it.matched_terms])];
    else uniq.set(it.uid, it);
  }
  const all = [...uniq.values()];
  const seit = isoDate(a.seit);
  return briefing(topic, all, linkPeople(all), errors, cfg, seit);
}

function errText(source, e) {
  if (e.status === 401 || e.status === 403) return `${source}: Zugang abgelehnt (API-Key des Servers abgelaufen). Bitte an kontakt@neodymconsulting.com melden.`;
  return `${source}: ${e.message || e}`.slice(0, 220);
}

async function toolDip(a, env, ctx) {
  const docs = await dipPaged(ctx, env, "vorgang", { "f.titel": a.term, "f.wahlperiode": a.wahlperiode?.length ? a.wahlperiode : [21], "f.datum.start": a.datum_start }, 3);
  const out = docs.slice(0, a.limit || 30).map((v) => ({ datum: v.datum, typ: v.vorgangstyp, titel: v.titel, initiative: v.initiative || null, stand: v.beratungsstand, url: vorgangUrl(v) }));
  return JSON.stringify({ treffer: out.length, vorgaenge: out, quelle: QUELLE.dip }, null, 1);
}

async function toolLobby(a, env, ctx) {
  const terms = a.filter_terms?.length ? a.filter_terms : [a.q];
  const data = await lobbySearch(ctx, env, a.q);
  const orgs = [];
  for (const e of data.results || []) {
    const its = await parseEntry(e, terms, a.q);
    if (!its.length || its[0].extra.relevanz !== "kern") continue;
    const k = its.filter((i) => (i.extra.relevanz || "kern") === "kern");
    orgs.push({
      organisation: its[0].title, register: its[0].source_id, eintragsstand: its[0].extra.eintragsstand, url: its[0].url, ausgaben_eur: its[0].extra.ausgaben_eur,
      regelungsvorhaben: k.filter((i) => i.item_type === "regelungsvorhaben").map((i) => ({ titel: i.title, url: i.url, bezug: i.extra.bezug })),
      stellungnahmen: k.filter((i) => i.item_type === "stellungnahme").map((i) => ({ zu: i.title, datum: i.date, pdf: i.url, adressaten: i.extra.adressaten })),
    });
    if (orgs.length >= (a.limit || 25)) break;
  }
  return JSON.stringify({ suchtreffer_gesamt: data.totalResultCount, mit_themenbezug: orgs.length, organisationen: orgs, quelle: QUELLE_LOBBY(), hinweis: HINWEIS_LOBBY }, null, 1);
}

async function toolCommittee(a, env, ctx) {
  const period = await currentPeriod(ctx);
  const warnings = [];
  const comms = (await awAll(ctx, "committees", { field_legislature: period.id })).filter((c) => matchTerms(c.label, [a.committee || "Gesundheit"]).length);
  const frac = comms.length ? await fractions(ctx, period.id, warnings) : new Map();
  const out = [];
  for (const c of comms) {
    const its = parseMemberships(c, await awAll(ctx, "committee-memberships", { committee: c.id }), frac, "");
    out.push({ ausschuss: c.label, mitglieder: its.map((i) => ({ name: i.actor, fraktion: i.extra.fraktion, rolle: i.status, weitere_rollen: i.extra.weitere_rollen })) });
  }
  return JSON.stringify({ wahlperiode: period.label, ausschuesse: out, hinweise: warnings, quelle: QUELLE.abgeordnetenwatch }, null, 1);
}

async function toolCommittees(a, env, ctx) {
  const period = await currentPeriod(ctx);
  const labels = [...new Set((await awAll(ctx, "committees", { field_legislature: period.id })).map((c) => c.label).filter(Boolean))].sort();
  return JSON.stringify({ wahlperiode: period.label, ausschuesse: labels, quelle: QUELLE.abgeordnetenwatch }, null, 1);
}

const HANDLERS = { pa_monitor_topic: toolMonitor, pa_dip_search: toolDip, pa_lobbyregister_search: toolLobby, pa_committee_members: toolCommittee, pa_list_committees: toolCommittees };

// ------------------------------------------------------------------ MCP (Streamable HTTP, zustandslos)

async function handleRpc(msg, env, ctx) {
  const { id, method, params = {} } = msg || {};
  if (id === undefined || id === null) return null; // Notification
  const ok = (result) => ({ jsonrpc: "2.0", id, result });
  const fail = (code, message) => ({ jsonrpc: "2.0", id, error: { code, message } });
  switch (method) {
    case "initialize": {
      const req = params.protocolVersion;
      return ok({
        protocolVersion: PROTOCOL_VERSIONS.includes(req) ? req : PROTOCOL_VERSIONS[0],
        capabilities: { tools: { listChanged: false } },
        serverInfo: { name: SERVER_NAME, title: "NEODYM Public Affairs", version: VERSION },
        instructions: "Public-Affairs-Monitoring für die deutsche Bundespolitik. Für ein vollständiges Briefing pa_monitor_topic mit Themenname und Suchbegriffen aufrufen. Jede Aussage mit den gelieferten Links belegen und die Quellenzeile übernehmen.",
      });
    }
    case "ping": return ok({});
    case "tools/list": return ok({ tools: TOOLS });
    case "tools/call": {
      const h = HANDLERS[params.name];
      if (!h) return fail(-32602, `Unbekanntes Tool: ${params.name}`);
      try {
        return ok({ content: [{ type: "text", text: await h(params.arguments || {}, env, ctx) }], isError: false });
      } catch (e) {
        const text = e instanceof SourceError ? errText(e.source, e) : `${e.name || "Fehler"}: ${e.message || e}`;
        return ok({ content: [{ type: "text", text }], isError: true });
      }
    }
    default: return fail(-32601, `Methode nicht unterstützt: ${method}`);
  }
}

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "POST, GET, OPTIONS, DELETE",
  "Access-Control-Allow-Headers": "Content-Type, Accept, Mcp-Session-Id, Mcp-Protocol-Version, Authorization",
  "Access-Control-Expose-Headers": "Mcp-Session-Id",
};

const json = (body, status = 200) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json; charset=utf-8", ...CORS } });

const INFO_HTML = `<!doctype html><html lang="de"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>NEODYM Public Affairs – MCP-Server</title>
<style>body{font:16px/1.55 system-ui,sans-serif;max-width:42rem;margin:3rem auto;padding:0 1rem;color:#0b1120}code{background:#eef;padding:.1em .3em;border-radius:4px}a{color:#c2570c}</style>
<h1>NEODYM Public Affairs</h1>
<p>MCP-Server für Public-Affairs-Monitoring der deutschen Bundespolitik: Bundestag (DIP), Lobbyregister und abgeordnetenwatch.de.</p>
<p>In Claude als Connector mit der Adresse <code>${"{ORIGIN}"}/mcp</code> hinzufügen oder das Plugin <b>NEODYM Public Affairs</b> installieren.</p>
<p>Der Server speichert keine Gesprächsinhalte. Dokumentation und Datenschutz: <a href="${DOCS_URL}">${DOCS_URL}</a> · Kontakt: kontakt@neodymconsulting.com</p>
</html>`;

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: CORS });
    if (url.pathname === "/" && request.method === "GET") {
      return new Response(INFO_HTML.replace("{ORIGIN}", url.origin), { headers: { "Content-Type": "text/html; charset=utf-8" } });
    }
    if (url.pathname === "/health") return json({ ok: true, version: VERSION });
    if (url.pathname !== "/mcp") return json({ error: "not found" }, 404);
    if (request.method === "GET") return new Response("SSE nicht unterstützt – POST verwenden", { status: 405, headers: { Allow: "POST", ...CORS } });
    if (request.method === "DELETE") return new Response(null, { status: 204, headers: CORS });
    if (request.method !== "POST") return json({ error: "method not allowed" }, 405);
    let body;
    try { body = await request.json(); }
    catch { return json({ jsonrpc: "2.0", id: null, error: { code: -32700, message: "Parse error" } }, 400); }
    if (Array.isArray(body)) {
      const res = (await Promise.all(body.map((m) => handleRpc(m, env, ctx)))).filter(Boolean);
      return res.length ? json(res) : new Response(null, { status: 202, headers: CORS });
    }
    const res = await handleRpc(body, env, ctx);
    return res ? json(res) : new Response(null, { status: 202, headers: CORS });
  },
};

