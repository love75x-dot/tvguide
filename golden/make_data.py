"""황금 키워드 결과 → 사이트용 data/golden.json (키워드 탭 맨 위 '황금 키워드'에서 읽음)"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
src = Path(sys.argv[1]) if len(sys.argv) > 1 else sorted((HERE / "data").glob("20??-??-??.json"))[-1]
rows = sorted(json.loads(src.read_text(encoding="utf-8")), key=lambda x: -x["score"])
cats = [c for c in json.loads((HERE / "seeds.json").read_text(encoding="utf-8"))
        if any(r["category"] == c for r in rows)]
G = {"💎 황금": "g", "🥇 우수": "a", "🥈 보통": "b", "레드오션": "r"}
out = {"date": src.stem, "cats": cats,
       "cols": ["c", "k", "g", "s", "x", "q", "d"],  # 분야번호, 키워드, 등급, 점수, 황금지수, 월검색량, 블로그글수
       "rows": [[cats.index(r["category"]), r["keyword"], G.get(r["grade"], "b"), r["score"], r["ratio"],
                 r["total_search"], r["blog_docs"]] for r in rows]}
dst = HERE.parent / "data" / "golden.json"
dst.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print(f"{src.stem}: {len(rows)}개 -> data/golden.json")
