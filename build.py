#!/usr/bin/env python3
"""김윤식 아카이브 — archive.json 을 index.html 의 오프라인 사본 블록에 심고 검사한다.

    python3 build.py           # index.html 갱신 + 검증
    python3 build.py --check   # 검증만

새 기록은 archive.json 의 entries 에 항목을 하나 더하거나(사진·영상 기록),
schedule 에 일정을 더한 뒤(촬영 일정 포함) 이 스크립트를 한 번 돌린다.
서버(GitHub Pages)에서는 index.html 이 archive.json 을 직접 불러오고,
파일을 그냥 열었을 때는 심어 둔 사본을 쓴다.
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent
INDEX = ROOT / "index.html"
DATA = ROOT / "archive.json"
ASSETS = ROOT / "assets"
BLOCK = re.compile(
    r'(<script type="application/json" id="boot-fallback">)(.*?)(</script>)', re.S
)
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
URL = re.compile(r"^https?://")
TIME = re.compile(r"^\d{2}:\d{2}$")
PLATFORMS = ["instagram", "xiaohongshu", "weibo", "anicent", "promo", "ambassador", "youtube", "magazine", "fanmeeting", "poca", "live", "fan", "shoot", "press"]
YT_ID = re.compile(r"(?:youtube\.com/(?:watch\?v=|embed/|shorts/|live/|v/)|youtu\.be/)([\w-]{6,})", re.I)
# 게시글 하나에 유튜브 영상은 본체 한 편만 — 다른 날·다른 상황 영상(쇼츠)을 연관으로 붙이지 않는다.
# 그 게시글 자체가 여러 편짜리 시리즈인 기록만 예외로 적어 둔다 (없음).
SERIES_OK = set()


def fail(msg):
    sys.exit("✗ " + msg)


# 🧩 정거장 고정 박스("boxes") 검사 — 2026-12-18 사용자 지시
#   정거장 안을 ① 개인 인스타 사진 ② 공식 계정·소속사 사진 ③ 영상 세 칸으로 고정한다.
#   박스는 3칸을 넘기지 않고, 정거장에 붙은 기록은 반드시 어느 한 박스에 들어가야 한다
#   (들어가지 않은 기록이 있으면 화면 맨 끝에 '그 밖의 기록' 칸이 하나 더 생겨 4칸이 된다).
KIND_VALUES = ("photo", "video")
RULE_KEYS = ("dates", "from", "to", "tags", "kw", "kinds", "notKinds", "platforms", "excl")


def _bx_norm(s):
    return str("" if s is None else s).lower()


def _bx_hay(e, plat_label=""):
    tags = [str(t) for t in (e.get("tags") or [])]
    parts = [e.get("title"), e.get("summary"), e.get("caption"), e.get("captionKo"), e.get("date"),
             " ".join(tags), plat_label, e.get("author"), e.get("handle"), e.get("bundleTitle")]
    return _bx_norm(" ".join(str(x) for x in parts if x))


def _bx_hit(r, e, labels):
    if not isinstance(r, dict) or not e:
        return False
    if r.get("platforms") and e.get("platform") not in r["platforms"]:
        return False
    kind = e.get("kind") or "photo"
    if r.get("kinds") and kind not in r["kinds"]:
        return False
    if r.get("notKinds") and kind in r["notKinds"]:
        return False
    day = str(e.get("date") or "")
    if r.get("from") and day < r["from"]:
        return False
    if r.get("to") and day > r["to"]:
        return False
    if r.get("dates") and day not in r["dates"]:
        return False
    if r.get("tags"):
        tg = [str(t) for t in (e.get("tags") or [])]
        if not any(t in tg for t in r["tags"]):
            return False
    hay = _bx_hay(e, labels.get(e.get("platform"), ""))
    if r.get("kw"):
        hit = False
        for k in r["kw"]:
            try:
                if re.search(k, hay, re.I):
                    hit = True
                    break
            except re.error:
                pass
        if not hit:
            return False
    for x in r.get("excl") or []:
        try:
            if re.search(x, hay, re.I):
                return False
        except re.error:
            pass
    return True


def _route_station_rows(st, data, labels):
    """정거장에 붙는 기록 — index.html 의 routeRows 와 같은 규칙.
    2026-12-31 팬캠 분리: 팬캠(platform fan)은 일반 정거장(규칙·핀)에 붙이지 않고
    팬캠 모음 정거장(fanVault)에만 모은다. keepFan(APAN) 정거장은 예전 그대로 팬캠도 포함한다."""
    entries = data.get("entries") or []
    if st.get("fanVault"):
        keep_sts = [s for per in (data.get("route") or {}).get("periods", [])
                    for s in per.get("stations", []) if s.get("keepFan")]
        out = []
        for e in entries:
            if e.get("platform") != "fan":
                continue
            kept = False
            for ks in keep_sts:
                if ks.get("n") in (e.get("stations") or []) or any(
                        _bx_hit(r, e, labels) for r in ks.get("rules") or []):
                    kept = True
                    break
            if not kept:
                out.append(e)
        return out
    out = []
    for e in entries:
        if e.get("platform") == "fan" and not st.get("keepFan"):
            continue
        if st.get("n") in (e.get("stations") or []) or any(
                _bx_hit(r, e, labels) for r in st.get("rules") or []):
            out.append(e)
    return out


def check_station_boxes(data, fail):
    labels = {p.get("id"): p.get("label", "") for p in data.get("platforms") or []}
    for per in (data.get("route") or {}).get("periods", []):
        for st in per.get("stations", []):
            for flag in ("fanVault", "keepFan"):
                if flag in st and not isinstance(st.get(flag), bool):
                    fail("정거장 %s(%s)의 %s 는 true/false 만: %r"
                         % (st.get("n"), st.get("name"), flag, st.get(flag)))
            boxes = st.get("boxes")
            if boxes is None:
                continue
            if not isinstance(boxes, list) or not boxes:
                fail("정거장 %s(%s)의 boxes 는 비어 있지 않은 배열이어야 합니다" % (st.get("n"), st.get("name")))
            if len(boxes) > 3:
                fail("정거장 %s(%s)의 박스가 %d칸입니다 — 3칸까지만 둡니다"
                     % (st.get("n"), st.get("name"), len(boxes)))
            titles = []
            for b in boxes:
                if not isinstance(b, dict):
                    fail("정거장 %s(%s)의 boxes 항목은 객체여야 합니다" % (st.get("n"), st.get("name")))
                title = b.get("title")
                if not isinstance(title, str) or not title.strip():
                    fail("정거장 %s(%s)의 박스에 title 이 없습니다" % (st.get("n"), st.get("name")))
                if title in titles:
                    fail("정거장 %s(%s)의 박스 이름이 겹칩니다: %r" % (st.get("n"), st.get("name"), title))
                titles.append(title)
                rules = b.get("rules")
                if not isinstance(rules, list) or not rules:
                    fail("정거장 %s(%s)의 박스 %r 에 rules 가 없습니다" % (st.get("n"), st.get("name"), title))
                for r in rules:
                    if not isinstance(r, dict) or not any(k in r for k in RULE_KEYS):
                        fail("정거장 %s(%s)의 박스 %r rule 이 비었습니다" % (st.get("n"), st.get("name"), title))
                    for k in ("kinds", "notKinds"):
                        for v in r.get(k) or []:
                            if v not in KIND_VALUES:
                                fail("정거장 %s(%s)의 %s 값은 photo·video 만: %r"
                                     % (st.get("n"), st.get("name"), k, v))
            rows = _route_station_rows(st, data, labels)
            loose = [e.get("id") for e in rows
                     if not any(_bx_hit(r, e, labels) for b in boxes for r in b.get("rules") or [])]
            if loose:
                fail("정거장 %s(%s)에서 어느 박스에도 들어가지 않은 기록 %d건: %r — 박스 규칙을 넓히거나 기록을 빼세요"
                     % (st.get("n"), st.get("name"), len(loose), loose[:6]))
            if not rows:
                fail("정거장 %s(%s)에 붙는 기록이 없습니다" % (st.get("n"), st.get("name")))
            print("  정거장 %s(%s) — 박스 %d칸 · 기록 %d건"
                  % (st.get("n"), st.get("name"), len(boxes), len(rows)))


def load():
    if not DATA.exists():
        fail("archive.json 이 없습니다")
    try:
        data = json.loads(DATA.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        fail("archive.json 문법 오류: %s (줄 %d)" % (exc.msg, exc.lineno))

    for key in ("meta", "platforms", "profile", "official", "schedule", "entries"):
        if key not in data:
            fail("archive.json 에 %s 키가 없습니다" % key)

    pids = [p.get("id") for p in data["platforms"]]
    if len(pids) != len(set(pids)):
        fail("platforms id 중복: %r" % pids)
    for need in PLATFORMS:
        if need not in pids:
            fail("platforms 에 %s 가 없습니다: %r" % (need, pids))
    if pids[:len(PLATFORMS)] != PLATFORMS:
        fail("platforms 순서: %s 순서로 두세요" % "·".join(PLATFORMS))
    for p in data["platforms"]:
        for k in ("id", "label", "emoji"):
            if not p.get(k):
                fail("platforms 항목에 %s 없음: %r" % (k, p))

    ids = [e.get("id") for e in data["entries"]]
    if len(ids) != len(set(ids)):
        dup = sorted({i for i in ids if ids.count(i) > 1})
        fail("entries id 중복: %r" % dup)

    missing = []
    for e in data["entries"]:
        for k in ("id", "date", "platform", "title"):
            if not e.get(k):
                fail("entries 항목에 %s 없음: %r" % (k, e.get("id")))
        # 원문 캡션이 없는 게시물은 caption 이 빈 문자열일 수 있다 (키는 있어야 함)
        if "caption" not in e:
            fail("entries 항목에 caption 키 없음: %r" % e.get("id"))
        if not isinstance(e["caption"], str):
            fail("caption 은 문자열이어야 합니다(없으면 \"\"): %s" % e["id"])
        # section: 탭 맨 위에 한 박스로 묶을 묶음 이름 (지금은 팬미팅 탭의 풀버전 9편)
        if "section" in e:
            if not isinstance(e["section"], str) or not e["section"].strip():
                fail("section 은 묶음 이름 문자열이어야 합니다(없으면 키를 빼세요): %s" % e["id"])
            if not (e.get("thumbs") or e.get("thumb")):
                fail("section 으로 묶는 기록에는 썸네일이 있어야 합니다: %s" % e["id"])
        # 중국어·영어 원문 아래에 붙는 한국어 번역 (있으면 원문은 그대로 둔다)
        if "captionKo" in e:
            ko = e["captionKo"]
            if not isinstance(ko, str) or not ko.strip():
                fail("captionKo 는 비어 있지 않은 문자열이어야 합니다: %s" % e["id"])
            if not e["caption"].strip():
                fail("captionKo 가 있는데 원문 caption 이 비었습니다: %s" % e["id"])
            if ko.strip() == e["caption"].strip():
                fail("captionKo 가 원문과 같습니다(번역이 아님): %s" % e["id"])
        if "behind" in e and not isinstance(e["behind"], bool):
            fail("behind 는 true/false 여야 합니다: %s" % e["id"])
        if "merged" in e and not isinstance(e["merged"], bool):
            fail("merged 는 true/false 여야 합니다: %s" % e["id"])
        # 여러 게시물을 한 박스로 합친 기록 — 카드마다 매체·제목·그 원문 링크를 적어 둔다
        if "thumbMedia" in e or "shotLinks" in e:
            th = e.get("thumbs") or ([e["thumb"]] if e.get("thumb") else [])
            for key in ("thumbMedia", "thumbTitles", "shotLinks"):
                if key not in e:
                    fail("합친 기록에는 %s 가 있어야 합니다: %s" % (key, e["id"]))
                if not isinstance(e[key], list) or len(e[key]) != len(th):
                    fail("%s 길이가 카드 수(%d)와 다릅니다: %s" % (key, len(th), e["id"]))
            for name in e["thumbMedia"]:
                if not isinstance(name, str) or not name.strip():
                    fail("thumbMedia 항목이 비었습니다: %s" % e["id"])
            for t in e["thumbTitles"]:
                if not isinstance(t, str) or not t.strip():
                    fail("thumbTitles 항목이 비었습니다: %s" % e["id"])
            for group in e["shotLinks"]:
                if not isinstance(group, list) or not group:
                    fail("shotLinks 의 카드마다 원문 링크가 있어야 합니다: %s" % e["id"])
                for l in group:
                    if not l.get("label") or not URL.match(str(l.get("url", ""))):
                        fail("shotLinks 링크 오류(%s): %r" % (e["id"], l))
        tags = e.get("tags")
        if not isinstance(tags, list) or len(tags) != 1 or not str(tags[0]).strip():
            fail("tags 는 대표 태그 1개만: %s → %r" % (e["id"], tags))
        if not DATE.match(e["date"]):
            fail("날짜 형식 오류(%s): %r" % (e["id"], e["date"]))
        if e["platform"] not in pids:
            fail("알 수 없는 platform(%s): %s" % (e["id"], e["platform"]))
        for k in ("author", "handle"):
            if k in e and (not isinstance(e[k], str) or not e[k].strip()):
                fail("%s 는 계정 이름 문자열이어야 합니다: %s" % (k, e["id"]))
        if e["platform"] in ("anicent", "promo", "ambassador") and not e.get("author"):
            fail("애닉이엔티·행사·앰배서더 기록에는 author(계정 이름)가 필요합니다: %s" % e["id"])
        if e["platform"] == "ambassador":
            if not isinstance(e.get("brand"), str) or not e["brand"].strip():
                fail("앰배서더 기록에는 brand(브랜드명)가 있어야 합니다: %s" % e["id"])
        if e["platform"] == "magazine" and not isinstance(e.get("magazine"), str):
            fail("잡지 기록에는 magazine(잡지명, 못 정하면 빈 문자열) 키가 있어야 합니다: %s" % e["id"])
        if e["platform"] in ("instagram", "xiaohongshu") and e.get("author"):
            fail("인스타·샤오홍슈는 윤식 본인 계정만 — author 를 두지 않습니다: %s" % e["id"])
        # 유튜브 탭은 매체 영상까지 한데 모은다 — mediaTab 필드는 두지 않는다 (2026-12-26)
        if "mediaTab" in e:
            fail("mediaTab 필드는 쓰지 않습니다(유튜브 하위 매체탭 없음): %s" % e["id"])
        if e.get("time") and not TIME.match(e["time"]):
            fail("time 형식 오류(%s): %r" % (e["id"], e["time"]))
        if e.get("endDate"):
            if not DATE.match(e["endDate"]):
                fail("endDate 형식 오류(%s): %r" % (e["id"], e["endDate"]))
            if e["endDate"] < e["date"]:
                fail("endDate 가 date 보다 빠릅니다(%s): %s < %s" % (e["id"], e["endDate"], e["date"]))
        links = e.get("links")
        if not isinstance(links, list) or not links:
            fail("links 가 비었습니다: %s" % e["id"])
        yt = []
        for l in links:
            m = YT_ID.search(str(l.get("url") or ""))
            if m and m.group(1) not in yt:
                yt.append(m.group(1))
        if len(yt) > 1 and e["id"] not in SERIES_OK:
            fail("게시글에 유튜브 영상이 %d편 달렸습니다(연관 영상 금지 — 본체 한 편만): %s → %r"
                 % (len(yt), e["id"], yt))
        for l in links:
            if not l.get("label"):
                fail("링크 label 없음(%s)" % e["id"])
            if not URL.match(str(l.get("url", ""))):
                fail("링크 주소 오류(%s): %r" % (e["id"], l.get("url")))
        for l in e.get("links") or []:
            if l.get("url") and not l.get("url").startswith("http"):
                fail("링크 주소 오류(%s): %r" % (e["id"], l.get("url")))
        thumbs = list(e.get("thumbs") or [])
        if e.get("thumb") and e["thumb"] not in thumbs:
            thumbs.append(e["thumb"])
        for t in thumbs:
            if not isinstance(t, str) or not t:
                fail("썸네일 경로 오류(%s): %r" % (e["id"], t))
            if t.startswith("assets/") and not (ASSETS / t.split("/", 1)[1]).exists():
                missing.append("%s → %s" % (e["id"], t))
    if missing:
        fail("assets 에 없는 사진 %d개:\n  " % len(missing) + "\n  ".join(missing[:10]))

    # 전신샷(착장 비교) 목록 — looks 의 shot 은 entries 의 thumbs 안에 있어야 한다
    if "looks" in data:
        looks = data["looks"]
        if not isinstance(looks, list) or not looks:
            fail("looks 는 비어 있지 않은 배열이어야 합니다")
        by_id = {e["id"]: e for e in data["entries"]}
        seen = []
        for it in looks:
            for k in ("shot", "id", "date"):
                if not it.get(k):
                    fail("looks 항목에 %s 가 없습니다: %r" % (k, it))
            e = by_id.get(it["id"])
            if not e:
                fail("looks 의 id 를 찾을 수 없습니다: %s" % it["id"])
            if it["shot"] not in (e.get("thumbs") or []):
                fail("looks shot 이 기록 %s 의 사진이 아닙니다: %s" % (it["id"], it["shot"]))
            if it["date"] != e["date"]:
                fail("looks 날짜가 기록과 다릅니다(%s): %s vs %s" % (it["id"], it["date"], e["date"]))
            z = it.get("zoom")
            if z is not None:
                if (not isinstance(z, dict)
                        or not all(isinstance(z.get(k), (int, float)) and not isinstance(z.get(k), bool) for k in ("scale", "x", "y"))
                        or z["scale"] <= 1):
                    fail("looks zoom 은 {scale(>1), x, y} 숫자여야 합니다: %r" % it)
            seen.append(it["shot"])
        dup = sorted({s for s in seen if seen.count(s) > 1})
        if dup:
            fail("looks 에 같은 사진이 여러 번 들어 있습니다: %r" % dup[:3])

    # 🎙 인터뷰 — 게시판 목록(날짜·매체) + 질문/답변 본문 + 원문 링크
    if "interviews" in data:
        ivs = data["interviews"]
        if not isinstance(ivs, list):
            fail("interviews 는 배열이어야 합니다")
        entry_ids = {e["id"] for e in data["entries"]}
        seen_iv = []
        for it in ivs:
            for k in ("id", "date", "outlet", "headline", "links", "type"):
                if not it.get(k):
                    fail("인터뷰 항목에 %s 가 없습니다: %r" % (k, it.get("id")))
            if it["type"] not in ("video", "written"):
                fail("인터뷰 type 은 video(영상)·written(서면): %s → %r" % (it.get("id"), it["type"]))
            if it["type"] == "written" and (not isinstance(it.get("qa"), list) or not it["qa"]):
                fail("서면 인터뷰 Q&A 가 비었습니다: %s" % it["id"])
            if it["type"] == "video" and not it.get("entryId"):
                fail("영상 인터뷰에는 entryId(기록 id)가 필요합니다: %s" % it["id"])
            if it.get("thumb") and not (URL.match(it["thumb"]) or
                    (it["thumb"].startswith("assets/") and (ASSETS / it["thumb"].split("/", 1)[1]).exists())):
                fail("인터뷰 썸네일 경로 오류(%s): %r" % (it["id"], it["thumb"]))
            if it["id"] in seen_iv:
                fail("인터뷰 id 중복: %s" % it["id"])
            seen_iv.append(it["id"])
            if not DATE.match(it["date"]):
                fail("인터뷰 날짜 형식 오류(%s): %r" % (it["id"], it["date"]))
            for qa in (it.get("qa") or []):
                if not isinstance(qa, dict) or not str(qa.get("q", "")).strip() or not str(qa.get("a", "")).strip():
                    fail("인터뷰 Q&A 의 질문·답변이 비었습니다: %s" % it["id"])
            for k in ("issue", "headline", "deck", "byline", "photoNote", "lang"):
                if k in it and (not isinstance(it[k], str) or not it[k].strip()):
                    fail("인터뷰 %s 는 빈 문자열일 수 없습니다: %s" % (k, it["id"]))
            for ph in it.get("photos") or []:
                if not isinstance(ph, str) or not (URL.match(ph) or
                        (ph.startswith("assets/") and ph.lower().endswith((".jpg", ".jpeg", ".png", ".webp")))):
                    fail("인터뷰 사진 경로 오류(%s): %r" % (it["id"], ph))
            for l in it["links"]:
                if not l.get("label") or not URL.match(str(l.get("url", ""))):
                    fail("인터뷰 링크 오류(%s): %r" % (it["id"], l))
            if it.get("entryId") and it["entryId"] not in entry_ids:
                fail("인터뷰가 가리키는 기록이 없습니다(%s): %s" % (it["id"], it["entryId"]))

    for s in data["schedule"]:
        for k in ("date", "title"):
            if not s.get(k):
                fail("schedule 항목에 %s 없음: %r" % (k, s))
        if not DATE.match(s["date"]):
            fail("schedule 날짜 형식 오류: %r" % s["date"])
        if s.get("endDate"):
            if not DATE.match(s["endDate"]):
                fail("schedule endDate 형식 오류: %r" % s["endDate"])
            if s["endDate"] < s["date"]:
                fail("schedule endDate 가 date 보다 빠릅니다: %r" % s)
        if s.get("time") and not TIME.match(str(s["time"])):
            fail("schedule time 형식 오류: %r" % s["time"])
        if "calLabel" in s:
            if not isinstance(s["calLabel"], str) or not s["calLabel"].strip():
                fail("schedule calLabel 이 비었습니다: %r" % s.get("date"))
            if len(s["calLabel"]) > 6:
                fail("schedule calLabel 은 6자 이내(%s): %r" % (s["date"], s["calLabel"]))

    p = data["profile"]
    photo = p.get("photo")
    if photo and photo.startswith("assets/") and not (ASSETS / photo.split("/", 1)[1]).exists():
        fail("프로필 사진이 없습니다: %s" % photo)

    # 🕒 타임라인 종류 필터 — 정거장마다 filter 가 있어야 하고, 없는 이름표는 쓸 수 없다 (2026-12-17)
    route = data.get("route") or {}
    filters = route.get("filters")
    if filters is not None:
        if not isinstance(filters, list) or not filters:
            fail("route.filters 는 비어 있지 않은 배열이어야 합니다")
        if len(filters) != len(set(filters)):
            fail("route.filters 에 같은 이름이 두 번 들어 있습니다: %r" % filters)
        if any(not isinstance(f, str) or not f.strip() for f in filters):
            fail("route.filters 이름이 비었습니다: %r" % filters)
        if filters[0] != "전체":
            fail("route.filters 첫 이름은 '전체' 여야 합니다: %r" % filters)
        names = filters[1:]
        seen_n = []
        for per in route.get("periods", []):
            for st in per.get("stations", []):
                f = st.get("filter")
                if not isinstance(f, str) or f not in names:
                    fail("정거장 %s(%s)의 filter 가 route.filters 에 없습니다: %r"
                         % (st.get("n"), st.get("name"), f))
                # layout 은 지금 grid 하나뿐 — 정거장 안 기록을 한 카드 3열 격자로 까는 표시 (2026-12-18)
                if "layout" in st and st["layout"] != "grid":
                    fail("정거장 %s(%s)의 layout 은 grid 만 쓸 수 있습니다: %r"
                         % (st.get("n"), st.get("name"), st.get("layout")))
                seen_n.append(st.get("n"))
        if len(seen_n) != len(set(seen_n)):
            fail("정거장 n 이 중복되었습니다: %r" % seen_n)

    # 타임라인 정거장 핀(stations)은 실제 정거장 번호만 가리켜야 한다 (2026-12-26 추가 — 시우 아카이브와 같은 검사)
    all_ns = [st.get("n") for per in (data.get("route") or {}).get("periods", []) for st in per.get("stations", [])]
    for e in data["entries"]:
        if "stations" in e:
            pins = e["stations"]
            if (not isinstance(pins, list) or not pins
                    or not all(isinstance(n, int) and not isinstance(n, bool) for n in pins)):
                fail("stations 는 정거장 번호 정수 배열이어야 합니다: %s" % e["id"])
            if len(set(pins)) != len(pins):
                fail("stations 정거장 번호가 중복입니다: %s" % e["id"])
            for pin in pins:
                if pin not in all_ns:
                    fail("기록 %s 의 stations 정거장 번호가 없습니다: %s" % (e["id"], pin))

    for t in data.get("trips", []):
        for k in ("start", "end"):
            if not t.get(k) or not DATE.match(t[k]):
                fail("trips 날짜 오류: %r" % t)


    # 🧩 정거장 고정 박스 — 3칸 규칙과 '빠진 기록 없음' 검사
    check_station_boxes(data, fail)
    return data


def inject(data):
    html = INDEX.read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    if "</script" in payload.lower():
        fail("archive.json 에 </script 문자열이 있어 그대로 심을 수 없습니다")
    new, n = BLOCK.subn(lambda m: m.group(1) + payload + m.group(3), html, count=1)
    if n != 1:
        fail("index.html 에서 오프라인 사본 블록을 찾지 못했습니다")
    if new != html:
        INDEX.write_text(new, encoding="utf-8")
        print("index.html 오프라인 사본 갱신 (%.1f KB)" % (len(payload) / 1024))
    else:
        print("index.html 오프라인 사본 최신 상태")


def main():
    data = load()
    if "--check" not in sys.argv:
        inject(data)
    links = sum(len(e.get("links", [])) for e in data["entries"])
    thumbs = sum(len(e.get("thumbs") or ([] if not e.get("thumb") else [e["thumb"]])) for e in data["entries"])
    dates = [e["date"] for e in data["entries"]]
    counts = {}
    for e in data["entries"]:
        counts[e["platform"]] = counts.get(e["platform"], 0) + 1
    nstations = len([st for p in (data.get("route") or {}).get("periods", []) for st in p.get("stations", [])])
    print(
        "archive.json OK — 기록 %d건 · 사진 %d장 · 링크 %d개 · 일정 %d건 · 전신샷 %d착장 · 타임라인 %d정거장 · 기간 %s ~ %s"
        % (len(data["entries"]), thumbs, links, len(data["schedule"]), len(data.get("looks") or []),
           nstations, min(dates), max(dates))
    )
    print("  " + " · ".join("%s %d" % (k, counts.get(k, 0)) for k in PLATFORMS))


if __name__ == "__main__":
    main()
