// 네이버 자동완성 수집 (키 필요 없음)
//   /api/ac?q=키워드          → 검색창에 치면 뜨는 추천어 (기본)
//   /api/ac?q=키워드&deep=1   → 더 깊게 캐기: 1차 추천어 + 추천어의 추천어(2차) + 「키워드 ㄱ~ㅎ」
// Cloudflare 무료 요금제는 요청 1번에 바깥 호출 50번까지라, 여기서는 자동완성만 모으고(최대 25번)
// 검색량은 화면에서 /api/vol 로 나눠서 받음.
import { suggestions, autocomplete } from "./kw.js";

const JAMO = ["ㄱ", "ㄴ", "ㄷ", "ㄹ", "ㅁ", "ㅂ", "ㅅ", "ㅇ", "ㅈ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ"];
const LEVEL2 = 10;   // 2차로 다시 캐 볼 1차 추천어 개수
const norm = s => String(s).replace(/\s+/g, "").toUpperCase();
const safe = p => p.catch(() => null);

export async function deepSuggestions(q) {
  const base = norm(q);
  const [first, ...jamo] = await Promise.all([q, ...JAMO.map(j => `${q} ${j}`)].map(x => safe(autocomplete(x))));
  const out = [], seen = new Set([base]);
  const add = (k, from) => { const n = norm(k); if (!seen.has(n)) { seen.add(n); out.push({ k, from }); } };
  (first || []).forEach(k => add(k, "1차"));
  jamo.forEach((list, i) => (list || []).forEach(k => add(k, JAMO[i])));
  const lv1 = (first || []).filter(k => norm(k) !== base).slice(0, LEVEL2);
  const second = await Promise.all(lv1.map(k => safe(autocomplete(k))));
  second.forEach((list, i) => (list || []).forEach(k => add(k, "2차")));
  const ok = first !== null || jamo.some(x => x !== null) || second.some(x => x !== null);
  // 원래 키워드 글자가 하나도 안 들어간 추천어(엉뚱한 것)는 뒤로
  const has = x => norm(x.k).includes(base) ? 0 : 1;
  return { ok, items: out.map((x, i) => [x, i]).sort((a, b) => has(a[0]) - has(b[0]) || a[1] - b[1]).map(x => x[0]) };
}

export async function onRequestGet({ request, waitUntil }) {
  const u = new URL(request.url);
  const q = (u.searchParams.get("q") || "").replace(/\s+/g, " ").trim().slice(0, 40);
  const deep = u.searchParams.get("deep") === "1";
  const head = { "content-type": "application/json; charset=utf-8" };
  if (!q) return new Response(JSON.stringify({ error: "키워드를 입력해 주세요." }), { status: 400, headers: head });
  const cache = caches.default;
  const key = new Request(`${u.origin}/api/ac?v=2&deep=${deep ? 1 : 0}&q=${encodeURIComponent(q.toLowerCase())}`);
  const hit = await cache.match(key);
  if (hit) return hit;
  const s = deep ? await deepSuggestions(q) : await suggestions(q);
  const res = new Response(JSON.stringify({ q, ...s }), { headers: { ...head, "cache-control": s.ok ? "public, max-age=3600" : "no-store" } });
  if (s.ok) waitUntil(cache.put(key, res.clone()));
  return res;
}
