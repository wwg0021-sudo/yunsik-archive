# 김윤식 ARCHIVE

배우 김윤식(KIM YOON SIK, `@kimyoonsik_`)의 게시물 기록과 **🎬 촬영 일정**, **🧍 착장별 전신샷**을 모은 독립 페이지입니다.
박시우 아카이브(`siwoo-archive`)와 같은 톤·같은 구조지만 데이터·주소·저장 키가 완전히 분리돼 있습니다.

> **배포 상태**: GitHub Pages — **`https://wwg0021-sudo.github.io/yunsik-archive/`**
> `wwg0021-sudo/yunsik-archive`(public) `main` 루트를 그대로 서빙합니다. 빌드 단계 없음(`.nojekyll` 포함).
> **재희 님이 배포하라고 할 때만 `git push`** 합니다. 그 전까지는 로컬 커밋으로만 쌓습니다.
> 검색엔진에는 노출되지 않습니다 — `index.html` 의 `<meta name="robots" content="noindex, nofollow, noarchive">`
> 와 `robots.txt`(`Disallow: /`).

```
/
  index.html     화면 (CSS·JS 포함, 외부 라이브러리 없음)
  archive.json   데이터 — 게시물(entries)·일정(schedule)·프로필·공식링크·여행(trips)·전신샷(looks)·타임라인(route)
  build.py       archive.json → index.html 오프라인 사본 심기 + 검사
  _test_logic.py QuickJS로 앱 스크립트를 실제 실행해 격자/상세/달력/라이브/전신샷/메모 검증
  robots.txt     검색엔진 차단
  assets/        실제 사진(800px JPEG) + 프로필(ys-avatar.jpg)
```

기록을 고칠 때는 `archive.json` 수정 → `python3 build.py` → `python3 _test_logic.py` → 로컬 커밋.

## 화면

첫 화면이 **`전체보기`** — 인스타그램처럼 3열 정사각 격자로 게시물 묶음을 보여 줍니다.
기사·팬캠·촬영은 전체보기에 섞이지 않고 각자 탭에서 봅니다.

- **대분류 칩 13개**: `전체보기` · `인스타` · `샤오홍슈` · `웨이보` · `애닉이엔티` · `홍보` · `유튜브` · `잡지` · `팬미팅` · `라이브` · `팬캠` · `촬영` · `기사`
  - `인스타`·`샤오홍슈` — 김윤식 **본인 계정** 게시물만
  - `웨이보` — **웨이보 원문**(`weibo.com`·`m.weibo.cn`)에서 가져온 게시물. 탭 아이콘은 이모지 대신 웨이보 눈 로고(14px 인라인 SVG)
  - `애닉이엔티` — 소속사 `@anicent_official` 게시물 (팬미팅 포스터·공지는 `팬미팅` 탭으로 옮김)
  - `홍보` — 브랜드·매체 계정이 올린 광고·캠페인·화보 영상 (Dazed·Aarye·RockingZoo·Spes·MooeKiss 등)
  - `유튜브` — 2022 한국가스공사 `구석구석`(김윤식 진행) 공개 **8편만**
  - `잡지` — 매거진 커버·화보·인터뷰 (피가로·NYLON·POWERCIRCLES·SUPER ELLE·LOADING U·Snack Paper·데이즈드)
  - `팬미팅` — 팬미팅 공식 포스터·공지·선예매 안내·보도·무대 기록
  - `라이브` — 인스타·프롬·도우인 라이브 **생방송 다시보기** 기록
  - `팬캠` — 카톡방 〈안고독한 김윤식〉 사진·영상과 팬 채널 클립·짤(검사실의 제안·윤식아 놀자·출국·브이로그), 공항 직캠
  - `촬영` — 확인된 촬영 일정(사진 없음)
  - `기사` — 날짜·출처·제목·원문 링크만 있는 카드 목록 (AI 요약 없음)

