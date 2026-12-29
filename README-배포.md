# 🚀 스타 승률표 · 승부의 신 PWA — 배포 가이드

12명이 **스마트폰 크롬 "홈 화면에 추가"** 로 진짜 앱처럼 설치해 실시간으로 같이 쓰는 무료 웹앱입니다.
Firebase Firestore(무료 Spark 플랜)로 실시간 동기화되며, 별도 서버·로그인·비용이 없습니다.

- 라이브 주소(GitHub Pages): **https://sk41436095.github.io/star-league/**
- 저장소: https://github.com/sk41436095/star-league

---

## 📁 파일 구조

| 파일 | 설명 |
| --- | --- |
| `index.html` | 화면 뼈대 (한국어 UI, PWA 메타 태그, safe-area) |
| `style.css` | 다크 Brood War 전술 스코어보드 디자인 (모바일 우선) |
| `logic.js` | 순수 로직 (초기 12명 데이터, 전적 계산, 배당 계산, 예측왕 랭킹, `escapeHtml`) |
| `app.js` | Firebase Firestore 실시간 구독 + 탭 4개 렌더링 + 이벤트 처리 |
| `manifest.json` | PWA 설치 정보 (`short_name: 스타승률표`, `display: standalone`) |
| `sw.js` | Service Worker — 앱 셸만 캐시, Firestore/CDN 요청은 건드리지 않음 |
| `icon-192.png`, `icon-512.png`, `icon-maskable-512.png` | 방패+트로피 앱 아이콘 (`tools/make_icons.py` 로 재생성 가능) |
| `firestore.rules` | 무기한 동작하는 Firestore 보안 규칙 (아래 1단계에서 게시) |
| `tools/make_icons.py` | 아이콘 생성 스크립트 (Python + Pillow) |

---

## 1단계 · Firestore 보안 규칙 게시 (30일 만료 방지) — 꼭 하세요!

Firestore에서 **"테스트 모드로 시작"** 을 고르면 보안 규칙이 **30일 뒤(약 2027-01-28) 자동 만료**되어 그 뒤로는 앱이 멈춥니다.
아래 규칙을 한 번 게시하면 **만료 없이 계속 무료로** 동작합니다.

1. Firebase 콘솔 → Firestore → **규칙** 탭 열기
   👉 https://console.firebase.google.com/project/star-b7b6a/firestore/rules
2. 앱의 **선수 관리 탭 → 🛡️ Firestore 보안 규칙 → "📋 규칙 전체 복사"** 를 누르거나,
   저장소의 `firestore.rules` 파일 내용 전체를 복사해서 규칙 편집기에 그대로 붙여넣기
3. 파란 **게시** 버튼 누르기

### 규칙 요약 (`firestore.rules`)

- `players` · `matches` · `predictions` · `meta/seed` 만 읽기/쓰기 허용 (그 외 모든 경로 차단)
- 선수 이름·전적 숫자·맵 종류·팀 목록·메모 길이 등 기본 형식 검증
- `matches` 는 수정 불가(추가·삭제만), `meta/seed` 는 삭제 불가
- ⚠️ 로그인 없는 **링크 공유형 공용 보드**라서, 링크를 아는 사람은 누구나 기록을 추가/삭제할 수 있습니다. 링크는 팀 밖으로 공유하지 마세요.

---

## 2단계 · 배포 (이미 완료됨 · 나중에 다시 배포할 때)

### 방법 A · GitHub Pages (현재 사용 중)

`starcraft-pwa/` 폴더가 그대로 `sk41436095/star-league` 저장소 루트에 올라가 있고, Settings → Pages 에서
`main` 브랜치 `/` (root) 로 게시되어 있습니다.

```bash
# starcraft-pwa 폴더 안에서 수정 후
git add -A && git commit -m "업데이트 내용" && git push
```

파일을 고친 뒤에는 `sw.js` 의 `CACHE_NAME` 버전(v1 → v2)을 올려 주면 팀원 폰의 캐시도 확실히 새로고침됩니다.

### 방법 B · Netlify Drop (가장 쉬운 대안, 0원)

1. https://app.netlify.com/drop 접속 (가입 없이 가능)
2. `starcraft-pwa` 폴더를 통째로 페이지에 끌어다 놓기
3. 몇 초 뒤 생기는 `https://xxxx.netlify.app` 주소를 팀원에게 공유 → 끝! (HTTPS라 PWA 설치 가능)

> `file://` 로 index.html 을 직접 열면 ES 모듈·Service Worker가 동작하지 않습니다. 반드시 HTTPS 주소로 열어 주세요.

---

## 3단계 · 스마트폰에 앱처럼 설치

- **안드로이드 크롬**: 라이브 주소 접속 → 주소창 옆 **⋮ 메뉴 → 홈 화면에 추가 → 설치**
  (앱 상단에 뜨는 "📲 설치" 버튼을 눌러도 됩니다)
- **아이폰 사파리**: 접속 → 하단 **공유 → 홈 화면에 추가**
- 설치하면 아이콘·스플래시가 적용된 전체 화면 앱처럼 열리고, 인터넷이 잠깐 끊겨도 저장된 데이터를 보여줍니다.

---

## 🧭 사용 방법 (탭 4개)

