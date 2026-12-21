"""
카테고리별 '글감 정리' 텍스트 만들기 (매시간)
  화면의 버튼·메뉴 없이 글감만 깔끔하게 → Claude 프로젝트에 붙여넣거나 주소로 읽히기 좋게
결과: export/<카테고리>.md , export/all.md
"""
import datetime as dt
import glob
import json

import trends as T

OUT = T.ROOT / "export"


def j(p, d=None):
    try:
        return json.loads((T.ROOT / p).read_text(encoding="utf-8"))
    except Exception:
        return d


def recent(dirname, hours=24, n=30):
    idx = j(f"data/{dirname}/index.json", []) or []
    arts = []
    for x in idx[:2]:
        arts += (j(f"data/{dirname}/{x['date']}.json", {}) or {}).get("articles", [])
    cut = (T.NOW - dt.timedelta(hours=hours)).isoformat()
    seen, out = set(), []
    for a in sorted(arts, key=lambda a: a["t"], reverse=True):
        if a["t"] < cut or a["title"] in seen:
            continue
        seen.add(a["title"])
        out.append(a)
    return out[:n]


def arts_md(arts):
    return "\n".join(f"- {a['title']} ({a.get('by', '')}) {a['link']}" for a in arts)


def issues_md(lst, title="지금 이슈"):
    if not lst:
        return ""
    lines = [f"## {title}"]
    for i, x in enumerate(lst, 1):
        lines.append(f"{i}. **{x['name']}** (언론사 {x['count']}곳)")
        for a in x["items"][:3]:
            lines.append(f"   - {a['title']} {a['link']}")
    return "\n".join(lines)


def topics_md(d, title):
    t = (j(f"data/{d}/topics.json", {}) or {}).get("topics", [])[:15]
    if not t:
        return ""
    lines = [f"## {title}"]
    for x in t:
        ang = f" · 많이 다룬 방향: {', '.join(x['angles'])}" if x.get("angles") else ""
        lines.append(f"- **{x['name']}** ({x['kind']}, 기사 {x['count']}건){ang}")
    return "\n".join(lines)


def benefit_md():
    """건강 · 효능 글감: 이달 제철 식품을 효능과 묶어서 (config/benefits.json)"""
    bf = j("config/benefits.json", {}) or {}
    m = T.NOW.month

    def ins(it):
        if not it.get("season"):
            return False
        a, b = it["season"]
        return a <= m <= b if a <= b else (m >= a or m <= b)
    kw = {n["name"]: n["kw"] for n in bf.get("needs", [])}
    items = [it for it in bf.get("items", []) if ins(it)]
    if not items:
        return ""
    lines = [f"## {m}월 제철 효능 글감 (○○의 효능 · ○○에 좋은 음식)"]
    for it in items:
        lines.append(f"- **{it['name']}의 효능** ({it['kind']}) · 연관 효능: {', '.join(it['good'])} · 예) {kw.get(it['good'][0], it['good'][0])}에 좋은 {it['name']}")
    return "\n".join(lines)


def page(title, *parts):
    head = f"# 오늘의 글감 · {title}\n갱신: {T.NOW:%Y-%m-%d %H:%M} (한국 시간)\n"
    return head + "\n\n".join(p for p in parts if p) + "\n"