> 2026-12-07 개편: `유튜브`에 섞여 있던 팬 채널 묶음 94개(영상·쇼츠 400편)를 성격별로 풀었습니다.
> 단톡방 클립·짤은 `팬캠`, 브랜드 광고·캠페인은 `홍보`, 매거진 영상은 `잡지`로 옮겼고,
> 한 날짜 묶음에 브랜드 영상과 팬 클립이 섞여 있으면 **카드를 나눠** 각자 탭에 넣었습니다(링크 400편 전부 보존).

- **게시물 상세** — 인스타 게시물 스타일. 프로필(글쓴이·핸들)·날짜·좌우 캐러셀·점 인디케이터·
  **원문 캡션만**(AI가 쓴 사진 묘사 없음)·대표 태그 1개·원문 링크·크게 보기.
- **🎬 촬영** — 사진이 없어도 달력과 `촬영` 탭에 뜬다.
- **🗓 달력** — 접힌 채로 시작. 날짜를 누르면 그날 일정·여행 구간·기록이 펼쳐지고, 그 날짜 기록만 모아 볼 수 있다.
- **🧍 전신샷** — 서 있는 전신(머리~신발) 컷만 **착장 한 벌에 한 장**, 3:4 세로 그리드. 누르면 크게 보기.
- **사진 전체 / 🕒 타임라인 / 프로필·일정** — 아래 탭. 사진 전체는 모든 사진을 한 장씩, 프로필은 공식 링크와 일정(D-day).
- **🕒 타임라인** — 6월 26일 〈검사실의 제안〉 첫 방송부터 2027년 1월 16일 방콕 팬미팅까지 **36개 정거장**을
  번호 없이 보라 노선·원으로 잇는다. 한 줄에 대표 사진 + 이름·날짜 / 품목 한 줄 요약 / 기록 건수(`N ›`).
  정거장을 누르면 그 자리에 붙은 **사진이 한 장씩** 펼쳐진다(12장 게시물이면 타일도 12개 — 전체보기·인스타 탭의 1장 통합 카드는 그대로).
  사진을 누르면 크게 보기로 열리고, 휴대폰 뒤로가기로 목록에 돌아온다.
  정거장과 기록의 연결 규칙은 `archive.json` 의 `route.periods[].stations[].rules`(날짜·태그·키워드)이고,
  어느 정거장에도 붙지 않은 기록은 전체보기·사진 전체 탭에 그대로 남는다.
- **휴대폰 뒤로가기** — 상세·라이트박스·메모 시트를 열면 히스토리를 한 칸씩 쌓고, 뒤로가기(`popstate`)로
  맨 위 창 하나를 닫는다(메모 → 라이트박스 → 상세). X·배경 클릭·Escape로 닫을 때는 `history.back()`으로
  쌓아 둔 칸도 걷어 내 히스토리가 꼬이지 않는다. 사진 넘김은 칸을 더 쌓지 않는다.
- **수정 메모** — 사진·게시물마다 `localStorage`(`yunsik:memos`)에 메모를 남기고
  `📋 수정 메모 N건 → 복사`로 `- [기록ID | 날짜 | 사진파일명] 메모` 형식 텍스트를 내보낸다.
  태그 수정은 `yunsik:tagOverrides`. (시우 아카이브와 키가 달라 서로 섞이지 않는다.)

## 데이터 규칙

`archive.json` 의 `entries` 한 건이 게시물 하나입니다.

