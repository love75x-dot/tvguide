// 키워드 직접 검색 (Cloudflare Pages Function)  →  /api/kw?q=키워드
// 네이버 키는 Cloudflare Pages → 설정 → 환경 변수(Secret)에만 두고, 화면에는 결과만 보냄.
//   NAVER_AD_API_KEY, NAVER_AD_SECRET, NAVER_AD_CUSTOMER_ID   (검색광고 API: 검색량·연관 키워드)
//   NAVER_HUB_ID, NAVER_HUB_SECRET                            (NAVER API HUB: 블로그·카페 글 수, 검색어 트렌드)
// 같은 키워드는 6시간 동안 저장해 두고 다시 씀 (API 호출 아끼기).

const AD = "https://api.searchad.naver.com";
const HUB = "https://naverapihub.apigw.ntruss.com";
const NEED = ["NAVER_AD_API_KEY", "NAVER_AD_SECRET", "NAVER_AD_CUSTOMER_ID", "NAVER_HUB_ID", "NAVER_HUB_SECRET"];
const CACHE_SEC = 6 * 3600;
const REL_DOCS = 12;   // 연관 키워드 중 블로그 글 수까지 볼 개수

const json = (obj, status = 200, extra = {}) => new Response(JSON.stringify(obj), {
  status, headers: { "content-type": "application/json; charset=utf-8", "access-control-allow-origin": "*", ...extra } });
const num = v => typeof v === "number" ? Math.round(v) : (String(v).includes("<") ? 5 : parseInt(String(v).replace(/,/g, "")) || 0);
const norm = s => String(s).replace(/\s+/g, "").toUpperCase();

// 황금 지수 = 월간 검색량 ÷ 블로그 글 수 (golden/score.py 와 같은 계산)
export function golden(search, docs) {
  const clip = x => Math.max(0, Math.min(1, x));
  const ratio = search / Math.max(docs, 1);
  const score = 70 * clip((Math.log10(Math.max(ratio, 1e-9)) + 2) / 2) + 30 * clip((Math.log10(Math.max(search, 1)) - 3) / Math.log10(50));
  const g = ratio >= 1 ? "g" : ratio >= 0.3 ? "a" : ratio >= 0.1 ? "b" : "r";
  return { ratio: Math.round(ratio * 1000) / 1000, score: Math.round(score * 10) / 10, grade: g };
}

export async function adStats(env, q) {
  const uri = "/keywordstool", ts = String(Date.now());
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(env.NAVER_AD_SECRET), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const sig = btoa(String.fromCharCode(...new Uint8Array(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(`${ts}.GET.${uri}`)))));
  const hints = (Array.isArray(q) ? q : [q]).slice(0, 5).map(k => k.replace(/[\s,]+/g, "")).join(",");   // 공백·쉼표 불가, 최대 5개
  const url = `${AD}${uri}?hintKeywords=${encodeURIComponent(hints)}&showDetail=1`;
  const r = await fetch(url, { headers: { "X-Timestamp": ts, "X-API-KEY": env.NAVER_AD_API_KEY, "X-Customer": String(env.NAVER_AD_CUSTOMER_ID), "X-Signature": sig } });
  if (!r.ok) throw new Error(`검색광고 API ${r.status}: ${(await r.text()).slice(0, 200)}`);
  return ((await r.json()).keywordList || []).map(x => {
    const pc = num(x.monthlyPcQcCnt), mo = num(x.monthlyMobileQcCnt);
    return { k: x.relKeyword, pc, mo, q: pc + mo, comp: x.compIdx || "",
      clk: Math.round((Number(x.monthlyAvePcClkCnt) || 0) + (Number(x.monthlyAveMobileClkCnt) || 0)),
      ctr: Math.round(((Number(x.monthlyAvePcCtr) || 0) * pc + (Number(x.monthlyAveMobileCtr) || 0) * mo) / Math.max(pc + mo, 1) * 100) / 100,
      ads: Number(x.plAvgDepth) || 0 };
  });
}

