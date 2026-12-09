"""네이버 API 연결 모듈 (표준 라이브러리만 사용).

- 검색광고 API  : 월간 검색량 + 연관 키워드  (/keywordstool)
- 검색 API(블로그): 블로그 문서 수 (NAVER API HUB, 응답의 total)

필요한 환경변수 (.env 파일에 넣으면 자동으로 읽음):
  NAVER_AD_API_KEY      검색광고 '액세스라이선스'
  NAVER_AD_SECRET_KEY   검색광고 '비밀키'
  NAVER_AD_CUSTOMER_ID  검색광고 'CUSTOMER_ID'
  NAVER_CLIENT_ID       NAVER API HUB 'Client ID'
  NAVER_CLIENT_SECRET   NAVER API HUB 'Client Secret'
"""
import base64
import hashlib
import hmac
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

AD_BASE = "https://api.searchad.naver.com"
# 2026-07-31부터 검색 API 신규 발급이 NAVER API HUB(네이버클라우드)로 옮겨짐.
# 다른 주소가 필요하면 환경변수 NAVER_BLOG_URL 로 바꿀 수 있음.
BLOG_URL = os.environ.get("NAVER_BLOG_URL", "https://naverapihub.apigw.ntruss.com/search/v1/blog")
REQUIRED = ["NAVER_AD_API_KEY", "NAVER_AD_SECRET_KEY", "NAVER_AD_CUSTOMER_ID",
            "NAVER_CLIENT_ID", "NAVER_CLIENT_SECRET"]


def load_env(path=None):
    """같은 폴더의 .env 를 읽어 환경변수로 넣는다 (이미 있는 값은 유지)."""
    path = Path(path or Path(__file__).with_name(".env"))
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    missing = [k for k in REQUIRED if not os.environ.get(k)]
    if missing:
        raise SystemExit("빠진 키가 있어요: " + ", ".join(missing))


def _get(url, headers, retries=3):
    for attempt in range(retries):
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "ignore")[:300]
            if e.code == 429 and attempt < retries - 1:  # 호출 한도 → 잠깐 쉬고 재시도
                time.sleep(2 * (attempt + 1))
                continue
            raise RuntimeError(f"HTTP {e.code}: {body}") from None


def _to_int(v):
    # 검색량이 아주 적으면 "< 10" 문자열로 옴 → 5로 취급
    if isinstance(v, (int, float)):
        return int(v)
    return 5 if "<" in str(v) else int(str(v).replace(",", "") or 0)


def keyword_stats(hint_keywords):
    """시드 키워드(최대 5개)로 연관 키워드와 월간 검색량을 받아온다."""
    uri = "/keywordstool"
    ts = str(int(time.time() * 1000))
    msg = f"{ts}.GET.{uri}"
    sig = base64.b64encode(hmac.new(os.environ["NAVER_AD_SECRET_KEY"].encode(),
                                    msg.encode(), hashlib.sha256).digest()).decode()
    headers = {
        "X-Timestamp": ts,
        "X-API-KEY": os.environ["NAVER_AD_API_KEY"],
        "X-Customer": os.environ["NAVER_AD_CUSTOMER_ID"],
        "X-Signature": sig,
    }
    # 검색광고 API는 키워드 안의 공백을 허용하지 않음
    hints = ",".join(k.replace(" ", "") for k in hint_keywords[:5])
    q = urllib.parse.urlencode({"hintKeywords": hints, "showDetail": 1})
    data = _get(f"{AD_BASE}{uri}?{q}", headers)
    out = []
    for row in data.get("keywordList", []):
        pc, mo = _to_int(row.get("monthlyPcQcCnt", 0)), _to_int(row.get("monthlyMobileQcCnt", 0))
        out.append({
            "keyword": row["relKeyword"],
            "pc": pc,
            "mobile": mo,
            "total_search": pc + mo,
            "competition": row.get("compIdx"),  # 광고 경쟁도: 낮음/중간/높음
        })
    return out


def blog_doc_count(keyword):
    """네이버 블로그 검색 결과 총 문서 수."""
    headers = {
        # NAVER API HUB 헤더
        "X-NCP-APIGW-API-KEY-ID": os.environ["NAVER_CLIENT_ID"],
        "X-NCP-APIGW-API-KEY": os.environ["NAVER_CLIENT_SECRET"],
    }
    q = urllib.parse.urlencode({"query": keyword, "display": 1})
    return int(_get(f"{BLOG_URL}?{q}", headers).get("total", 0))
