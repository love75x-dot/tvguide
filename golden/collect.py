"""시드 키워드 → 연관 키워드 + 검색량 → 분야 분류 → 블로그 문서 수 → 황금 점수.

사용법:
  python collect.py            # 전체 실행 (매일 아침 돌릴 것)
  python collect.py --test     # 분야당 10개만 블로그 수 조회 (연결 확인용)

결과: data/YYYY-MM-DD.json , data/YYYY-MM-DD.csv  (점수 높은 순)
"""
import csv
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import naver_api
import score

HERE = Path(__file__).parent
MIN_SEARCH = 1000         # 월간 검색량 하한 (너무 적으면 글 써도 유입이 적음)
MAX_SEARCH = 100000       # 상한 (이보다 크면 대형 키워드라 블로그로 상위 노출이 어려움)
MAX_PER_CATEGORY = 150    # 분야당 블로그 수 조회 개수 (16분야 × 150 = 하루 약 2,400회, 한 달 약 7.4만 회. NAVER API HUB 검색 한도는 월 77.5만 회)


def main(test=False):
    naver_api.load_env()
    seeds = json.loads((HERE / "seeds.json").read_text(encoding="utf-8"))
    kst_today = datetime.now(timezone(timedelta(hours=9))).strftime("%Y-%m-%d")

    # 1) 연관 키워드 + 검색량 모으기, 분야 다시 분류
    pool, dropped = {}, 0
    for category, words in seeds.items():
        for i in range(0, len(words), 5):
            for item in naver_api.keyword_stats(words[i:i + 5]):
                kw = item["keyword"]
                if kw in pool:
                    continue
                cat = score.classify(kw, found_in=category)
                if cat is None:
                    dropped += 1
                    continue
                item["category"] = cat
                pool[kw] = item
            time.sleep(0.3)
    print(f"연관 키워드 {len(pool) + dropped}개 중 분야와 상관없는 {dropped}개 제외")

    # 2) 분야별 후보 고르고 블로그 문서 수 조회
    rows = []
    for category in seeds:
        cands = sorted((v for v in pool.values()
                        if v["category"] == category and MIN_SEARCH <= v["total_search"] <= MAX_SEARCH),
                       key=lambda x: -x["total_search"])
        cands = cands[:10] if test else cands[:MAX_PER_CATEGORY]

        def fetch(item):
            try:
                item["blog_docs"] = naver_api.blog_doc_count(item["keyword"])
            except RuntimeError as e:
                print(f"  ! {item['keyword']} 조회 실패: {e}", flush=True)
                return None
            item.update(score.golden(item["total_search"], item["blog_docs"]))
            return item

        with ThreadPoolExecutor(max_workers=8) as ex:  # API 한도(초당 50회) 안에서 동시 조회
            rows += [r for r in ex.map(fetch, cands) if r]
        print(f"[{category}] 후보 {len(cands)}개 점수 계산 완료", flush=True)

    rows.sort(key=lambda x: -x["score"])
    out = HERE / "data"
    out.mkdir(exist_ok=True)
    (out / f"{kst_today}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    cols = ["category", "keyword", "grade", "score", "ratio", "total_search", "blog_docs",
            "pc", "mobile", "competition"]
    with open(out / f"{kst_today}.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"저장 완료: data/{kst_today}.csv ({len(rows)}개 키워드)")


if __name__ == "__main__":
    main(test="--test" in sys.argv)