const hubHeaders = env => ({ "X-NCP-APIGW-API-KEY-ID": env.NAVER_HUB_ID, "X-NCP-APIGW-API-KEY": env.NAVER_HUB_SECRET, "Content-Type": "application/json" });

export async function hubSearch(env, kind, q, display = 1, sort = "sim") {
  const r = await fetch(`${HUB}/search/v1/${kind}?query=${encodeURIComponent(q)}&display=${display}&sort=${sort}`, { headers: hubHeaders(env) });
  if (!r.ok) throw new Error(`${kind} ${r.status}`);
  return r.json();
}

const ymd = d => d.toISOString().slice(0, 10);
async function monthlyTrend(env, q) {
  // 최근 13개월 월별 인기도(0~100). 이번 달(진행 중)은 빼고 지난 12개월만 씀.
  const now = new Date(Date.now() + 9 * 3600e3);
  const end = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), 0));          // 지난달 말일
  const start = new Date(Date.UTC(end.getUTCFullYear(), end.getUTCMonth() - 11, 1));   // 12개월 전 1일
  const body = { startDate: ymd(start), endDate: ymd(end), timeUnit: "month", keywordGroups: [{ groupName: q, keywords: [q] }] };
  const r = await fetch(`${HUB}/search-trend/v1/search`, { method: "POST", headers: hubHeaders(env), body: JSON.stringify(body) });
  if (!r.ok) throw new Error(`trend ${r.status}`);
  const data = ((await r.json()).results || [])[0]?.data || [];
  return data.map(d => ({ m: d.period.slice(0, 7), r: d.ratio }));
}

const strip = s => String(s || "").replace(/<[^>]*>/g, "").replace(/&quot;/g, '"').replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&#39;/g, "'");


// 네이버 검색창 자동완성 (공식 API 아님 → 막히면 빈 목록으로 넘어감)
const AC_SUFFIX = ["추천", "방법", "가격", "후기", "차이", "효과", "만들기", "비교"];
export async function autocomplete(q) {
  const u = "https://ac.search.naver.com/nx/ac?" + new URLSearchParams({ q, con: "1", frm: "nv", ans: "2", r_format: "json",
    r_enc: "UTF-8", r_unicode: "0", t_koreng: "1", run: "2", rev: "4", q_enc: "UTF-8", st: "100" });
  const r = await fetch(u, { headers: { "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Referer": "https://www.naver.com/", "Accept": "application/json" } });
  if (!r.ok) throw new Error(`자동완성 ${r.status}`);
  const j = await r.json(), out = [];
  for (const group of j.items || []) for (const it of group || []) {
    const k = Array.isArray(it) ? (Array.isArray(it[0]) ? it[0][0] : it[0]) : it;
    if (typeof k === "string" && k.trim() && !out.includes(k.trim())) out.push(k.trim());
  }
  return out;
}

// 자동완성: 키워드 그대로 + 질문형 꼬리말(추천·방법…)을 붙인 것
export async function suggestions(q) {
  const base = q.trim();
  const [main, ...more] = await Promise.all([base, ...AC_SUFFIX.map(s => `${base} ${s}`)].map(x => autocomplete(x).catch(() => null)));
  const ok = main !== null || more.some(x => x !== null);
  const seen = new Set((main || []).map(norm));
  const ask = [];
  more.forEach((list, i) => (list || []).slice(0, 3).forEach(k => {
    if (!seen.has(norm(k)) && norm(k) !== norm(base)) { seen.add(norm(k)); ask.push({ k, tag: AC_SUFFIX[i] }); }
  }));
  return { ok, ac: (main || []).filter(k => norm(k) !== norm(base)).slice(0, 10), ask: ask.slice(0, 18) };
}

