// 여러 키워드의 한 달 검색량·블로그 글 수·황금 지수를 한 번에  →  /api/vol?q=생강 효능,생강 부작용 (최대 5개)
// 건강 탭 「효능 글감」에서 씀. 네이버 키는 kw.js 와 같은 Cloudflare 환경 변수.
import { adStats, hubSearch, golden } from "./kw.js";

const NEED = ["NAVER_AD_API_KEY", "NAVER_AD_SECRET", "NAVER_AD_CUSTOMER_ID", "NAVER_HUB_ID", "NAVER_HUB_SECRET"];
const CACHE_SEC = 24 * 3600;
const json = (obj, status = 200, extra = {}) => new Response(JSON.stringify(obj), {
  status, headers: { "content-type": "application/json; charset=utf-8", "access-control-allow-origin": "*", ...extra } });
const norm = s => String(s).replace(/\s+/g, "").toUpperCase();

export async function onRequestGet({ request, env, waitUntil }) {
  const u = new URL(request.url);
  const list = [...new Set((u.searchParams.get("q") || "").split(",").map(s => s.replace(/\s+/g, " ").trim()).filter(s => s && s.length <= 40))].slice(0, 5);
  if (!list.length) return json({ error: "키워드를 입력해 주세요." }, 400);
  const missing = NEED.filter(k => !env[k]);
  if (missing.length) return json({ error: "setup", missing }, 503);

  const cache = caches.default;
  const key = new Request(`${u.origin}/api/vol?v=1&q=${encodeURIComponent(list.join(",").toLowerCase())}`);
  const hit = await cache.match(key);
  if (hit) return hit;

  let ad = [], bad = false;
  try { ad = await adStats(env, list); } catch (e) { bad = true; }
  const vol = new Map(ad.map(x => [norm(x.k), x]));
  const rows = await Promise.all(list.map(async k => {
    const a = vol.get(norm(k));
    const r = { k, q: a ? a.q : (bad ? null : 0), comp: a ? a.comp : "" };
    try { r.blog = Number((await hubSearch(env, "blog", k, 1)).total) || 0; } catch (e) { r.blog = null; bad = true; }
    if (r.q != null && r.blog != null) Object.assign(r, golden(r.q, r.blog));
    return r;
  }));
  const res = json({ at: new Date().toISOString(), rows }, 200, { "cache-control": bad ? "no-store" : `public, max-age=${CACHE_SEC}` });
  if (!bad) waitUntil(cache.put(key, res.clone()));
  return res;
}