1. **🏆 순위표** — 종합 / 헌터 / 무한 필터, 실시간 1위 👑, 승-패·승률·승률 바, 선수를 탭하면 종합/헌터/무한 상세 성적이 펼쳐짐. 하단에 **합계 검산**(헌터 287/287, 무한 148/148, 종합 435/435 ✓)과 **최근 경기**(삭제는 "삭제" → "한 번 더 탭!" 2회 탭 확인).
2. **⚔️ 경기 기록** — 맵 선택 → 승리팀 선수 탭 → 패배팀 선수 탭 → 한줄 메모 → 저장. 저장 즉시 12명 모든 화면에 반영.
3. **🔮 승부의 신** — 예측 매치 등록(맵 + A팀/B팀 + 메모) → 배당 자동 계산 → 12명 투표 → 마감 확정 → 경기 기록 자동 추가 + 포인트 적립 + 예측왕 랭킹.
4. **👥 선수 관리** — 선수 추가/삭제, **내 기기 이름 설정**(`localStorage` 저장, 이 기기에서만), Firestore 보안 규칙 복사 안내.

---

## 🔮 승부의 신 규칙

- **배당 계산**: 선택한 맵의 **팀 평균 승률** (0전 선수는 50%로 간주)
  - 평균 승률이 높은 팀 = **정배 +10점**
  - 평균 승률이 낮은 팀 = **언더독 +15~25점** (승률 차이에 비례: `10 + 75 × 차이`, 15~25 범위로 제한)
  - 두 팀 차이가 1.5%p 미만 = **호각 +12점**
  - 배당은 예측 매치를 **등록한 순간의 승률로 고정**됩니다.
- **투표**: 1인 1표(본인 이름 기준), **마감 전까지 몇 번이든 변경 가능**
- **마감**: "A팀 승리 확정" / "B팀 승리 확정" → ① `matches` 에 경기 1건 자동 추가(승리팀 전원 승+1, 패배팀 전원 패+1) ② 맞힌 사람에게 배당 점수 적립 (`predictions` 문서에 `result`, `votes`, `odds` 저장 — 포인트는 이 값에서 자동 계산)
- **예측왕 랭킹 정렬**: 누적 포인트 → 적중률 → 최고 연속 적중 → 현재 연속 적중 → 이름. 1위 👑 예측왕, 참여자 2명 이상이면 최하위에 💀 꼴찌 배지.
- **마감 취소(되돌리기)**: 마감된 예측 카드에서 되돌리면 다시 진행 중으로 돌아가고, 자동 추가된 경기 기록·포인트도 함께 사라집니다.
- **예측 삭제**(2회 탭): 예측과 연결된 경기 기록까지 함께 삭제됩니다.

---

## 🗄️ Firestore 데이터 구조

```
players/{code}        name, code, order, hunter:{w,l}, inf:{w,l}, createdAt, createdAtMs
matches/{autoId}      map('hunter'|'inf'), winners:[playerId], losers:[playerId],
                      winnerNames[], loserNames[], memo, source('manual'|'prediction'),
                      predictionId?, createdAt, createdAtMs
predictions/{autoId}  map, teamA[], teamB[], teamANames[], teamBNames[], memo,
                      rateA, rateB, odds:{A:{points,role}, B:{points,role}},
                      status('open'|'closed'), result(null|'A'|'B'),
                      votes:{playerId:'A'|'B'}, createdAt, createdAtMs, closedAt?, closedAtMs?
meta/seed             {count, version, seededAt, seededAtMs}  ← 자동 시드 완료 표시(중복 시드 방지)
```

- **초기 12명 자동 시드**: 앱을 처음 열었을 때 `players` 가 비어 있고 `meta/seed` 가 없으면 12명 초기 전적을 자동으로 넣습니다. 한 번만 실행되며, 이후 선수를 다 지워도 다시 생기지 않습니다. (시드 중복 방지를 위해 문서 ID `b_kdw` 등 고정 ID + merge 사용)
- **전적 계산 방식**: 선수 문서의 초기 전적 + `matches` 를 합산해 화면에서 계산합니다. 그래서 경기 기록을 삭제하면 전적·승률이 자동으로 원상복구되고, 어느 기기에서 저장해도 이중 계산이 없습니다.

### 초기 전적 (2026-12-29 확정 · 무한 148/148, 헌터 287/287, 총 435/435)

| 선수 | 코드 | 무한 | 헌터 |
| --- | --- | --- | --- |
| 강동원 | b_kdw | 12승 12패 | 26승 32패 |
| 강동균 | b_kdg | 10승 14패 | 23승 19패 |
| 김성남 | b_ksn | 14승 15패 | 34승 21패 |
| 김태완 | b_ktw | 11승 12패 | 22승 21패 |
| 백동협 | b_bdh | 18승 15패 | 25승 33패 |
| 원상돈 | b_wsd | 10승 8패 | 18승 9패 |
| 임정현 | b_ijh | 16승 10패 | 26승 26패 |
| 장지훈 | b_jjh | 11승 16패 | 28승 21패 |
| 정승용 | b_jsy | 18승 10패 | 24승 32패 |
| 지은석 | b_jes | 17승 18패 | 39승 32패 |
| 진성범 | b_jsb | 9승 13패 | 15승 29패 |
| 최진호 | b_cjh | 2승 5패 | 7승 12패 |

---

## 🛠️ 문제 해결

- **"연결 오류 / 규칙이 읽기를 거부했어요"** → Firestore 규칙이 테스트 모드로 만료됐을 가능성이 큽니다. 1단계 규칙을 다시 게시하세요.
- **"오프라인 상태예요"** → 인터넷 확인. 연결되면 Firestore가 자동으로 다시 동기화합니다.
- **앱을 설치했는데 예전 화면이 보여요** → `sw.js` 의 `CACHE_NAME` 을 올려 다시 배포하거나, 크롬 설정에서 사이트 데이터를 지우고 다시 방문하세요.
- **무료 한도** → Firebase Spark 플랜은 Firestore 읽기 5만 회/일·쓰기 2만 회/일이 무료입니다. 12명이 쓰는 규모로는 넉넉합니다.