export async function lookup(env, q) {
  const errors = [];
  const safe = (p, name) => p.catch(e => { errors.push(`${name}: ${e.message}`); return null; });
  const [ad, blog, cafe, trend, kin, sug] = await Promise.all([
    safe(adStats(env, q), "검색량"),
    safe(hubSearch(env, "blog", q, 5), "블로그"),
    safe(hubSearch(env, "cafearticle", q, 1), "카페"),
    safe(monthlyTrend(env, q), "트렌드"),
    safe(hubSearch(env, "kin", q, 10), "지식iN"),
    suggestions(q).catch(() => ({ ok: false, ac: [], ask: [] })),
  ]);
  const list = ad || [];
  const me = list.find(x => norm(x.k) === norm(q)) || null;
  const blogDocs = blog ? Number(blog.total) || 0 : null;
  const main = { found: !!me, ...(me || { pc: 0, mo: 0, q: 0, comp: "", clk: 0, ctr: 0, ads: 0 }), k: q,
    blog: blogDocs, cafe: cafe ? Number(cafe.total) || 0 : null };
  if (blogDocs != null) Object.assign(main, golden(main.q, blogDocs));

  // 월별 검색량 추정: 지난달 인기도를 '최근 한 달 검색량'에 맞춰 나머지 달을 비례 계산
  let months = [];
  if (trend && trend.length) {
    const last = trend[trend.length - 1].r || 0;
    months = trend.map(t => ({ m: t.m, r: t.r, est: last > 0 && main.q ? Math.round(main.q * t.r / last) : null }));
  }

  // 연관 키워드: 검색량 많은 순, 위쪽 몇 개는 블로그 글 수 → 황금 지수까지
  const rel = list.filter(x => x !== me).sort((a, b) => b.q - a.q).slice(0, 40);
  await Promise.all(rel.slice(0, REL_DOCS).map(async x => {
    try { x.blog = Number((await hubSearch(env, "blog", x.k, 1)).total) || 0; Object.assign(x, golden(x.q, x.blog)); }
    catch (e) { /* 글 수 실패는 비워 둠 */ }
  }));

  // 자동완성 키워드의 한 달 검색량: 연관 키워드에 있으면 그대로, 없으면 위쪽 5개만 따로 조회
  const vol = new Map(list.map(x => [norm(x.k), x.q]));
  const acKw = sug.ac.map(k => ({ k, q: vol.get(norm(k)) ?? null }));
  const askKw = sug.ask.map(x => ({ ...x, q: vol.get(norm(x.k)) ?? null }));
  const need = acKw.filter(x => x.q == null).slice(0, 5).map(x => x.k);
  if (need.length) {
    try { (await adStats(env, need)).forEach(x => vol.set(norm(x.k), x.q)); } catch (e) { /* 검색량 없이 보여줌 */ }
    acKw.concat(askKw).forEach(x => { if (x.q == null) x.q = vol.get(norm(x.k)) ?? null; });
  }
  const questions = [];
  for (const it of kin?.items || []) { const t = strip(it.title).trim(); if (t && !questions.some(x => x.t === t)) questions.push({ t, u: it.link }); }

  const posts = (blog?.items || []).map(it => ({ t: strip(it.title), u: it.link, n: strip(it.bloggername), d: it.postdate }));
  return { q, at: new Date().toISOString(), main, months, rel, posts, ac: acKw, ask: askKw, acOk: sug.ok, questions, errors };
}

export async function onRequestGet({ request, env, waitUntil }) {
  const u = new URL(request.url);
  const q = (u.searchParams.get("q") || "").replace(/\s+/g, " ").trim();
  if (!q) return json({ error: "키워드를 입력해 주세요." }, 400);
  if (q.length > 40) return json({ error: "키워드가 너무 길어요 (40자까지)." }, 400);
  const missing = NEED.filter(k => !env[k]);
  if (missing.length) return json({ error: "setup", missing }, 503);

  const cache = caches.default;
  const key = new Request(`${u.origin}/api/kw?v=2&q=${encodeURIComponent(q.toLowerCase())}`);
  const hit = await cache.match(key);
  if (hit) return hit;

  let data;
  try { data = await lookup(env, q); }
  catch (e) { return json({ error: "조회 중 문제가 생겼어요: " + e.message }, 502); }
  const res = json(data, 200, { "cache-control": data.errors.length ? "no-store" : `public, max-age=${CACHE_SEC}` });
  if (!data.errors.length) waitUntil(cache.put(key, res.clone()));
  return res;
}