| 필드 | 규칙 |
| --- | --- |
| `id` | `날짜-슬러그` (중복 금지). 라이브는 `날짜-live-유튜브ID` |
| `date`, `time` | 게시 날짜·시각(KST) |
| `platform` | 위 12개 중 하나 — `instagram` `xiaohongshu` `weibo` `anicent` `promo` `youtube` `magazine` `fanmeeting` `live` `fan` `shoot` `press` |
| `title` | 화면·검색에 쓰는 한 줄 이름. `출처 — 내용` 꼴이면 기사 카드가 앞뒤를 나눠 쓴다 |
| `caption` | **원문 캡션만.** 없으면 `""` (AI가 쓴 설명은 넣지 않는다) |
| `captionKo` | 중국어·영어 원문의 **한국어 번역** (선택). 있으면 상세·크게 보기에서 원문 **아래**에 `한국어 번역` 블록으로 표시된다. 원문 `caption` 은 그대로 두고 지우지 않는다 |
| `tags` | **대표 태그 1개**만 |
| `author`, `handle` | 글쓴이가 윤식 본인이 아닐 때만 (`anicent`·`promo`는 필수) |
| `links` | 원문 링크 1개 이상 (필수) |
| `thumbs`, `thumb` | `assets/` 안의 사진 경로 |
| `videos` | 영상이면 `[{ name, thumb, videoUrl, embed }]` |

`looks` 는 착장별 전신샷 목록입니다 — `{ "shot": "assets/...jpg", "id": "기록ID", "date": "YYYY-MM-DD" }`.
`shot` 은 그 기록의 `thumbs` 안에 있는 사진이어야 하고, 같은 사진을 두 번 넣을 수 없습니다.

## 기록 추가하기

### 사진·영상 게시물

`entries` 에 항목을 하나 더한다. 사진은 `assets/` 에 800px JPEG로 넣고 `thumbs` 에 적는다.

```json
{
  "id": "2026-12-10-insta-XXXX",
  "date": "2026-12-10",
  "platform": "instagram",
  "kind": "photo",
  "title": "인스타 — 12/10",
  "caption": "원문 캡션 그대로",
  "tags": ["50일의 썸"],
  "links": [{ "label": "인스타 원문", "url": "https://www.instagram.com/p/XXXX/" }],
  "thumbs": ["assets/insta/2026-12-10_XXXX_01.jpg"],
  "thumb": "assets/insta/2026-12-10_XXXX_01.jpg"
}
```

다른 계정(소속사·브랜드·매체)이 올린 글이면 `platform` 을 `anicent`/`promo` 로 두고
`"author": "데이즈드 코리아", "handle": "인스타 @dazedkorea"` 처럼 글쓴이를 적는다.

### 라이브 다시보기

생방송 기록은 `platform: "live"`, `tags` 는 `인스타 라이브`·`프롬 라이브`·`도우인 라이브`·`샤오홍슈 라이브` 중 하나.
`title` 은 `라이브 — 12/10 인스타그램 라이브` 처럼 쓴다.

### 촬영 일정 (사진 없이)

`platform: "shoot"`, `kind: "event"`, `thumbs` 는 비운다. 달력에도 함께 뜨려면 `schedule` 에도 같은 날짜로 넣는다.

```json
{
  "id": "2026-12-20-drama-shoot",
  "date": "2026-12-20",
  "endDate": "2026-12-22",
  "platform": "shoot",
  "kind": "event",
  "title": "드라마 〈작품명〉 촬영",
  "caption": "",
  "tags": ["촬영"],
  "links": [{ "label": "공지 원문", "url": "https://..." }],
  "thumbs": []
}
```

### 전신샷

`looks` 에 한 줄 더한다. 먼저 기록의 `thumbs` 에 그 사진이 있어야 한다.

## 검증

```
python3 build.py          # archive.json 검사 + index.html 오프라인 사본 갱신
python3 build.py --check  # 검사만
python3 _test_logic.py    # QuickJS로 화면 로직 실행 검증 (격자·상세·달력·라이브·전신샷·메모)
```

`build.py` 가 잡는 것: 플랫폼 순서·id 중복·날짜 형식·`tags` 1개·`caption` 키·`author` 규칙·
`assets` 에 없는 사진·`looks` 의 사진/날짜 일치·일정의 `calLabel` 길이.
