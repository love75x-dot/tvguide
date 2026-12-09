# 💎 황금 키워드

키워드 탭 맨 위 "황금 키워드"의 데이터를 만드는 곳이에요.
네이버 **검색량 ÷ 블로그 글 수**(황금 지수)로 16개 분야에서 검색은 많고 글은 적은 키워드를 골라요.

- 매일 한국 시간 오전 6시에 `.github/workflows/golden.yml`이 실행돼요 → `data/golden.json` 갱신
- 분야·시작 키워드: `seeds.json` / 분야 분류 사전: `topics.json`
- 지금 바로 갱신: Actions → "황금 키워드 갱신" → Run workflow
- 쓰는 키: 기존 Secrets `NAVER_AD_API_KEY`, `NAVER_AD_SECRET`, `NAVER_AD_CUSTOMER_ID`, `NAVER_HUB_ID`, `NAVER_HUB_SECRET` (새로 등록할 것 없음)
- 하루 조회량: 검색광고 약 40회 + 블로그 검색 약 2,400회
