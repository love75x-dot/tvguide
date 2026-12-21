// 여러 키워드의 한 달 검색량 한꺼번에  →  /api/vol?k=키워드1|키워드2|...  (한 번에 25개까지)
// 검색광고 API는 5개씩 물어볼 수 있어서 최대 5번 호출. 6시간 저장.
import { adStats } from "./kw.js";

const MAX = 25;
const norm = s => String(s).replace(/\s+/g, "").toUpperCase();
const json = (obj, status = 200, extra = {}) => new Response(JSON.stringify(obj), {
  status, headers: { "content-type": "application/json; charset=utf-8", ...extra } });

export async function onRequestGet({ request, env, waitUntil }) {
  const u = new URL(request.url);
  const ks = [...new Set((u.searchParams.get("k") || "").split("|").map(s => s.replace(/\s+/g, " ").trim().slice(0, 40)).filter(Boolean))].slice(0, MAX);
  if (!ks.length) return json({ error: "키워드가 없어요." }, 400);
  const missing = ["NAVER_AD_API_KEY", "NAVER_AD_SECRET", "NAVER_AD_CUSTOMER_ID"].filter(k => !env[k]);
  if (missing.length) return json({ error: "setup", missing }, 503);

  const cache = caches.default;
  const key = new Request(`${u.origin}/api/vol?v=1&k=${encodeURIComponent(ks.map(k => k.toLowerCase()).join("|"))}`);
  const hit = await cache.match(key);
  if (hit) return hit;

  const vol = {}, stat = new Map();
  let failed = 0;
  const groups = [];
  for (let i = 0; i < ks.length; i += 5) groups.push(ks.slice(i, i + 5));
  await Promise.all(groups.map(async g => {
    try { (await adStats(env, g)).forEach(x => stat.set(norm(x.k), x)); } catch (e) { failed++; }
  }));
  // 검색광고에 없는 키워드 = 한 달 10회 미만이거나 데이터 없음 → 0
  for (const k of ks) { const s = stat.get(norm(k)); vol[k] = s ? { q: s.q, mo: s.mo, pc: s.pc, comp: s.comp } : (failed ? null : { q: 0 }); }
  const res = json({ vol, failed }, 200, { "cache-control": failed ? "no-store" : "public, max-age=21600" });
  if (!failed) waitUntil(cache.put(key, res.clone()));
  return res;
}
