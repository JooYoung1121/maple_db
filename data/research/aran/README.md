# 아란 선반영 자료 (2026-12-23)

메이플랜드 패치노트가 나오기 전에 모은 원작 자료다. 전부 참고값이다. 12/24 패치노트의 조정값은 `scripts/patch_20261223_aran.py`의 `OFFICIAL`에 있고 `scripts/patch_20261224_launch.py`로 적용한다.

| 파일 | 내용 | 출처 |
|---|---|---|
| `skills_gms83.json` | 아란 스킬과 강화 스윙의 숨은 행, 레벨별 수치 | maplestory.io GMS v83 `/job/{2100,2110,2111,2112}/skillbook` |
| `quests.json` | 퀘스트 103종. `name_source` 로 이름 근거, `detail` 로 조건 확보 여부를 구분 | 이름 · 레벨 KMS 1.2.78 공지, 조건 · 보상 maplestory.io GMS v83 |

- 공지: https://maple.land/board/notices/h5bnj7g4kfik5r1vw6aqdgx6 (12/22), https://maple.land/board/notices/zarq8pvdw1l304ktu78aqqt9 (5/19 테스트 서버)
- 원작 공지: https://maplestory.nexon.com/News/Update/104 (KMS 1.2.78, 2009-07-09)
- 마스터리북 드롭: https://maplekibun.tistory.com/99. 저장소 DB의 `blog_posts` 사본을 썼다. 이 사이트의 robots.txt는 자동 수집을 막으므로 다시 받지 않는다.
- 적용: `scripts/patch_20261223_aran.py` → `scripts/export_skill_levels.py` → `scripts/export_aran_guide.py`
- 확인하지 못한 것은 패치 스크립트의 `UNMATCHED` 에 있다.
