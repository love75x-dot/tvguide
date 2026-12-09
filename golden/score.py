"""2단계: 분야 분류(상관없는 키워드 거르기) + 황금 점수 계산.

황금 지수 = 월간 검색량 ÷ 블로그 문서 수
  → 1보다 크면 '글 1개당 검색이 1회 이상' = 경쟁보다 수요가 많은 키워드

점수(0~100) = 황금 지수 점수(최대 70) + 검색량 점수(최대 30)
  - 황금 지수 점수: 지수 1.0 이상이면 만점, 로그 스케일로 0.01까지 내려감
  - 검색량 점수   : 1,000회 이하 0점 ~ 50,000회 이상 만점 (로그 스케일)

등급: 💎 황금(지수 ≥ 1) / 🥇 우수(≥ 0.3) / 🥈 보통(≥ 0.1) / 레드오션(< 0.1)
"""
import json
import math
from pathlib import Path

HERE = Path(__file__).parent
_topics = json.loads((HERE / "topics.json").read_text(encoding="utf-8"))
EXCLUDE = [w.upper() for w in _topics["exclude"]]
CATS = {c: [w.upper() for w in v["include"]] for c, v in _topics["categories"].items()}


def classify(keyword, found_in=None):
    """키워드가 어느 분야인지. 상관없으면 None.
    가장 긴 주제어가 들어 있는 분야로 정하고, 같으면 처음 찾은 분야를 우선."""
    k = keyword.upper().replace(" ", "")
    if any(x in k for x in EXCLUDE):
        return None
    best, best_len = None, 0
    for cat, words in CATS.items():
        m = max((len(w) for w in words if w in k), default=0)
        if m > best_len or (m == best_len and m and cat == found_in):
            best, best_len = cat, m
    return best


def _clip(x):
    return max(0.0, min(1.0, x))


def golden(search, docs):
    ratio = search / max(docs, 1)
    ratio_pt = 70 * _clip((math.log10(max(ratio, 1e-9)) + 2) / 2)          # 0.01→0, 1→70
    search_pt = 30 * _clip((math.log10(max(search, 1)) - 3) / math.log10(50))  # 1천→0, 5만→30
    if ratio >= 1:
        grade = "💎 황금"
    elif ratio >= 0.3:
        grade = "🥇 우수"
    elif ratio >= 0.1:
        grade = "🥈 보통"
    else:
        grade = "레드오션"
    return {"ratio": round(ratio, 3), "score": round(ratio_pt + search_pt, 1), "grade": grade}
