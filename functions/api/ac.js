// 네이버 자동완성만 따로 보기 (키 필요 없음)  →  /api/ac?q=키워드
import { suggestions } from "./kw.js";

export async function onRequestGet({ request }) {
  const q = (new URL(request.url).searchParams.get("q") || "").replace(/\s+/g, " ").trim().slice(0, 40);
  const head = { "content-type": "application/json; charset=utf-8" };
  if (!q) return new Response(JSON.stringify({ error: "키워드를 입력해 주세요." }), { status: 400, headers: head });
  const s = await suggestions(q);
  return new Response(JSON.stringify({ q, ...s }), { headers: { ...head, "cache-control": s.ok ? "public, max-age=3600" : "no-store" } });
}
