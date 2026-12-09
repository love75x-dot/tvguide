# 💎 황금 키워드

키워드 탭 맨 위 "황금 키워드"의 데이터를 만드는 곳이에요.
네이버 **검색량 ÷ 블로그 글 수**(황금 지수)로 16개 분야에서 검색은 많고 글은 적은 키워드를 골라요.

- 매일 한국 시간 오전 6시에 `.github/workflows/golden.yml`이 실행돼요 → `data/golden.json` 갱신
- 분야·시작 키워드: `seeds.json` / 분야 분류 사전: `topics.json`
- 지금 바로 갱신: Actions → "황금 키워드 갱신" → Run workflow
- 쓰는 키: 기존 Secrets `NAVER_AD_API_KEY`, `NAVER_AD_SECRET`, `NAVER_AD_CUSTOMER_ID`, `NAVER_HUB_ID`, `NAVER_HUB_SECRET` (새로 등록할 것 없음)
- 하루 조회량: 검색광고 약 40회 + 블로그 검색 약 2,400회

# 🎯 롱테일 키워드

키워드 탭 '롱테일 키워드'의 데이터를 만드는 곳이에요. 검색량은 적지만(한 달 30~5,000회) 조건·상황이 구체적인 긴 검색어를 모아요.

- 시작 키워드: 월별(계절별) = `longtail_seeds.json`, 상시 = `seeds.json`
- 시작 키워드마다 네이버 자동완성(+추천·방법·준비물·비용·후기·주의사항)과 검색광고 연관 키워드에서 더 긴 검색어를 모으고,
  검색량·블로그 글 수로 점수를 매겨 12개씩 남겨요. 검색 의도(방법·추천·비용·후기·준비·일정·장소·주의·대상)도 붙여요.
- 매일 한국 시간 오전 6시 30분 `.github/workflows/longtail.yml` → `data/longtail.json`
  (이번 달 + 다음 두 달, 상시는 사흘에 한 번씩 돌아가며 새로 고침)
- 지금 바로 갱신: Actions → "롱테일 키워드 갱신" → Run workflow
