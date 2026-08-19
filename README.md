# LCK TOP POSITION

2026 LCK 10개 팀 50명을 포지션별로 보는 데이터 대시보드.

빌드 도구가 없다. `index.html` 하나가 전부이고, 데이터는 옆에 놓인 JSON을 읽는다.

```
index.html                        사이트 전체
data/lck-data.json                경기 지표 (없어도 동작)
scripts/fetch_lck.py              Leaguepedia 수집기
.github/workflows/update-data.yml 매일 자동 갱신
```

---

## 바로 보기

`index.html`을 브라우저로 열면 끝이다. 서버가 필요 없다.

경기 지표까지 보려면 `data/lck-data.json`이 있어야 하는데, 이때는 로컬 서버가 필요하다
(브라우저가 `file://`에서는 JSON을 못 읽는다).

```bash
python3 -m http.server 8000
# http://localhost:8000
```

---

## 배포

### Vercel

```bash
npm i -g vercel
vercel
```

프레임워크는 **Other**, 빌드 명령은 비워두고, 출력 디렉터리는 `.` 로 둔다.

### GitHub Pages

저장소에 올린 뒤 Settings → Pages → Source를 `main` 브랜치 루트로 지정한다.

### Cloudflare Pages

빌드 명령 없음, 출력 디렉터리 `/`.

---

## 데이터 갱신

```bash
pip install requests
python3 scripts/fetch_lck.py --inspect     # 대회명·팀 표기 확인
python3 scripts/fetch_lck.py --out data/lck-data.json
```

`--inspect`를 먼저 돌린다. 팀 표기는 스폰서명 때문에 시즌 중에도 바뀐다
(`DN Freecs` → `DN SOOPers`, `DRX` → `KIWOOM DRX` 등). `[MISS]`로 표시된 팀명이 있으면
`scripts/fetch_lck.py` 상단의 `TEAM_MAP`에 추가하면 된다.

GitHub에 올리면 워크플로가 매일 새벽 5시(KST)에 자동으로 돌린다.

---

## 계정 등록

솔로 랭크 수치는 본계정이 확인된 선수만 표시한다. 나머지는 `▓▓▓`로 가려진다.
**가려진 자리가 이 사이트에서 가장 정직한 부분이다.**

등급은 출처에 따라 셋으로 나눈다.

| 등급 | 출처 | 성격 |
|---|---|---|
| **A** | OP.GG 프로 태그 | 계정명에 팀 태그가 붙어 있어 오인 가능성 최저 |
| **B** | lolpros.gg · your.gg · deeplol | 프로 계정 DB. 본계정/부계정 구분 관리 |
| **C** | 나무위키 · 커뮤니티 | 커버리지 최고, 신선도 불확실 |

등록은 사이트의 **ACCOUNTS** 탭에서 한다. Riot ID를 입력하고 출처를 고르면 즉시 반영되고,
`JSON 내보내기`를 누르면 `index.html`의 `ACC` 객체에 붙여넣을 코드가 나온다.

현재 39/50 등록. 미등록 11명과 사유는 코드의 `NOTE` 객체에 적혀 있다.

---

## 점수 모델

포지션마다 가중치가 다르다. 탑에 KDA를 크게 넣으면 모델이 망가진다.

| 포지션 | 가중치 |
|---|---|
| TOP | 라인전 25 · 사이드 20 · 한타 20 · 자원 15 · 시야/TP 10 · 기복 10 |
| JGL | 오브젝트 25 · 동선 20 · 갱킹 20 · 시야 15 · 성장 10 · 한타 10 |
| MID | 라인전 25 · 로밍 20 · 교전 20 · 딜링 15 · 시야 10 · 기복 10 |
| ADC | 자원 전환 25 · 딜링 25 · 라인전 20 · 생존 15 · 오브젝트 딜 10 · 기복 5 |
| SUP | 시야 30 · 이니시 25 · 로밍 20 · 보호 15 · 기복 10 |

플레이 유형은 이 지표 중 가장 높은 축을 기준으로 자동 분류된다.

---

## 한계

- **점수와 유형은 모델 출력값이다.** 실측은 티어·LP·래더·승률, 그리고 `lck-data.json`이 있을 때의 경기 지표뿐이다.
- **GD@15, CSD@15는 아직 없다.** Leaguepedia 스코어보드에 15분 스냅샷이 없다. 이 지표가 필요하면 Oracle's Elixir CSV를 따로 붙여야 한다.
- **여론 지표는 실력 지표가 아니다.** MATCH LAB의 유튜브 댓글 모듈은 화제성을 보여줄 뿐이다. 언급량이 많은 선수일수록 부정 비율도 같이 오른다. 점수와 합산하지 않는다.
- 비공식 팬 프로젝트다. Riot Games와 무관하다.