def build():
    OUT.mkdir(exist_ok=True)
    pages = {}
    # 경제·비즈니스
    due = [a for x in (j("data/econ/index.json", []) or [])[:3] for a in (j(f"data/econ/{x['date']}.json", {}) or {}).get("articles", [])
           if a.get("end") and a["end"] >= str(T.TODAY)]
    due_md = "## 신청 마감 임박\n" + "\n".join(f"- {a['title']} (마감 {a['end']}) {a['link']}" for a in sorted(due, key=lambda a: a["end"])[:10]) if due else ""
    pages["econ"] = page("경제·비즈니스", issues_md((j("data/econ/issues.json", {}) or {}).get("all")), due_md,
                         "## 최근 24시간 소식\n" + arts_md(recent("econ")))
    # 카테크
    ci = j("data/cars/issues.json", {}) or {}
    cs = j("data/cars/summary.json", {}) or {}
    hot = "## 지금 화제인 차\n" + "\n".join(f"- **{h['name']}** 기사 {h['count']}건" + (f" · {', '.join(h['why'])}" if h.get("why") else "") for h in cs.get("hot", [])[:8]) if cs.get("hot") else ""
    cal = "## 출시 달력\n" + "\n".join(f"- {c['name']}: {c['status']} {c.get('date') or ''} — {c['title']}" for c in cs.get("calendar", [])[:8]) if cs.get("calendar") else ""
    pages["cartech"] = page("카테크", issues_md(ci.get("car"), "지금 자동차 이슈"), hot, cal, issues_md(ci.get("moto"), "지금 오토바이 이슈"),
                            issues_md((j("data/it/issues.json", {}) or {}).get("all"), "지금 IT 이슈"),
                            "## 최근 자동차·오토바이 소식\n" + arts_md(recent("cars", n=20)), "## 최근 IT 소식\n" + arts_md(recent("it", n=20)))
    # 리빙·푸드
    sh = j(sorted(glob.glob(str(T.DATA / "shopping" / "2*.json")))[-1].replace(str(T.ROOT) + "/", ""), {}) if glob.glob(str(T.DATA / "shopping" / "2*.json")) else {}
    kws = [dict(k, cat=g["name"]) for g in (sh or {}).get("groups", []) for k in g["keywords"]]
    good = sorted([k for k in kws if (k.get("d1") or 0) > 0], key=lambda k: -(k["d1"] * (k["pop"] ** .5)))[:10]
    shop_md = "## 지금 후기 쓰기 좋은 상품 (어제 클릭 상승)\n" + "\n".join(
        f"- **{k['keyword']}** ({k['cat']}) 클릭 ▲{k['d1']}% · 블로그 후기 {k.get('blog') or '-'}" for k in good) if good else ""
    rc = j("data/recipes.json", {}) or {}
    dish = "## 지금 뜨는 요리\n" + "\n".join(f"- **{d['name']}**" + (f" ({', '.join(d['shows'])})" if d.get("shows") else "") for d in rc.get("dishes", [])[:12]) if rc.get("dishes") else ""
    m = j("data/marts.json", {}) or {}
    mart = []
    for k, nm in (("daiso", "다이소"), ("traders", "트레이더스"), ("costco", "코스트코")):
        it = (m.get(k) or {}).get("items") or []
        if len(it) >= 3:
            mart.append(f"- {nm} 많이 언급된 품목: {', '.join(x['name'] for x in it)}")
    deals = (m.get("deals") or {}).get("events", [])
    if deals:
        mart.append("- 할인행사: " + ", ".join(f"{e['name']}" + (f"(~{e['end']})" if e.get("end") else "") for e in deals))
    pages["living"] = page("리빙·푸드", topics_md("living", "지금 뜨는 살림 소재"), shop_md,
                           ("## 대형마트소식\n" + "\n".join(mart)) if mart else "",
                           "## 최근 리빙 소식\n" + arts_md(recent("living", n=20)))
    pages["recipe"] = page("요리레시피", dish, "## 최근 방송·유튜브 레시피 기사\n" + arts_md([a for a in rc.get("articles", [])][:30]))
    # 건강
    pages["health"] = page("건강", topics_md("health", "지금 뜨는 건강 소재 (○○의 효능·부작용·에 좋은)"), benefit_md(),
                           "## 최근 24시간 건강 소식\n" + arts_md(recent("health")))
    # 스포츠
    pages["sports"] = page("스포츠", topics_md("sportsnews", "지금 화제인 선수·팀"),
                           issues_md((j("data/sportsnews/issues.json", {}) or {}).get("all"), "지금 스포츠 이슈"),
                           "## 최근 24시간 스포츠 소식\n" + arts_md(recent("sportsnews")))
    # 연예·방송
    ent = j(f"data/trends/ent_{T.TODAY}.json", {}) or {}
    stories = [c for c in ent.get("clusters", []) if c.get("inrank")] or ent.get("clusters", [])
    ent_md = "## 연예 실시간 (네이트 랭킹에 지금 올라 있는 이야기)\n" + "\n".join(
        f"- {c['title']} (기사 {c.get('count', 1)}건) {c['links'][0] if c.get('links') else ''}" for c in stories[:20]) if stories else ""
    nw = j("data/news.json", {}) or {}
    pages["star"] = page("연예·방송", ent_md, "## 최근 연예 기사\n" + arts_md([
        {"title": a["title"], "link": a.get("link", ""), "by": a.get("source", "")} for a in (nw.get("articles") or [])[:30]]))
    for k, v in pages.items():
        (OUT / f"{k}.md").write_text(v, encoding="utf-8")
    (OUT / "all.md").write_text("\n\n---\n\n".join(pages.values()), encoding="utf-8")
    print(f"[OK] 글감 정리: {', '.join(pages)}")
