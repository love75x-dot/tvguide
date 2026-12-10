"""롱테일 키워드: 검색량은 적지만 조건·상황이 구체적이라 검색 의도가 분명한 긴 검색어.

만드는 법 (시작 키워드 하나마다)
  1) 네이버 자동완성: '시작 키워드' + '시작 키워드 추천/방법/준비물…' 에서 나온 긴 검색어
  2) 검색광고 연관 키워드 중 시작 키워드를 포함하고 더 긴 것
  3) 한 달 검색량이 MIN_Q~MAX_Q 사이인 것만 남기고 블로그 글 수 조회 → 점수

시작 키워드
  - 월별(계절별): longtail_seeds.json 의 months (이번 달 + 다음 두 달을 매일 새로 고침)
  - 상시: seeds.json (황금 키워드와 같은 16개 분야 시작 키워드, 사흘에 한 번씩 돌아가며)
  - 아직 결과가 없는 시작 키워드는 그날 바로 처리

검색량이 10회 미만으로 잡히는 자동완성 검색어(철이 아닌 달의 주제 등)는 "검색 적음"으로 두고 글 수로만 점수

결과: ../data/longtail.json (키워드 탭 '롱테일 키워드'에서 읽음)

사용법:
  python longtail.py           # 매일 실행분
  python longtail.py --all     # 전부 새로 (처음 한 번)
"""
import json
import math
import re
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import naver_api
import score

HERE = Path(__file__).parent
DST = HERE.parent / "data" / "longtail.json"
MIN_Q, MAX_Q = 10, 5000      # 롱테일로 보는 한 달 검색량 범위
MIN_LEN = 6                  # 공백 빼고 최소 글자 수
PER_SEED = 12                # 시작 키워드 하나당 남길 개수
BUDGET_MIN = 35              # 한 번 실행에 쓰는 최대 시간(분). 넘으면 저장하고 다음 날 이어서
AC_SUFFIX = ["추천", "방법", "준비물", "비용", "후기", "주의사항"]
INTENT = [  # 검색 의도 꼬리표: (표시 이름, 들어 있으면 그 의도로 보는 단어)
    ("방법", ["방법", "하는법", "만드는법", "만들기", "순서", "레시피", "신청", "계산"]),
    ("추천", ["추천", "비교", "순위", "베스트", "best", "종류", "고르는"]),
    ("비용", ["가격", "비용", "요금", "시세", "할인", "가성비", "무료", "얼마"]),
    ("후기", ["후기", "리뷰", "내돈내산", "솔직"]),
    ("준비", ["준비물", "준비", "체크리스트", "필수템", "꿀팁", "팁"]),
    ("일정", ["일정", "날짜", "기간", "시간", "언제", "마감", "개장", "개화", "축제"]),
    ("장소", ["코스", "명소", "가볼만한곳", "근교", "근처", "맛집", "카페", "숙소", "펜션"]),
    ("주의", ["주의사항", "주의", "부작용", "증상", "원인", "대처", "응급", "금지"]),
    ("대상", ["아이랑", "아이와", "아기", "유아", "초등", "중학생", "고등학생", "부모님", "여자", "남자", "20대", "30대", "40대", "50대", "직장인", "자취", "1인", "커플", "가족", "혼자"]),
]
NOISE = ["꿈", "영어로", "제작업체", "도매", "구인", "채용"]   # 글감으로 쓰기 어려운 검색어
norm = lambda s: re.sub(r"\s+", "", str(s)).upper()


def intent_of(k):
    low = norm(k).lower()
    for name, words in INTENT:
        if any(w.lower() in low for w in words):
            return name
    return ""


def autocomplete(q):
    """네이버 검색창 자동완성 (공식 API 아님 → 막히면 빈 목록)."""
    params = {"q": q, "con": "1", "frm": "nv", "ans": "2", "r_format": "json", "r_enc": "UTF-8",
              "r_unicode": "0", "t_koreng": "1", "run": "2", "rev": "4", "q_enc": "UTF-8", "st": "100"}
    req = urllib.request.Request("https://ac.search.naver.com/nx/ac?" + urllib.parse.urlencode(params), headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
        "Referer": "https://www.naver.com/", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            j = json.loads(r.read().decode("utf-8"))
    except Exception:
        return []
    out = []
    for group in j.get("items", []):
        for it in group or []:
            k = it[0][0] if isinstance(it, list) and it and isinstance(it[0], list) else (it[0] if isinstance(it, list) and it else it)
            if isinstance(k, str) and k.strip() and k.strip() not in out:
                out.append(k.strip())
    return out


def ad_stats(words):
    """검색광고 API로 검색량 (5개씩). {정규화 키워드: item}"""
    out = {}
    for i in range(0, len(words), 5):
        try:
            for it in naver_api.keyword_stats(words[i:i + 5]):
                out.setdefault(norm(it["keyword"]), it)
        except RuntimeError as e:
            print(f"  ! 검색량 조회 실패 {words[i:i + 5]}: {e}", flush=True)
        time.sleep(0.25)
    return out


def lt_score(q, d, intent, k=""):
    """쓰기 좋은 정도(0~100): 글 대비 검색(40) + 검색량(30) + 의도가 분명함(15) + 구체적임(15)
    (블로그 글 수는 단어가 다 들어간 글을 모두 세서 크게 나오므로, 지수가 낮아도 빼지 않고 순서만 뒤로)"""
    clip = lambda x: max(0.0, min(1.0, x))
    ratio = q / max(d, 1)
    s = 40 * clip((math.log10(max(ratio, 1e-9)) + 2.5) / 2.5)   # 지수 0.003→0, 1 이상→40
    s += 30 * clip(math.log10(max(q, 1) / MIN_Q) / math.log10(MAX_Q / MIN_Q))
    s += 15 if intent else 0
    s += 15 * clip((len(norm(k)) - 5) / 6)                       # 6글자→2.5, 11글자 이상→15
    return round(ratio, 3), round(s, 1)


def lt_score_quiet(d, intent):
    """검색량이 10회 미만(또는 지금은 철이 아니라 적게 잡힘)인 자동완성 검색어: 글이 적을수록 점수(최대 40) + 의도(15)"""
    s = 40 * max(0.0, min(1.0, (4 - math.log10(max(d, 1))) / 3))   # 글 10개→40, 1만 개 이상→0
    return round(s + (15 if intent else 0), 1)


def process(seed, cat):
    """시작 키워드 하나 → 롱테일 키워드 목록 [[키워드, 검색량, 글수, 지수, 점수, 의도], ...]"""
    base = norm(seed)
    # 1) 자동완성 후보 (띄어쓰기가 살아 있는 모양 그대로)
    cands, from_ac = {}, set()
    with ThreadPoolExecutor(max_workers=4) as ex:
        for lst in ex.map(autocomplete, [seed] + [f"{seed} {s}" for s in AC_SUFFIX]):
            for k in lst:
                n = norm(k)
                if base in n and len(n) >= max(MIN_LEN, len(base) + 2):
                    cands.setdefault(n, k)
                    from_ac.add(n)
    # 2) 검색광고 연관 키워드 (시작 키워드를 포함하고 더 긴 것)
    stats = ad_stats([seed])
    for n, it in stats.items():
        if base in n and len(n) >= max(MIN_LEN, len(base) + 2):
            cands.setdefault(n, it["keyword"])
    # 3) 검색량 모르는 자동완성 후보는 따로 조회 (많으면 앞쪽 30개까지)
    need = [k for n, k in cands.items() if n not in stats][:30]
    stats.update(ad_stats(need))
    excl = score.EXCLUDE + NOISE
    pool, quiet = [], []
    for n, k in cands.items():
        it = stats.get(n)
        if any(x in n for x in excl) or (it and it["total_search"] > MAX_Q):
            continue
        if it and it["total_search"] >= MIN_Q:
            pool.append((k, it["total_search"]))
        elif n in from_ac:   # 자동완성에 뜨는데 검색량이 잡히지 않음 → 철 지난 주제이거나 아주 구체적인 검색어
            quiet.append((k, 0))
    if DEBUG:
        vols = sorted(((stats[n]["total_search"] if n in stats else None), k) for n, k in cands.items() if n in stats)
        print(f"[{seed}] 후보 {len(cands)} (자동완성 {len(from_ac)}) 검색량 있음 {len(vols)} 범위안 {len(pool)} 적음 {len(quiet)}", flush=True)
        print("   자동완성:", [cands[n] for n in list(from_ac)[:12]], flush=True)
        print("   검색량:", vols[:6], vols[-6:], flush=True)
    pool.sort(key=lambda x: -x[1])   # 검색량 많은 순으로 글 수 조회
    pool = pool[:PER_SEED * 2]
    if DEBUG:
        print("   글수조회 대상:", len(pool), "+ 적음", len(quiet), flush=True)
    pool += quiet[:max(PER_SEED, PER_SEED * 2 - len(pool))]

    def docs(p):
        try:
            return p, naver_api.blog_doc_count(p[0])
        except RuntimeError:
            return p, None
    rows = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        for (k, q), d in ex.map(docs, pool):
            if d is None:
                continue
            it = intent_of(norm(k).replace(base, "", 1))
            if q == 0:
                if d > 30000:   # 글이 너무 많으면 뺌
                    continue
                x, s = 0, lt_score_quiet(d, it)
            else:
                x, s = lt_score(q, d, it, k)
            rows.append([k, q, d, x, s, it])
    if DEBUG:
        print("   결과:", [(r[0], r[1], r[2]) for r in rows][:12], flush=True)
    rows.sort(key=lambda r: -r[4])
    return rows[:PER_SEED]


def main(do_all=False):
    naver_api.load_env()
    now = datetime.now(timezone(timedelta(hours=9)))
    today = now.strftime("%Y-%m-%d")
    cats = list(json.loads((HERE / "seeds.json").read_text(encoding="utf-8")))
    months = json.loads((HERE / "longtail_seeds.json").read_text(encoding="utf-8"))["months"]
    ever = json.loads((HERE / "seeds.json").read_text(encoding="utf-8"))

    # 시작 키워드 전체 목록: (구분, 분야, 키워드)   구분 = "1"~"12"(월) 또는 "e"(상시)
    allseeds = [(m, c, s) for m, byc in months.items() for c, ss in byc.items() for s in ss]
    allseeds += [("e", c, s) for c, ss in ever.items() for s in ss]
    old = {}
    if DST.exists():
        try:
            prev = json.loads(DST.read_text(encoding="utf-8"))
            for g in prev.get("seeds", []):
                old[(g["t"], prev["cats"][g["c"]], g["s"])] = g
        except Exception:
            old = {}

    soon = {str((now.month - 1 + i) % 12 + 1) for i in range(3)}     # 이번 달 + 다음 두 달
    turn = now.timetuple().tm_yday % 3
    todo = [x for x in allseeds if do_all or x not in old or x[0] in soon
            or (x[0] == "e" and ever[x[1]].index(x[2]) % 3 == turn)]
    print(f"시작 키워드 {len(allseeds)}개 중 오늘 {len(todo)}개 처리", flush=True)

    todo.sort(key=lambda x: (x[0] not in soon, x in old, x[0] == "e"))   # 다가오는 달 → 처음 보는 것 → 나머지
    fresh, t0 = {}, time.time()
    for i, (t, c, s) in enumerate(todo, 1):
        if time.time() - t0 > BUDGET_MIN * 60:   # 시간이 모자라면 여기까지 저장하고 다음 실행에서 이어서
            print(f"  시간 제한으로 {i - 1}/{len(todo)}개까지만 처리", flush=True)
            break
        try:
            rows = process(s, c)
        except Exception as e:  # 하나 실패해도 나머지는 계속
            print(f"  ! {s}: {e}", flush=True)
            continue
        fresh[(t, c, s)] = {"u": today, "rows": rows}
        if i % 20 == 0:
            print(f"  {i}/{len(todo)} 처리 ({(time.time() - t0) / 60:.0f}분)", flush=True)
            save(today, cats, allseeds, fresh, old)
    save(today, cats, allseeds, fresh, old)


def save(today, cats, allseeds, fresh, old):
    out_seeds = []
    for key in allseeds:
        g = fresh.get(key) or old.get(key)
        if not g or not g["rows"]:
            continue
        out_seeds.append({"t": key[0], "c": cats.index(key[1]), "s": key[2], "u": g["u"], "rows": g["rows"]})
    out = {"date": today, "cats": cats,
           "cols": ["k", "q", "d", "x", "s", "i"],   # 키워드, 월검색량, 블로그글수, 지수, 점수, 검색의도
           "seeds": out_seeds}
    DST.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    n = sum(len(g["rows"]) for g in out_seeds)
    print(f"저장 완료: data/longtail.json (시작 키워드 {len(out_seeds)}개, 롱테일 {n}개)")


DEBUG = "--debug" in sys.argv

if __name__ == "__main__":
    if DEBUG:   # 몇 개만 자세히 보기 (저장 안 함)
        naver_api.load_env()
        for sd, c in [("벚꽃 축제", "여행"), ("김장", "리빙/푸드"), ("크리스마스 선물", "육아·결혼"), ("적금", "재테크"), ("겨울 캠핑", "여행")]:
            process(sd, c)
    else:
        main(do_all="--all" in sys.argv)
