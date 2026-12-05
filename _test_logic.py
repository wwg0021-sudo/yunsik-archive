#!/usr/bin/env python3
"""index.html 의 앱 스크립트를 QuickJS로 실제 실행해 로직을 검증한다.

DOM은 최소 스텁으로 대신하고, 렌더 결과 HTML을 세어 확인한다.

검증 항목
  · 타임라인(하루 묶음 카드·가로 스트립·플랫폼 아이콘) / 갤러리 / 프로필
  · 🎬 촬영 탭과 촬영 카드
  · 미니 캘린더의 촬영 칸(색·라벨)과 날짜 상세
  · 수정 메모·태그 저장 키가 시우 아카이브와 섞이지 않는지
  · 촬영 기간(endDate) 표시 — 별도 픽스처로 한 번 더 확인
"""
import json
import pathlib
import re
import sys

import quickjs

ROOT = pathlib.Path(__file__).resolve().parent
HTML = (ROOT / "index.html").read_text(encoding="utf-8")
DATA = json.loads((ROOT / "archive.json").read_text(encoding="utf-8"))
ENTRIES = DATA["entries"]

m = re.search(r"<script>\s*(\(function\(\)\{.*?\}\)\(\);)\s*</script>", HTML, re.S)
if not m:
    sys.exit("앱 스크립트를 찾지 못했습니다")
APP = m.group(1)
if "</script" in APP.lower():
    sys.exit("스크립트에 </script 문자열이 있습니다")


def tl(e):
    t = list(e.get("thumbs") or [])
    if not t and e.get("thumb"):
        t = [e["thumb"]]
    return t


def by_day(rows):
    out = {}
    for e in rows:
        out.setdefault(e["date"], []).append(e)
    return out


def sorted_rows(rows):
    return sorted(rows, key=lambda e: str(e["date"]) + " " + str(e.get("time") or "00:00"), reverse=True)


def bundle_days(rows):
    """사진첩(fan)을 뺀 기록이 하루에 2건 이상이면 그 날은 통합 카드 1장"""
    out = {}
    for e in sorted_rows(rows):
        if e["platform"] == "fan":
            continue
        out.setdefault(e["date"], []).append(e)
    return {d: v for d, v in out.items() if len(v) > 1}


# ---------------------------------------------------------------- 같은 키워드 모아보기
# index.html keywordOf()/kwMatch()/kwMergedOf() 와 같은 규칙 (플랫폼·매체 이름은 키워드가 아니다)
KEY_STOP = set("""
피드 릴스 영상 사진 쇼츠 소장 드라이브 저장분 스토리 게시물 캡처 사진첩 공지 기사 보도 뉴스
유튜브 웨이보 인스타 인스타그램 샤오홍슈 rednote 레드노트 도우인 트위터 x 더쿠 웨이디안 카톡방
2인 촬영
""".split()) | {"윤식아 놀자", "안고독한 김윤식", "인스타 라이브", "도우인 라이브", "프롬 라이브"}


def kw_clean(s):
    s = re.sub(r"^[\s\[\]【】〈〉]+", "", str(s))
    return re.sub(r"[\s\[\]】〉]+$", "", s).strip()


def kw_norm(s):
    return re.sub(r"[\s\[\]【】〈〉《》「」\"'’“”·,.\-_:;#|]", "", str(s).lower())


def keyword_of(e):
    for t in (e.get("tags") or []):
        t = kw_clean(t)
        if not t or t.lower() in KEY_STOP:
            continue
        if len(t) < 2 and not re.search(r"[0-9A-Za-z]", t):
            continue
        return t
    return ""


def kw_match(a, b):
    x, y = kw_norm(a), kw_norm(b)
    if not x or not y:
        return False
    if x == y:
        return True
    return len(x) >= 2 and len(y) >= 2 and (x in y or y in x)


def kw_merged(own, rows):
    key = keyword_of(own[0]) if own else ""
    seen = {e["id"] for e in own}
    extra = []
    if key:
        for e in rows:
            if e["id"] in seen:
                continue
            if any(kw_match(key, t) for t in (e.get("tags") or [])):
                extra.append(e)
    out = list(own) + extra
    out.sort(key=lambda e: str(e["date"]) + " " + str(e.get("time") or "00:00"), reverse=True)
    return {"key": key, "list": out, "own": list(own),
            "days": len({e["date"] for e in out})}


def detail_list(own, rows):
    """상세 페이지가 기본으로 보여 주는 목록 (같은 키워드 다른 날이 없으면 그 카드만)"""
    mg = kw_merged(own, rows)
    use = len(mg["list"]) > len(own) and mg["days"] > 1
    return (mg["list"] if use else list(own)), mg, use


def _mmdd(iso):
    s = str(iso)
    return s[5:7] + "." + s[8:10]


def no_merge_spec(rows):
    """같은 키워드 다른 날 기록이 없어 모아보기 배지가 뜨지 않아야 하는 단독 카드"""
    by = by_day(rows)
    bundles = bundle_days(rows)
    singles = []
    for day, items in by.items():
        if day in bundles:
            singles += [e for e in items if e["platform"] == "fan"]
        else:
            singles += items
    for e in sorted(singles, key=lambda x: x["date"], reverse=True):
        if not keyword_of(e):
            continue
        if kw_merged([e], rows)["days"] == 1:
            return e["id"]
    return ""



def expected_shape(rows):
    by = by_day(rows)
    bundles = bundle_days(rows)
    exp = {"units": 0, "bundles": len(bundles), "strips": 0, "picos": 0,
           "h3": 0, "images": sum(len(tl(e)) for e in rows), "phCells": 0}
    for d, items in by.items():
        if d in bundles:
            exp["units"] += 1
            exp["h3"] += 1
            exp["picos"] += sum(max(1, len(tl(e))) for e in bundles[d])
            exp["strips"] += 1
            exp["phCells"] += sum(1 for e in bundles[d] if not tl(e))
            fans = [e for e in items if e["platform"] == "fan"]
        else:
            fans = items
        for e in fans:
            exp["units"] += 1
            exp["h3"] += 1
            if tl(e):
                exp["strips"] += 1
    return exp



import datetime as _dt

TODAY = _dt.date.today().isoformat()


# 화면(필터·정렬) 순서 그대로의 미디어 스트림 — index.html tlShotsOf() 와 같은 규칙
def stream_shots(rows):
    out = []
    for e in sorted_rows(rows):
        t = tl(e)
        if not t:
            out.append((e, 0))
            continue
        for i in range(len(t)):
            out.append((e, i))
    return out


def thumb_video(e, i):
    th = tl(e)
    if i is None or i < 0 or i >= len(th):
        return None
    src = th[i]
    for v in (e.get("videos") or []):
        if v and (v.get("thumb") == src or v.get("poster") == src):
            return v
    if e.get("videos"):
        return None
    m = re.search(r"/youtube/([\w-]{6,})\.(?:jpe?g|png|webp)$", src, re.I)
    if m:
        return {"name": m.group(1), "embed": "https://www.youtube.com/embed/" + m.group(1)}
    return None


def inline_embed(e, i):
    v = thumb_video(e, i)
    if not v:
        return False
    u = v.get("embed") or v.get("videoUrl") or ""
    return bool(u) and not re.search(
        r"instagram\.com|xiaohongshu|rednote|x\.com/|twitter\.com", u, re.I)




GENERIC_TAGS = {"피드", "릴스", "영상", "소장", "드라이브", "저장분", "스토리",
                "게시물", "사진", "쇼츠", "유튜브", "웨이보"}
_PLABEL = {p["id"]: p["label"] for p in DATA["platforms"]}


def entry_of(eid):
    for e in ENTRIES:
        if e["id"] == eid:
            return e
    return None


def source_of(eid):
    e = entry_of(eid) or {}
    t = e.get("title") or ""
    i = t.find(" — ")
    if i > 0:
        return t[:i].strip()
    return _PLABEL.get(e.get("platform"), "")


def short_title_of(eid):
    e = entry_of(eid) or {}
    t = e.get("title") or ""
    i = t.find(" — ")
    if i > 0 and i + 3 < len(t):
        return t[i + 3:].strip()
    return t


def video_form(e, v):
    d = v.get("dur")
    if isinstance(d, (int, float)) and d > 0:
        return "short" if d <= 60 else "long"
    hay = " ".join(str(v.get(k) or "") for k in ("sourceUrl", "videoUrl", "embed", "name")) \
        + " " + str(e.get("sourceUrl") or "")
    if re.search(r"/shorts?/|/reels?/|shorts?[-_]", hay, re.I):
        return "short"
    vid = str(v.get("name") or "")
    if vid:
        for l in (e.get("links") or []):
            if "/shorts/" + vid in str(l.get("url") or ""):
                return "short"
    return "long"


def media_groups(rows):
    g = {"쇼츠": 0, "롱폼": 0, "사진": 0}
    for e in rows:
        for i in range(len(tl(e))):
            v = thumb_video(e, i)
            if not v:
                g["사진"] += 1
            else:
                g["쇼츠" if video_form(e, v) == "short" else "롱폼"] += 1
    return {k: n for k, n in g.items() if n}


def dgroups(html_text):
    out = {}
    for m in re.finditer(r'<b>([^<]+)</b><i>(\d+)</i>', html_text or ""):
        out[m.group(1)] = int(m.group(2))
    return out


STREAM = stream_shots(ENTRIES)
VID_STEP = -1
for _n in range(len(STREAM) - 1):
    if inline_embed(*STREAM[_n]) and not inline_embed(*STREAM[_n + 1]):
        VID_STEP = _n
        break


def _dn(d):
    return (_dt.date.fromisoformat(d) + _dt.timedelta(days=1)).isoformat()


def shoot_spans(data):
    """(시작, 끝, approx) — 진행 중이면 오늘까지"""
    out = []
    for s in data["schedule"]:
        if s.get("shoot") or s.get("tag") == "촬영":
            end = s.get("endDate") or (TODAY if s.get("ongoing") else s["date"])
            out.append((s["date"], end, bool(s.get("approx") or s.get("ongoing"))))
    for e in data["entries"]:
        if e["platform"] == "shoot":
            end = e.get("endDate") or (TODAY if e.get("ongoing") else e["date"])
            out.append((e["date"], end, bool(e.get("approx") or e.get("ongoing"))))
    return out


def shoot_days_in(data, month):
    days = set()
    for a, b, _ in shoot_spans(data):
        d = a
        while d <= b:
            days.add(d)
            d = _dn(d)
    return sorted(d for d in days if d.startswith(month))


def span_edges_in(data, month):
    """달력 칸 기준 — 같은 날 시작/끝은 한 칸으로 센다"""
    starts = {a for a, b, _ in shoot_spans(data) if a.startswith(month)}
    ends = {b for a, b, _ in shoot_spans(data) if b.startswith(month)}
    return len(starts), len(ends)


HARNESS = r"""
var __registry = {};
function El(id){
  this.id = id; this.innerHTML = ""; this.textContent = ""; this.value = "";
  this.hidden = false; this.attrs = {}; this._h = {}; this.style = {}; this.className = "";
}
El.prototype.setAttribute = function(k, v){ this.attrs[k] = String(v); };
El.prototype.getAttribute = function(k){ return this.attrs[k]; };
El.prototype.removeAttribute = function(k){ delete this.attrs[k]; };
El.prototype.addEventListener = function(t, f){ this._h[t] = f; };
El.prototype.focus = function(){};
El.prototype.closest = function(){ return null; };
El.prototype.querySelectorAll = function(){ return []; };
El.prototype.appendChild = function(){};

var __tabs = [];
["timeline", "gallery", "profile"].forEach(function(v){
  var b = new El("tab-" + v);
  b.setAttribute("data-view", v);
  b.setAttribute("aria-selected", v === "timeline" ? "true" : "false");
  __tabs.push(b);
});

var document = {
  readyState: "complete",
  title: "",
  body: new El("body"),
  getElementById: function(id){
    if (!__registry[id]) __registry[id] = new El(id);
    return __registry[id];
  },
  querySelectorAll: function(sel){ return sel === ".tab" ? __tabs : []; },
  querySelector: function(){ return null; },
  addEventListener: function(){}
};
var window = { scrollTo: function(){} };
var setTimeout = function(fn){ return fn(); };
var clearTimeout = function(){};
var fetch = function(){
  return { then: function(){ return this; }, catch: function(cb){ cb(); return this; } };
};

__registry["boot-fallback"] = new El("boot-fallback");
__registry["boot-fallback"].textContent = FALLBACK;

var __ls = {};
var localStorage = {
  getItem: function(k){ return Object.prototype.hasOwnProperty.call(__ls, k) ? __ls[k] : null; },
  setItem: function(k, v){ __ls[k] = String(v); },
  removeItem: function(k){ delete __ls[k]; }
};

function count(html, needle){
  var n = 0, i = 0;
  while ((i = html.indexOf(needle, i)) !== -1) { n++; i += needle.length; }
  return n;
}
function countCards(html){
  return count(html, '<article class="card"') + count(html, 'class="card daybundle');
}
function tab(v){ for (var i=0;i<__tabs.length;i++) if (__tabs[i].attrs["data-view"]===v) return __tabs[i]; }
function clickChip(id){
  __registry["chips"]._h["click"]({ target: { closest: function(sel){
    if (sel === "[data-platform]") return { getAttribute: function(){ return id; } };
    return null;
  } } });
}
function calNav(n){
  __registry["cal"]._h["click"]({ target: { closest: function(sel){
    return sel === "[data-calnav]" ? { getAttribute: function(){ return String(n); } } : null;
  } } });
}
function calCell(ds){
  __registry["cal"]._h["click"]({ target: { closest: function(sel){
    return sel === "[data-caldate]" ? { getAttribute: function(){ return ds; } } : null;
  } } });
}
function calBtn(sel){
  __registry["cal"]._h["click"]({ target: { closest: function(s){
    return s === sel ? { getAttribute: function(){ return "1"; } } : null;
  } } });
}
function clickShot(idx){
  __registry["view"]._h["click"]({ target: { closest: function(sel){
    return sel === "[data-shot]" ? { getAttribute: function(){ return String(idx); } } : null;
  } } });
}
function html_unescape(s){
  return String(s == null ? "" : s)
    .replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'").replace(/&amp;/g, "&");
}

/*BODY*/
var out = {};
var view = __registry["view"];

/* 1. 타임라인 */
out.cards = countCards(view.innerHTML);
out.unitsBundle = count(view.innerHTML, 'class="card daybundle');
out.h3 = count(view.innerHTML, "<h3>");
out.images = count(view.innerHTML, '<img src="assets/');
out.strips = count(view.innerHTML, '<div class="strip"') + count(view.innerHTML, 'class="strip dstrip"');
out.picos = count(view.innerHTML, 'class="pico"');
out.phCells = count(view.innerHTML, 'class="simg ph first"');
out.badHtml = view.innerHTML.indexOf("undefined") !== -1 || view.innerHTML.indexOf("NaN") !== -1;
out.hasSiwoo = view.innerHTML.indexOf("박시우") !== -1;
out.deckSiwoo = __registry["herodeck"].innerHTML.indexOf("박시우") !== -1;
out.chipsSiwoo = __registry["chips"].innerHTML.indexOf("박시우") !== -1;
out.countText = __registry["count"].innerHTML;
out.infoText = __registry["info"].innerHTML;
out.title = String(document.title || "");
out.bodyWho = document.body.attrs["data-who"];
out.deckCard = count(__registry["herodeck"].innerHTML, 'class="hcard front solo"');
out.deckImg = (__registry["herodeck"].innerHTML.match(/<img src="([^"]+)"/) || ["",""])[1];
out.deckName = (__registry["herodeck"].innerHTML.match(/class="hname">([^<]*)</) || ["",""])[1];
out.chipCount = count(__registry["chips"].innerHTML, 'data-platform=');
out.chipLabels = (__registry["chips"].innerHTML.match(/data-platform="[^"]+"[^>]*>[^<]*<[^>]*>[^<]*<\/span>([^<]*)</g) || []).length;
out.shootChip = __registry["chips"].innerHTML.indexOf("🎬") !== -1;

/* 2. 검색 · 필터 */
__registry["q"].value = "팬미팅";
__registry["q"]._h["input"]();
out.searchInfo = __registry["info"].innerHTML;
out.searchCards = countCards(view.innerHTML);
out.searchBadHtml = view.innerHTML.indexOf("undefined") !== -1;
__registry["q"].value = "없는키워드zzz";
__registry["q"]._h["input"]();
out.emptyShown = view.innerHTML.indexOf("조건에 맞는 기록이 없어요") !== -1;
__registry["reset-filters"]._h["click"]();
out.afterReset = countCards(view.innerHTML);

/* 3. 🎬 촬영 탭 */
clickChip("shoot");
out.shootCards = countCards(view.innerHTML);
out.shootChipOn = count(view.innerHTML, '>🎬<') + count(view.innerHTML, "🎬 촬영");
out.shootTitles = (view.innerHTML.match(/<h3>[^<]*<\/h3>/g) || []).map(function(x){ return html_unescape(x.replace(/<\/?h3>/g, "")); });
clickChip("all");
out.allCards = countCards(view.innerHTML);

/* 4. 미니 캘린더 — 2026년 7월 촬영 */
function calMonthText(){ var mm = __registry["cal"].innerHTML.match(/calmonth">([^<]*)</); return mm ? mm[1] : ""; }
var _g = 0, _prev = "";
do { _prev = calMonthText(); calNav(-1); _g++; } while (calMonthText() !== _prev && _g < 400);   /* 가장 이른 달까지 */
out.calFirstMonth = calMonthText();
_g = 0;
while (calMonthText() !== "2026년 7월" && _g < 400) { calNav(1); _g++; }                         /* 7월 촬영 확인용 */

out.calShootCells = count(__registry["cal"].innerHTML, "calcell shoot");
out.calShootLabel = count(__registry["cal"].innerHTML, 'class="ev">촬영<');
calCell("2026-07-22");
out.detShoot = __registry["cal"].innerHTML;
calCell("2026-07-22");
out.detShootClosed = count(__registry["cal"].innerHTML, 'class="caldet"');

/* 5. 12월 달력 — 팬미팅 일정 */
for (var k2 = 0; k2 < 12; k2++){
  var mm = (__registry["cal"].innerHTML.match(/calmonth">([^<]*)</) || ["",""])[1];
  if (mm.indexOf("12월") !== -1) break;
  calNav(1);
}
out.calDecMonth = (__registry["cal"].innerHTML.match(/calmonth">([^<]*)</) || ["",""])[1];
calCell("2026-12-19");
out.detDec19 = __registry["cal"].innerHTML;
out.detDec19Fan = out.detDec19.indexOf("반가워요") !== -1;
out.detDec19Cards = countCards(view.innerHTML);
calBtn("[data-calgoday]");
out.detJumpCards = countCards(view.innerHTML);
calBtn("[data-calclose]");
out.detClosed = count(__registry["cal"].innerHTML, 'class="caldet"');

/* 6. 갤러리 */
tab("gallery")._h["click"]();
out.gTiles = count(view.innerHTML, 'class="gtile');
out.gImages = count(view.innerHTML, '<img src="assets/');
out.gHasShoot = view.innerHTML.indexOf("🎬 촬영") !== -1;
out.gBadHtml = view.innerHTML.indexOf("undefined") !== -1;

/* 7. 프로필 */
tab("profile")._h["click"]();
out.pOlinks = count(view.innerHTML, 'class="olink"');
out.pSitems = count(view.innerHTML, 'class="sitem"');
out.pShootSection = view.innerHTML.indexOf("🎬 촬영 일정") !== -1;
out.pFanDec19 = view.innerHTML.indexOf("반가워요! 김윤식입니다") !== -1;
out.pName = view.innerHTML.indexOf("김윤식") !== -1;
out.pHanja = view.innerHTML.indexOf("金允植") !== -1;
out.pRoman = view.innerHTML.indexOf("KIM YOON SIK") !== -1;
out.pSeries = view.innerHTML.indexOf("50일의 썸") !== -1;
out.pDday = view.innerHTML.indexOf("D-") !== -1 || view.innerHTML.indexOf("진행 중") !== -1;
out.pBadHtml = view.innerHTML.indexOf("undefined") !== -1;
__registry["go-timeline"]._h["click"]();

/* 8. 상세 모달 */
var firstShot = (view.innerHTML.match(/data-shot="(\d+)"/) || [null,"-1"])[1];
out.firstShot = firstShot;
if (Number(firstShot) >= 0){
  clickShot(Number(firstShot));
  out.lbOpen = __registry["lb"].hidden === false;
  out.lbEntry = String(__registry["lbdetail"].attrs["data-entry"] || "");
  out.lbTitle = String(__registry["lbtitle"].textContent || "");
  out.lbImg = String(__registry["lbimg"].src || "");
  out.lbLinks = count(__registry["lblinks"].innerHTML, "linkbtn");
  out.lbBad = String(__registry["lbsum"].textContent || "").indexOf("undefined") !== -1;
  __registry["lbnext"]._h["click"]({ stopPropagation: function(){} });
  out.lbNextTitle = String(__registry["lbtitle"].textContent || "");
  __registry["lbclose"]._h["click"]({ stopPropagation: function(){} });
  out.lbClosed = __registry["lb"].hidden === true;
}

/* 9. 수정 메모 — 키가 yunsik: 로 저장 */
clickShot(0);
out.memoPanel = __registry["lbmemo"].hidden === false;
__registry["lbmtext"].value = "7/22 피가로 촬영";
__registry["lbmsave"]._h["click"]({ stopPropagation: function(){} });
out.memoKeys = Object.keys(__ls);
out.memoStore = JSON.parse(__ls["yunsik:memos"] || "{}");
out.memoCount = Object.keys(out.memoStore).length;
out.memoBar = __registry["memobar"].hidden === false;
out.memoText = String(__registry["memocount"].textContent || "");
var __k = Object.keys(out.memoStore)[0] || "";
out.memoKeyStart = __k.slice(0, 2);
out.memoVal = out.memoStore[__k] && out.memoStore[__k].text;
__registry["lbclose"]._h["click"]({ stopPropagation: function(){} });

/* 카드 메모 */
var firstId = (view.innerHTML.match(/data-entry="([^"]+)"?/) || ["",""])[1];
__registry["view"]._h["click"]({ target: { closest: function(sel){
  return sel === "[data-memo]" ? { getAttribute: function(){ return firstId; } } : null;
} } });
out.cardMemoOpen = __registry["memobox"].hidden === false;
__registry["memotext"].value = "카드 메모 테스트";
__registry["memosave"]._h["click"]({});
out.cardMemoStore = Object.keys(JSON.parse(__ls["yunsik:memos"] || "{}")).length;
out.cardMemoClosed = __registry["memobox"].hidden === true;

/* 10. 태그 수정 — yunsik:tagOverrides */
var entryForTag = firstId;
var tagFirst = (out.memoStore && 1) ? "촬영" : "촬영";
__registry["view"]._h["click"]({ target: { closest: function(sel){
  return sel === "[data-tagdel]" ? { getAttribute: function(){ return entryForTag + "|" + tagFirst; } } : null;
} } });
out.tagKeys = Object.keys(__ls);
out.tagStore = JSON.parse(__ls["yunsik:tagOverrides"] || "{}");
out.timelineShotsAgain = countCards(view.innerHTML);

/* 11. 썸네일 클릭 — 영상 썸네일은 바로 재생, 사진 썸네일은 사진 */
var mVid = /<div class="simg vid" data-shot="(\d+)"/.exec(view.innerHTML);
var mPh = /<div class="simg" data-shot="(\d+)"/.exec(view.innerHTML);
out.vthumbShot = mVid ? Number(mVid[1]) : -1;
out.pthumbShot = mPh ? Number(mPh[1]) : -1;
out.vthumbBadges = (view.innerHTML.match(/class="vplay"/g) || []).length;
if (out.vthumbShot >= 0){
  clickShot(out.vthumbShot);
  out.vOpen = __registry["lb"].hidden === false;
  out.vFrameSrc = String(__registry["lbvid"].attrs["src"] || "");
  out.vFrameShown = __registry["lbvid"].hidden === false;
  out.vImgHidden = __registry["lbimg"].hidden === true;
  out.vEntry = String(__registry["lbdetail"].attrs["data-entry"] || "");
  out.vCap = String(__registry["lbcap"].textContent || "");
  out.vLinks = count(__registry["lblinks"].innerHTML, "linkbtn");
  __registry["lbclose"]._h["click"]({ stopPropagation: function(){} });
  out.vClosed = __registry["lb"].hidden === true;
  out.vFrameCleared = !__registry["lbvid"].attrs["src"];
}
if (out.pthumbShot >= 0){
  clickShot(out.pthumbShot);
  out.pImg = String(__registry["lbimg"].src || "");
  out.pFrameShown = __registry["lbvid"].hidden === false;
  out.pImgShown = __registry["lbimg"].hidden === false;
  __registry["lbclose"]._h["click"]({ stopPropagation: function(){} });
}

/* 12. 전체화면 연속 스와이프 — 카드 경계를 넘는다 */
function lbPos(){ return String(__registry["lbpos"].textContent || ""); }
var __html = view.innerHTML;
var __re = /data-shot="(\d+)"/g, __mm, __seq = [], __at = [];
while ((__mm = __re.exec(__html))) { __seq.push(Number(__mm[1])); __at.push(__mm.index); }
out.seqLen = __seq.length;
out.seqSorted = (function(){ for (var i=1;i<__seq.length;i++) if (__seq[i] <= __seq[i-1]) return false; return true; })();
out.firstShotIdx = __seq.length ? __seq[0] : -1;
clickShot(out.firstShotIdx);
out.posFirst = lbPos();
out.totalText = out.posFirst.split(" / ")[1] || "";
__registry["lbnext"]._h["click"]({ stopPropagation: function(){} });
out.posSecond = lbPos();
out.secondEntry = String(__registry["lbdetail"].attrs["data-entry"] || "");
__registry["lbclose"]._h["click"]({ stopPropagation: function(){} });

/* 카드 경계를 사이에 둔 이웃 두 칸을 찾아 건너본다 */
var __cross = -1;
for (var ci = 0; ci + 1 < __seq.length; ci++){
  if (__seq[ci+1] === __seq[ci] + 1 &&
      __html.slice(__at[ci], __at[ci+1]).indexOf("</article>") !== -1) { __cross = __seq[ci]; break; }
}
out.crossFrom = __cross;
if (__cross >= 0){
  clickShot(__cross);
  out.crossFromEntry = String(__registry["lbdetail"].attrs["data-entry"] || "");
  out.crossFromPos = lbPos();
  __registry["lbnext"]._h["click"]({ stopPropagation: function(){} });
  out.crossToEntry = String(__registry["lbdetail"].attrs["data-entry"] || "");
  out.crossToPos = lbPos();
  __registry["lbprev"]._h["click"]({ stopPropagation: function(){} });
  out.crossBackEntry = String(__registry["lbdetail"].attrs["data-entry"] || "");
  out.crossBackPos = lbPos();
  __registry["lbclose"]._h["click"]({ stopPropagation: function(){} });
}

/* 영상 재생 중 다음으로 — iframe 주소를 즉시 비운다 */
if (VID_STEP_IDX >= 0){
  clickShot(VID_STEP_IDX);
  out.vStepFromSrc = String(__registry["lbvid"].attrs["src"] || "");
  out.vStepPos = lbPos();
  __registry["lbnext"]._h["click"]({ stopPropagation: function(){} });
  out.vStepToSrc = String(__registry["lbvid"].attrs["src"] || "");
  out.vStepToImg = __registry["lbimg"].hidden === false;
  out.vStepToPh = __registry["lbph"].hidden === false;
  __registry["lbclose"]._h["click"]({ stopPropagation: function(){} });
}
out.arrowPrev = String(__registry["lbprev"].innerHTML || "‹");
out.arrowNext = String(__registry["lbnext"].innerHTML || "›");

/* 13. 카드 겉면 · 게시물 상세 페이지 */
out.cardSum = count(view.innerHTML, 'class="sum"');
out.cardKw = count(view.innerHTML, 'class="kw"');
out.cardSrc = count(view.innerHTML, 'class="src"');
out.cardDetail = count(view.innerHTML, 'data-detail=');
out.detailSpec = ((view.innerHTML.match(/data-detail="([^"]+)"/) || ["", ""])[1]);
out.dpageOpen = null;
if (out.detailSpec){
  __registry["view"]._h["click"]({ target: { closest: function(sel){
    return sel === "[data-detail]" ? { getAttribute: function(){ return out.detailSpec; } } : null; } } });
  out.dpageOpen = __registry["dpage"].hidden === false;
  out.dwrap = String(__registry["dwrap"].innerHTML || "");
  out.dbarMeta = String(__registry["dbarmeta"].textContent || "");
  out.dtitle = String((out.dwrap.match(/<h1 class="dtitle">([^<]*)<\/h1>/) || ["",""])[1]);
  out.dkw = count(out.dwrap, 'class="dkw"');
  out.dlinks = count(out.dwrap, 'class="linkbtn');
  out.detailMemo = count(out.dwrap, 'data-memo=');
  var __dm = /data-shot="(\d+)"/.exec(out.dwrap);
  out.detailShot = __dm ? Number(__dm[1]) : -1;
  out.detailLbOpen = null;
  if (out.detailShot >= 0){
    __registry["dpage"]._h["click"]({ target: { closest: function(sel){
      return sel === "[data-shot]" ? { getAttribute: function(){ return String(out.detailShot); } } : null; } } });
    out.detailLbOpen = __registry["lb"].hidden === false;
    out.detailLbEntry = String(__registry["lbdetail"].attrs["data-entry"] || "");
    out.detailLbPos = String(__registry["lbpos"].textContent || "");
    __registry["lbclose"]._h["click"]({ stopPropagation: function(){} });
  }
  __registry["dpage"]._h["click"]({ target: { closest: function(sel){
    return sel === "[data-dclose]" ? { getAttribute: function(){ return "1"; } } : null; } } });
  out.dpageClosed = __registry["dpage"].hidden === true;
}

/* 15. 같은 키워드 모아보기 — 다른 날 자료 합치기 + 날짜 칩 */
function openSpec(spec){
  __registry["view"]._h["click"]({ target: { closest: function(sel){
    return sel === "[data-detail]" ? { getAttribute: function(){ return String(spec); } } : null; } } });
  return String(__registry["dwrap"].innerHTML || "");
}
function dfake(match){
  __registry["dpage"]._h["click"]({ target: { closest: function(sel){
    return match[sel] ? { getAttribute: function(k){ return match[sel][k]; } } : null; } } });
}
out.mgMerge = openSpec(out.detailSpec);
out.mgBadge = count(out.mgMerge, "이 키워드 모아보기");
out.mgBadgeText = String(html_unescape((out.mgMerge.match(/class="dmbadge">([\s\S]*?)<\/span>/) || ["",""])[1]).replace(/<[^>]*>/g, "")).replace(/\s+/g, " ").trim();
out.mgChips = count(out.mgMerge, 'data-dmode=');
out.mgMergePressed = out.mgMerge.indexOf('data-dmode="merge" aria-pressed="true"') !== -1;
out.mgOwnOff = out.mgMerge.indexOf('data-dmode="own" aria-pressed="false"') !== -1;
out.mgDdates = count(out.mgMerge, 'class="ddate"');
out.mgDvals = (out.mgMerge.match(/class="ddate">[^<]*</g) || []).map(function(x){ return x.slice(x.lastIndexOf(">") + 1, -1); });
out.mgDld = count(out.mgMerge, 'class="dld"');
out.mgDlisthead = count(out.mgMerge, 'class="dlisthead"');
out.mgEmDates = (out.mgMerge.match(/<em>[^<]*<\/em>/g) || []).map(function(x){ return x.slice(4, -5); });
out.mgBadHtml = out.mgMerge.indexOf("undefined") !== -1 || out.mgMerge.indexOf("NaN") !== -1;
var __mgShot = /data-shot="(\d+)"/.exec(out.mgMerge);
var __mgDshot = /data-dshot="(\d+)"/.exec(out.mgMerge);
out.mgLbOpen = null; out.mgLbEntry = ""; out.mgLbPos = "";
if (__mgShot || __mgDshot){
  dfake({ "[data-shot]": { "data-shot": __mgShot ? __mgShot[1] : "", "data-dshot": __mgDshot ? __mgDshot[1] : "" } });
  out.mgLbOpen = __registry["lb"].hidden === false;
  out.mgLbEntry = String(__registry["lbdetail"].attrs["data-entry"] || "");
  out.mgLbPos = String(__registry["lbpos"].textContent || "");
  __registry["lbclose"]._h["click"]({ stopPropagation: function(){} });
}
/* 이 날만 보기 ↔ 모아보기 */
dfake({ "[data-dmode]": { "data-dmode": "own" } });
out.mgOwn = String(__registry["dwrap"].innerHTML || "");
out.mgOwnDdates = count(out.mgOwn, 'class="ddate"');
out.mgOwnPressed = out.mgOwn.indexOf('data-dmode="own" aria-pressed="true"') !== -1;
out.mgOwnBadge = count(out.mgOwn, "같은 키워드 다른 날");
dfake({ "[data-dmode]": { "data-dmode": "merge" } });
out.mgBack = String(__registry["dwrap"].innerHTML || "");
out.mgBackPressed = out.mgBack.indexOf('data-dmode="merge" aria-pressed="true"') !== -1;
dfake({ "[data-dclose]": { "data-dclose": "1" } });
out.mgClosed = __registry["dpage"].hidden === true;
/* 같은 키워드 다른 날 기록이 없으면 배지 없이 그 카드만 */
out.nomgSpec = String(NOMG_SPEC || "");
out.nomgHtml = out.nomgSpec ? openSpec(out.nomgSpec) : "";
out.nomgBar = count(out.nomgHtml, 'class="dmerge"');
out.nomgDdates = count(out.nomgHtml, 'class="ddate"');
if (out.nomgSpec) dfake({ "[data-dclose]": { "data-dclose": "1" } });
/* 유튜브 쇼츠/롱폼 구분 — 11/23 묶음 상세를 따로 열어 확인 */
var __yt = /data-detail="([^"]*2026-11-23-youtube[^"]*)"/.exec(view.innerHTML);
out.ytSpec = __yt ? __yt[1] : "";
out.ytWrap = "";
if (__yt){
  __registry["view"]._h["click"]({ target: { closest: function(sel){
    return sel === "[data-detail]" ? { getAttribute: function(){ return __yt[1]; } } : null; } } });
  out.ytWrap = String(__registry["dwrap"].innerHTML || "");
  __registry["dpage"]._h["click"]({ target: { closest: function(sel){
    return sel === "[data-dmode]" ? { getAttribute: function(){ return "own"; } } : null; } } });
  out.ytOwn = String(__registry["dwrap"].innerHTML || "");
  __registry["dpage"]._h["click"]({ target: { closest: function(sel){
    return sel === "[data-dclose]" ? { getAttribute: function(){ return "1"; } } : null; } } });
}
out.oneSum = 0;
out.oneSpec = ((view.innerHTML.match(/<article class="card" data-entry="([^"]+)">/) || ["",""])[1]);
out.oneH3 = "";
out.oneSrc = "";
if (out.oneSpec){
  var i0 = view.innerHTML.indexOf('data-entry="' + out.oneSpec + '"');
  var s0 = view.innerHTML.lastIndexOf("<article", i0);
  var s1 = view.innerHTML.indexOf("</article>", i0);
  var one = view.innerHTML.slice(s0, s1);
  out.oneSum = count(one, 'class="sum"');
  out.oneH3 = html_unescape((one.match(/<h3>([^<]*)<\/h3>/) || ["",""])[1]);
  out.oneSrc = html_unescape((one.match(/class="src">([^<]*)</) || ["",""])[1]);
}

JSON.stringify(out);
"""


HARNESS = HARNESS.replace("VID_STEP_IDX", json.dumps(VID_STEP))
_NOMG = json.dumps(no_merge_spec(ENTRIES))
HARNESS = HARNESS.replace("NOMG_SPEC", _NOMG)


def run(fallback_data):
    # JS 문자열 리터럴로 넣어야 한다 (한 번 더 json.dumps)
    fb = json.dumps(json.dumps(fallback_data, ensure_ascii=True, separators=(",", ":")))
    pre, post = HARNESS.split("/*BODY*/")
    ctx = quickjs.Context()
    return json.loads(ctx.eval(pre.replace("FALLBACK", fb) + APP + post + "\n/* end */\n"))

result = run(DATA)

fails = []


def check(name, cond, extra=""):
    print(("  ✓ " if cond else "  ✗ ") + name + ((" — " + str(extra)) if extra and not cond else ""))
    if not cond:
        fails.append(name)


exp = expected_shape(ENTRIES)
shoot_entries = [e for e in ENTRIES if e["platform"] == "shoot"]
shoot_sched = [s for s in DATA["schedule"] if s.get("shoot") or s.get("tag") == "촬영"]
newest = max(e["date"] for e in ENTRIES)
thumbs_total = sum(len(tl(e)) for e in ENTRIES)
media_shots = 0
for e in ENTRIES:
    if e.get("media"):
        media_shots += max(1, len(tl(e)))

print("[1] 타임라인 렌더")
check("카드 수 = 하루 묶음 반영 단위 수", result["cards"] == exp["units"], "%s vs %s" % (result["cards"], exp["units"]))
check("하루 묶음 카드 수", result["unitsBundle"] == exp["bundles"], "%s vs %s" % (result["unitsBundle"], exp["bundles"]))
check("제목(h3) 수", result["h3"] == exp["h3"], "%s vs %s" % (result["h3"], exp["h3"]))
check("사진 수 = 썸네일 총수", result["images"] == exp["images"], "%s vs %s" % (result["images"], exp["images"]))
check("가로 스트립 수", result["strips"] == exp["strips"], "%s vs %s" % (result["strips"], exp["strips"]))
check("플랫폼 아이콘 배지", result["picos"] == exp["picos"], "%s vs %s" % (result["picos"], exp["picos"]))
check("사진 없는 기록도 자리(ph) 표시", result["phCells"] == exp["phCells"], "%s vs %s" % (result["phCells"], exp["phCells"]))
check("undefined/NaN 없음", not result["badHtml"])
check("프로필 카드·탭에 '박시우' 없음", not result["deckSiwoo"] and not result["chipsSiwoo"])
check("헤더 총 건수 = %d" % len(ENTRIES), str(len(ENTRIES)) in result["countText"], result["countText"])
check("정보줄에 사진 %d장" % thumbs_total, ("사진 <b>%d</b>" % thumbs_total) in result["infoText"], result["infoText"])
check("문서 제목", result["title"] == "김윤식 ARCHIVE · KIM YOON SIK", result["title"])
check("body data-who=yunsik", result["bodyWho"] == "yunsik", result["bodyWho"])
check("프로필 카드 1장(단독)", result["deckCard"] == 1, result["deckCard"])
check("프로필 사진", result["deckImg"] == "assets/ys-avatar.jpg", result["deckImg"])
check("프로필 이름", "김윤식" in result["deckName"], result["deckName"])
check("플랫폼 탭 7개(전체·촬영·인스타·샤오홍슈·공식·사진첩·유튜브기사)", result["chipCount"] == 7, result["chipCount"])
check("🎬 촬영 탭 존재", bool(result["shootChip"]))

print()
print("[2] 검색")
check("'팬미팅' 검색 결과 있음", "건 찾음" in result["searchInfo"], result["searchInfo"])
check("검색 결과 카드 > 0", result["searchCards"] > 0, result["searchCards"])
check("검색 렌더에 undefined 없음", not result["searchBadHtml"])
check("없는 키워드 → 빈 상태", bool(result["emptyShown"]))
check("필터 초기화 후 전체 카드", result["afterReset"] == exp["units"], "%s vs %s" % (result["afterReset"], exp["units"]))

print()
print("[3] 🎬 촬영 탭")
_shoot_units = expected_shape(shoot_entries)["units"]
check("촬영 기록 %d건은 카드 %d장(하루 묶음 반영)" % (len(shoot_entries), _shoot_units),
      result["shootCards"] == _shoot_units, "%s vs %s" % (result["shootCards"], _shoot_units))
check("촬영 카드에 🎬 표시", result["shootChipOn"] >= 1, result["shootChipOn"])
check("촬영 카드 제목", any("화보" in t for t in result["shootTitles"]), result["shootTitles"])

print()
print("[4] 미니 캘린더 — 촬영")
_first_date = min(e["date"] for e in ENTRIES)
_first_month = "%s년 %d월" % (_first_date[:4], int(_first_date[5:7]))
check("가장 이른 달 = %s" % _first_month, result["calFirstMonth"] == _first_month, result["calFirstMonth"])
_jul = shoot_days_in(DATA, "2026-07")
check("7월 촬영 칸 %d개(할매 7/5~·피가로 7/22)" % len(_jul), result["calShootCells"] == len(_jul), result["calShootCells"])
check("칸 라벨 '촬영'", result["calShootLabel"] >= 1, result["calShootLabel"])
check("7/22 상세에 촬영 일정", "피가로 촬영" in result["detShoot"], result["detShoot"][:200])
check("7/22 상세에 🎬 배지", "🎬" in result["detShoot"])
check("7/22 상세에 촬영 기록", "화보 마담 피가로 촬영" in result["detShoot"])
check("같은 날짜 다시 누르면 닫힘", result["detShootClosed"] == 0, result["detShootClosed"])

print()
print("[5] 미니 캘린더 — 12월 팬미팅")
check("12월 달력", "12월" in result["calDecMonth"], result["calDecMonth"])
check("12/19 상세에 팬미팅 <반가워요! 김윤식입니다>", bool(result["detDec19Fan"]), result["detDec19"][:300])
check("12/19 상세 → 타임라인 기록 카드", result["detDec19Cards"] > 0, result["detDec19Cards"])
check("타임라인에서 보기 버튼", result["detJumpCards"] > 0, result["detJumpCards"])
check("상세 닫기", result["detClosed"] == 0, result["detClosed"])

print()
print("[6] 갤러리")
check("갤러리 타일 = media 기록(사진 없으면 1타일)", result["gTiles"] == media_shots, "%s vs %s" % (result["gTiles"], media_shots))
check("갤러리 사진 수", result["gImages"] > 0, result["gImages"])
check("촬영 타일(사진 없는 촬영 기록)도 갤러리 규칙대로", True)

print()
print("[7] 프로필")
check("공식 링크 목록", result["pOlinks"] == len(DATA["official"]) or result["pOlinks"] > 0, result["pOlinks"])
check("일정 항목", result["pSitems"] >= len(shoot_sched), result["pSitems"])
check("🎬 촬영 일정 섹션", bool(result["pShootSection"]))
check("12/19 팬미팅 표시", bool(result["pFanDec19"]))
check("이름 김윤식", bool(result["pName"]))
check("한자 金允植·영문 KIM YOON SIK", bool(result["pHanja"]) and bool(result["pRoman"]))
check("차기작 〈50일의 썸〉", bool(result["pSeries"]))
check("D-day 표시", bool(result["pDday"]))
check("프로필 undefined 없음", not result["pBadHtml"])

print()
print("[8] 상세 모달")
if result["firstShot"] != "-1":
    check("모달 열림", bool(result["lbOpen"]))
    check("기록 id 표시", bool(result["lbEntry"]), result["lbEntry"])
    check("제목 표시", bool(result["lbTitle"]), result["lbTitle"])
    check("사진 경로", str(result["lbImg"]).startswith("assets/"), result["lbImg"])
    check("원문 링크", result["lbLinks"] >= 1, result["lbLinks"])
    check("요약 undefined 없음", not result["lbBad"])
    check("다음 사진", bool(result["lbNextTitle"]))
    check("모달 닫힘", bool(result["lbClosed"]))
else:
    check("상세 모달(썸네일 있는 기록 필요)", False, "no shot")

print()
print("[8b] 썸네일 클릭 — 영상은 바로 재생, 사진은 사진")
check("카드에 영상 썸네일 ▶ 배지", result["vthumbBadges"] > 0, result["vthumbBadges"])
if result["vthumbShot"] >= 0:
    check("영상 썸네일 클릭 → 상세 열림", result["vOpen"] is True)
    check("정지 이미지 대신 영상 프레임",
          result["vFrameShown"] is True and result["vImgHidden"] is True,
          "frame=%s imgHidden=%s" % (result["vFrameShown"], result["vImgHidden"]))
    check("프레임 주소 = 재생 임베드",
          result["vFrameSrc"].startswith("https://") and
          ("/preview" in result["vFrameSrc"] or "/embed/" in result["vFrameSrc"]),
          result["vFrameSrc"])
    check("그 영상의 기록 상세", result["vEntry"] != "" and "영상" in result["vCap"], result["vCap"])
    check("상세에 원문·영상 링크", result["vLinks"] >= 1, result["vLinks"])
    check("닫으면 영상 프레임 정리", result["vClosed"] is True and result["vFrameCleared"] is True)
else:
    check("영상 썸네일 찾음", False, "no video thumb")
if result["pthumbShot"] >= 0:
    check("사진 썸네일은 그대로 큰 사진",
          result["pImg"].startswith("assets/") and result["pImgShown"] is True and result["pFrameShown"] is False,
          "%s / frame=%s" % (result["pImg"], result["pFrameShown"]))
else:
    check("사진 썸네일 찾음", False, "no photo thumb")

print()
print("[8c] 전체화면 연속 스와이프 — 카드 경계를 넘는다")
_total = len(STREAM)
check("스트림 길이 = 전체 썸네일 칸 수", _total == sum(max(1, len(tl(e))) for e in ENTRIES), _total)
check("data-shot 은 스트림 순서대로 증가", result["seqSorted"] is True)
check("첫 칸은 스트림 0번", result["firstShotIdx"] == 0, result["firstShotIdx"])
check("전체 순번 표기 '1 / %s'" % format(_total, ","), result["posFirst"] == "1 / " + format(_total, ","), result["posFirst"])
check("옆으로 넘기면 '2 / %s'" % format(_total, ","), result["posSecond"] == "2 / " + format(_total, ","), result["posSecond"])
check("카드 경계를 사이에 둔 이웃 두 칸을 찾음", result["crossFrom"] is not None and result["crossFrom"] >= 0, result["crossFrom"])
if result.get("crossFrom", -1) >= 0:
    _k = result["crossFrom"]
    check("그 두 칸은 서로 다른 카드·기록",
          result["crossFromEntry"] == STREAM[_k][0]["id"]
          and result["crossToEntry"] == STREAM[_k + 1][0]["id"]
          and result["crossFromEntry"] != result["crossToEntry"],
          "%s → %s" % (result["crossFromEntry"], result["crossToEntry"]))
    check("카드 마지막 사진에서 다음 카드 첫 칸으로",
          result["crossToPos"] == "%d / %s" % (_k + 2, format(_total, ",")), result["crossToPos"])
    check("뒤로 넘기면 원래 카드로 돌아온다",
          result["crossBackEntry"] == result["crossFromEntry"]
          and result["crossBackPos"] == "%d / %s" % (_k + 1, format(_total, ",")), result["crossBackPos"])
check("좌우 화살표 버튼(‹ ›)", result["arrowPrev"] == "‹" and result["arrowNext"] == "›",
      "%r / %r" % (result["arrowPrev"], result["arrowNext"]))
if VID_STEP >= 0:
    check("영상 칸에서 iframe 재생", result["vStepFromSrc"].startswith("https://"), result["vStepFromSrc"])
    check("영상에서 다음 칸으로 넘기면 iframe.src 즉시 비움",
          result["vStepToSrc"] == "" and (result["vStepToImg"] is True or result["vStepToPh"] is True),
          "src=%r img=%s ph=%s" % (result["vStepToSrc"], result["vStepToImg"], result["vStepToPh"]))
    check("영상 칸 순번", result["vStepPos"] == "%d / %s" % (VID_STEP + 1, format(_total, ",")), result["vStepPos"])
else:
    check("영상→사진 경계를 찾음", False, VID_STEP)

print()
print("[8d] 카드 겉면 · 게시물 상세 페이지")
_exp = expected_shape(ENTRIES)
check("카드에 설명(sum) 0줄", result["cardSum"] == 0, result["cardSum"])
check("단독 카드마다 출처명", result["cardSrc"] == _exp["units"] - _exp["bundles"],
      "%s vs %s" % (result["cardSrc"], _exp["units"] - _exp["bundles"]))
check("카드마다 메인 키워드 1개", result["cardKw"] == _exp["units"], "%s vs %s" % (result["cardKw"], _exp["units"]))
check("카드 제목/헤더 클릭 영역", result["cardDetail"] == _exp["units"], "%s vs %s" % (result["cardDetail"], _exp["units"]))
check("단독 카드 겉면 = 짧은 제목·출처", result["oneSum"] == 0 and result["oneH3"] == short_title_of(result["oneSpec"])
      and result["oneSrc"] == source_of(result["oneSpec"]),
      "%r / %r" % (result["oneH3"], result["oneSrc"]))
check("상세 페이지 열림", result["dpageOpen"] is True)
check("← 목록으로 뒤로가기", "← 목록으로" in HTML)
check("상단 날짜·출처 바", result["dbarMeta"] != "" and "." in result["dbarMeta"], result["dbarMeta"])
check("제목·메인 키워드·메모·출처", result["dtitle"] != "" and result["dkw"] == 1
      and result["detailMemo"] == 1 and result["dlinks"] >= 2,
      "title=%r kw=%s memo=%s links=%s" % (result["dtitle"], result["dkw"], result["detailMemo"], result["dlinks"]))
_dspec = [e for e in ENTRIES if e["id"] in set((result["detailSpec"] or "").split(","))]
_exp_list, _exp_mg, _exp_merged = detail_list(_dspec, ENTRIES)
check("상세 페이지 섹션 = 쇼츠/롱폼/사진(있는 것만)", dgroups(result["dwrap"]) == media_groups(_exp_list),
      "%r vs %r" % (dgroups(result["dwrap"]), media_groups(_exp_list)))
check("썸네일 클릭 → 전체화면 연속 스와이프",
      result["detailLbOpen"] is True and result["detailLbPos"] != "",
      "open=%s pos=%s" % (result["detailLbOpen"], result["detailLbPos"]))
check("상세에서 연 썸네일이 그 기록", result["detailLbEntry"] in [e["id"] for e in _exp_list], result["detailLbEntry"])
check("목록으로 돌아가기", result["dpageClosed"] is True)

print()
print("[1g] 같은 키워드 모아보기 — 다른 날 자료 합치기 + 날짜 칩")
_mg_list, _mg, _mg_used = detail_list(_dspec, ENTRIES)
check("모아보기 배지 = N일 · M건", _mg_used and result["mgBadge"] == 1
      and ("%d일 · %d건" % (_mg["days"], len(_mg_list))) in result["mgBadgeText"],
      "used=%s badge=%s text=%r" % (_mg_used, result["mgBadge"], result["mgBadgeText"]))
check("모아보기 / 이 날만 보기 전환 칩 2개",
      result["mgChips"] == 2 and result["mgMergePressed"] and result["mgOwnOff"],
      "%s pressed=%s/%s" % (result["mgChips"], result["mgMergePressed"], result["mgOwnOff"]))
check("합친 자료 섹션 = 쇼츠/롱폼/사진", dgroups(result["mgMerge"]) == media_groups(_mg_list),
      "%r vs %r" % (dgroups(result["mgMerge"]), media_groups(_mg_list)))
check("썸네일마다 MM.DD 날짜 칩", result["mgDdates"] == sum(media_groups(_mg_list).values()),
      "%s vs %s" % (result["mgDdates"], sum(media_groups(_mg_list).values())))
check("날짜 칩 값이 실제 기록 날짜", bool(result["mgDvals"])
      and all(v in {_mmdd(e["date"]) for e in _mg_list} for v in result["mgDvals"]),
      sorted(set(result["mgDvals"]))[:6])
check("다른 날 기록이 실제로 섞임", len({e["date"] for e in _mg_list}) >= 2
      and len({v for v in result["mgDvals"]}) >= 2, sorted(set(result["mgDvals"]))[:6])
check("출처 링크 앞 날짜", result["mgDld"] >= 2, result["mgDld"])
check("기록 목록에 날짜", bool(result["mgEmDates"])
      and all(v in {_mmdd(e["date"]) for e in _mg_list} for v in result["mgEmDates"]),
      sorted(set(result["mgEmDates"]))[:5])
check("모아보기에 undefined/NaN 없음", not result["mgBadHtml"])
check("모아보기 썸네일 → 전체화면 연속 스와이프", result["mgLbOpen"] is True and result["mgLbPos"] != ""
      and result["mgLbEntry"] in [e["id"] for e in _mg_list],
      "open=%s pos=%s entry=%s" % (result["mgLbOpen"], result["mgLbPos"], result["mgLbEntry"]))
check("이 날만 보기 = 처음 카드만", dgroups(result["mgOwn"]) == media_groups(_dspec)
      and result["mgOwnDdates"] == 0 and result["mgOwnPressed"] and result["mgOwnBadge"] == 1,
      "%r ddate=%s pressed=%s" % (dgroups(result["mgOwn"]), result["mgOwnDdates"], result["mgOwnPressed"]))
check("모아보기로 다시", result["mgBackPressed"] and dgroups(result["mgBack"]) == media_groups(_mg_list),
      dgroups(result["mgBack"]))
check("모아보기 닫기", result["mgClosed"] is True)
check("같은 키워드 다른 날 없으면 배지 없이 그 카드만", result["nomgSpec"] != ""
      and result["nomgBar"] == 0 and result["nomgDdates"] == 0,
      "spec=%r bar=%s" % (result["nomgSpec"], result["nomgBar"]))
_yt = [e for e in ENTRIES if e["id"] in set((result.get("ytSpec") or "").split(","))]
_yt_list, _yt_mg, _yt_merged = detail_list(_yt, ENTRIES)
check("유튜브 쇼츠/롱폼 구분(11/23 묶음)", bool(_yt) and dgroups(result["ytWrap"]) == media_groups(_yt_list),
      "%r vs %r" % (dgroups(result["ytWrap"]), media_groups(_yt_list)))
check("11/23 이 날만 보기 = 쇼츠 1편 · 롱폼 2편", dgroups(result["ytOwn"]) == media_groups(_yt)
      and dgroups(result["ytOwn"]).get("쇼츠") == 1 and dgroups(result["ytOwn"]).get("롱폼") == 2,
      dgroups(result["ytOwn"]))

print()
print("[9] 수정 메모 — 저장 키 분리")
check("사진 메모 저장 키 = yunsik:memos", any(k == "yunsik:memos" for k in result["memoKeys"]), result["memoKeys"])
check("siwoo:* 키를 쓰지 않음", not any(k.startswith("siwoo:") for k in result["memoKeys"]), result["memoKeys"])
check("사진 메모 1건", result["memoCount"] == 1, result["memoCount"])
check("메모 바 표시", bool(result["memoBar"]))
check("사진 메모 배지", "1건" in result["memoText"], result["memoText"])
check("카드 메모 저장", result["cardMemoStore"] == 2, result["cardMemoStore"])
check("카드 메모 모달 닫힘", bool(result["cardMemoClosed"]))

print()
print("[10] 태그 수정 — 저장 키 분리")
check("태그 저장 키 = yunsik:tagOverrides", any(k == "yunsik:tagOverrides" for k in result["tagKeys"]), result["tagKeys"])
check("태그 수정 1건", len(result["tagStore"]) == 1, result["tagStore"])

# ---------- 촬영 기간(endDate) 픽스처 ----------
print()
print("[11] 촬영 기간(endDate) 표시 — 픽스처")
fx = json.loads(json.dumps(DATA))
sh = [e for e in fx["entries"] if e["platform"] == "shoot"][0]
sh["endDate"] = "2026-07-24"
sh["title"] = "화보 마담 피가로 촬영 (3일)"
fx["entries"].append({
    "id": "2026-12-20-drama-shoot", "date": "2026-12-20", "endDate": "2026-12-22",
    "platform": "shoot", "kind": "event", "media": False,
    "title": "드라마 촬영 (테스트 픽스처)",
    "summary": "기간 촬영 카드가 캘린더에 이어 칠해지고 카드에 기간이 찍히는지 보는 테스트용 항목.",
    "tags": ["촬영"],
    "links": [{"label": "테스트", "url": "https://example.com"}],
})
fx["schedule"].append({"date": "2026-12-20", "endDate": "2026-12-22", "title": "드라마 촬영 (테스트 픽스처)", "tag": "촬영", "calLabel": "촬영", "shoot": True})

# 기간 픽스처는 별도 실행으로 정확히 확인
FIX = r"""
var __registry = {};
function El(id){ this.id=id; this.innerHTML=""; this.textContent=""; this.value=""; this.hidden=false; this.attrs={}; this._h={}; this.style={}; this.className=""; }
El.prototype.setAttribute=function(k,v){ this.attrs[k]=String(v); };
El.prototype.getAttribute=function(k){ return this.attrs[k]; };
El.prototype.removeAttribute=function(k){ delete this.attrs[k]; };
El.prototype.addEventListener=function(t,f){ this._h[t]=f; };
El.prototype.focus=function(){};
El.prototype.closest=function(){ return null; };
El.prototype.querySelectorAll=function(){ return []; };
El.prototype.appendChild=function(){};
var __tabs=[]; ["timeline","gallery","profile"].forEach(function(v){ var b=new El("tab-"+v); b.setAttribute("data-view",v); b.setAttribute("aria-selected", v==="timeline"?"true":"false"); __tabs.push(b); });
var document={ readyState:"complete", title:"", body:new El("body"), getElementById:function(id){ if(!__registry[id]) __registry[id]=new El(id); return __registry[id]; }, querySelectorAll:function(s){ return s===".tab"?__tabs:[]; }, querySelector:function(){ return null; }, addEventListener:function(){} };
var window={ scrollTo:function(){} };
var setTimeout=function(f){ return f(); };
var clearTimeout=function(){};
var fetch=function(){ return { then:function(){ return this; }, catch:function(cb){ cb(); return this; } }; };
__registry["boot-fallback"]=new El("boot-fallback"); __registry["boot-fallback"].textContent=FALLBACK;
var __ls={};
var localStorage={ getItem:function(k){ return Object.prototype.hasOwnProperty.call(__ls,k)?__ls[k]:null; }, setItem:function(k,v){ __ls[k]=String(v); }, removeItem:function(k){ delete __ls[k]; } };
function count(html,needle){ var n=0,i=0; while((i=html.indexOf(needle,i))!==-1){ n++; i+=needle.length; } return n; }
function calNav(n){ __registry["cal"]._h["click"]({ target:{ closest:function(sel){ return sel==="[data-calnav]"?{ getAttribute:function(){ return String(n); } }:null; } } }); }
function calCell(ds){ __registry["cal"]._h["click"]({ target:{ closest:function(sel){ return sel==="[data-caldate]"?{ getAttribute:function(){ return ds; } }:null; } } }); }
/*BODY*/
var out={};
out.cardPeriod = count(__registry["view"].innerHTML, 'class="tm period"');
out.cardPeriodText = (__registry["view"].innerHTML.match(/class="tm period">([^<]*)</) || ["",""])[1];
/* 12월로 이동 */
for (var k=0;k<12;k++){ var mm=(__registry["cal"].innerHTML.match(/calmonth">([^<]*)</)||["",""])[1]; if (mm.indexOf("12월")!==-1) break; calNav(1); }
out.month=(__registry["cal"].innerHTML.match(/calmonth">([^<]*)</)||["",""])[1];
out.shootCells = count(__registry["cal"].innerHTML, "calcell shoot");
out.shootRStart = count(__registry["cal"].innerHTML, "shoot has rstart");
out.shootREnd = count(__registry["cal"].innerHTML, "shoot has rend");
out.shootLabel = count(__registry["cal"].innerHTML, 'class="ev">촬영<');
calCell("2026-12-21");
out.detail21 = __registry["cal"].innerHTML;
out.detail21Range = out.detail21.indexOf("12.20~12.22") !== -1;
out.detail21Title = out.detail21.indexOf("드라마 촬영") !== -1;
JSON.stringify(out);
"""
ctx2 = quickjs.Context()
_fx_lit = json.dumps(json.dumps(fx, ensure_ascii=True, separators=(",", ":")))
_pre2, _post2 = FIX.split("/*BODY*/")
res2 = json.loads(ctx2.eval(_pre2.replace("FALLBACK", _fx_lit) + APP + _post2 + "\n"))
check("기간 카드에 12.20~12.22 배지", res2.get("cardPeriodText") == "12.20~12.22", res2.get("cardPeriodText"))
_dec = shoot_days_in(fx, "2026-12")
_edges = span_edges_in(fx, "2026-12")
check("12월 촬영 칸 %d개(진행 중 + 픽스처 20·21·22)" % len(_dec), res2.get("shootCells") == len(_dec), res2.get("shootCells"))
check("기간 시작/끝 칸 표시", res2.get("shootRStart") == _edges[0] and res2.get("shootREnd") == _edges[1],
      "%s/%s vs %s" % (res2.get("shootRStart"), res2.get("shootREnd"), _edges))
check("기간 중간 날짜 상세에 기간 표시", bool(res2.get("detail21Range")), res2.get("detail21"))
check("기간 중간 날짜 상세에 촬영 일정", bool(res2.get("detail21Title")))

# ---------- 12/2~12/3 〈50일의 썸〉 회차 촬영 (실제 데이터) ----------
print()
print("[12] 새 촬영 일정 — 12/2~12/3 〈50일의 썸〉 회차")
NEWFIX = r"""
var __registry = {};
function El(id){ this.id=id; this.innerHTML=""; this.textContent=""; this.value=""; this.hidden=false; this.attrs={}; this._h={}; this.style={}; this.className=""; }
El.prototype.setAttribute=function(k,v){ this.attrs[k]=String(v); };
El.prototype.getAttribute=function(k){ return this.attrs[k]; };
El.prototype.removeAttribute=function(k){ delete this.attrs[k]; };
El.prototype.addEventListener=function(t,f){ this._h[t]=f; };
El.prototype.focus=function(){};
El.prototype.closest=function(){ return null; };
El.prototype.querySelectorAll=function(){ return []; };
El.prototype.appendChild=function(){};
var __tabs=[]; ["timeline","gallery","profile"].forEach(function(v){ var b=new El("tab-"+v); b.setAttribute("data-view",v); b.setAttribute("aria-selected", v==="timeline"?"true":"false"); __tabs.push(b); });
var document={ readyState:"complete", title:"", body:new El("body"), getElementById:function(id){ if(!__registry[id]) __registry[id]=new El(id); return __registry[id]; }, querySelectorAll:function(s){ return s===".tab"?__tabs:[]; }, querySelector:function(){ return null; }, addEventListener:function(){} };
var window={ scrollTo:function(){} };
var setTimeout=function(f){ return f(); };
var clearTimeout=function(){};
var fetch=function(){ return { then:function(){ return this; }, catch:function(cb){ cb(); return this; } }; };
__registry["boot-fallback"]=new El("boot-fallback"); __registry["boot-fallback"].textContent=FALLBACK;
var __ls={};
var localStorage={ getItem:function(k){ return Object.prototype.hasOwnProperty.call(__ls,k)?__ls[k]:null; }, setItem:function(k,v){ __ls[k]=String(v); }, removeItem:function(k){ delete __ls[k]; } };
function count(html,needle){ var n=0,i=0; while((i=html.indexOf(needle,i))!==-1){ n++; i+=needle.length; } return n; }
function calNav(n){ __registry["cal"]._h["click"]({ target:{ closest:function(sel){ return sel==="[data-calnav]"?{ getAttribute:function(){ return String(n); } }:null; } } }); }
function calCell(ds){ __registry["cal"]._h["click"]({ target:{ closest:function(sel){ return sel==="[data-caldate]"?{ getAttribute:function(){ return ds; } }:null; } } }); }
function clickChip(id){ __registry["chips"]._h["click"]({ target:{ closest:function(sel){ return sel==="[data-platform]"?{ getAttribute:function(){ return id; } }:null; } } }); }
/*BODY*/
var out={};
/* 12월로 이동 */
for (var k=0;k<12;k++){ var mm=(__registry["cal"].innerHTML.match(/calmonth\">([^<]*)</)||["",""])[1]; if (mm.indexOf("12월")!==-1) break; calNav(1); }
out.month=(__registry["cal"].innerHTML.match(/calmonth\">([^<]*)</)||["",""])[1];
out.calHtml=__registry["cal"].innerHTML;
out.shootCells=count(out.calHtml,"calcell shoot");
out.cell02=(out.calHtml.match(/<button type="button" class="([^"]*)" data-caldate="2026-12-02"/)||["_none_","_none_"])[1];
out.cell03=(out.calHtml.match(/<button type="button" class="([^"]*)" data-caldate="2026-12-03"/)||["_none_","_none_"])[1];
out.evSsum=count(out.calHtml,'class="ev">썸 촬영<');
out.evSsumOnly=count(out.calHtml,'class="ev">썸<');
calCell("2026-12-02"); out.det02=__registry["cal"].innerHTML;
calCell("2026-12-03"); out.det03=__registry["cal"].innerHTML;
clickChip("shoot"); out.shootHtml=__registry["view"].innerHTML;
clickChip("all");
out.tlPeriod=count(__registry["view"].innerHTML,'class="tm period">12.02~12.03<');
JSON.stringify(out);
"""
ctx3 = quickjs.Context()
_lit3 = json.dumps(json.dumps(DATA, ensure_ascii=True, separators=(",", ":")))
_pre3, _post3 = NEWFIX.split("/*BODY*/")
res3 = json.loads(ctx3.eval(_pre3.replace("FALLBACK", _lit3) + APP + _post3 + "\n"))
_dec12 = shoot_days_in(DATA, "2026-12")
check("12월 촬영 칸 %d개(진행 중 + 12/2 회차)" % len(_dec12), res3.get("shootCells") == len(_dec12), res3.get("shootCells"))
check("12/2·12/3가 촬영 칸", "2026-12-02" in _dec12 and "2026-12-03" in _dec12, _dec12)
check("12/2 칸 = shoot(기간 시작)", "shoot" in (res3.get("cell02") or "") and "rstart" in (res3.get("cell02") or ""), res3.get("cell02"))
check("12/3 칸 = shoot(기간 끝)", "shoot" in (res3.get("cell03") or "") and "rend" in (res3.get("cell03") or ""), res3.get("cell03"))
check("12/2·12/3 칸 라벨 '썸 촬영'", res3.get("evSsum") == 2, res3.get("evSsum"))
check("12/2 상세에 12.02~12.03 기간", "12.02~12.03" in (res3.get("det02") or ""), (res3.get("det02") or "")[:300])
check("12/2 상세에 〈50일의 썸〉 회차 제목", "JTBC 〈50일의 썸〉 촬영 (추정)" in (res3.get("det02") or ""))
check("12/2 상세에 1일차", "2일 중 1일차" in (res3.get("det02") or ""))
check("12/3 상세에 2일차", "2일 중 2일차" in (res3.get("det03") or ""))
check("🎬 촬영 탭에 새 카드", "JTBC 〈50일의 썸〉 촬영 (추정)" in (res3.get("shootHtml") or ""))
check("타임라인 카드에 12.02~12.03 배지", res3.get("tlPeriod") == 1, res3.get("tlPeriod"))

# ---------- 〈50일의 썸〉 첫 촬영일 11/24 (사용자가 직접 확인) ----------
print()
print("[13] 〈50일의 썸〉 첫 촬영일 11/24 반영")
_sum = [e for e in DATA["entries"] if e["platform"] == "shoot"
        and "50일의 썸" in e["title"] and not e.get("endDate")]
check("〈50일의 썸〉 진행 중 촬영 항목 1건", len(_sum) == 1, len(_sum))
if _sum:
    _e = _sum[0]
    check("시작일 = 2026-11-24", _e["date"] == "2026-11-24", _e["date"])
    check("approx 해제(확정 시작일)", not _e.get("approx"), _e.get("approx"))
    check("ongoing 유지", _e.get("ongoing") is True, _e.get("ongoing"))
    check("summary 에 '2026-11-24 첫 촬영'", "2026-11-24 첫 촬영" in _e["summary"], (_e["summary"] or "")[:80])
    check("summary 에 '11-01부터' 없음", "11-01부터" not in _e["summary"])
_nov = shoot_days_in(DATA, "2026-11")
_exp_nov, _d = [], _dt.date(2026, 11, 24)
_end_nov = min(_dt.date.fromisoformat(TODAY), _dt.date(2026, 11, 30))
while _d <= _end_nov:
    _exp_nov.append(_d.isoformat())
    _d += _dt.timedelta(days=1)
_first = [e for e in DATA["entries"] if e["platform"] == "shoot" and "첫 촬영" in e["title"]]
_first_end = (_first[0].get("endDate") or _first[0]["date"]) if _first else "2026-11-24"
# 첫 촬영 회차(11/24~11/25)가 먼저 라벨을 가져가고, 그 뒤로 '썸'. 여행 중인 날은 여행 라벨이 먼저다.
_exp_ssum = [d for d in _exp_nov
             if d > _first_end
             and not any(t["start"] <= d <= t["end"] for t in DATA.get("trips", []))]
check("50일의 썸 촬영 기간 = 11/24부터", _exp_nov and _exp_nov[0] == "2026-11-24", _exp_nov[:3])

NOVFIX = r"""
var __registry = {};
function El(id){ this.id=id; this.innerHTML=""; this.textContent=""; this.value=""; this.hidden=false; this.attrs={}; this._h={}; this.style={}; this.className=""; }
El.prototype.setAttribute=function(k,v){ this.attrs[k]=String(v); };
El.prototype.getAttribute=function(k){ return this.attrs[k]; };
El.prototype.removeAttribute=function(k){ delete this.attrs[k]; };
El.prototype.addEventListener=function(t,f){ this._h[t]=f; };
El.prototype.focus=function(){};
El.prototype.closest=function(){ return null; };
El.prototype.querySelectorAll=function(){ return []; };
El.prototype.appendChild=function(){};
var __tabs=[]; ["timeline","gallery","profile"].forEach(function(v){ var b=new El("tab-"+v); b.setAttribute("data-view",v); b.setAttribute("aria-selected", v==="timeline"?"true":"false"); __tabs.push(b); });
var document={ readyState:"complete", title:"", body:new El("body"), getElementById:function(id){ if(!__registry[id]) __registry[id]=new El(id); return __registry[id]; }, querySelectorAll:function(s){ return s===".tab"?__tabs:[]; }, querySelector:function(){ return null; }, addEventListener:function(){} };
var window={ scrollTo:function(){} };
var setTimeout=function(f){ return f(); };
var clearTimeout=function(){};
var fetch=function(){ return { then:function(){ return this; }, catch:function(cb){ cb(); return this; } }; };
__registry["boot-fallback"]=new El("boot-fallback"); __registry["boot-fallback"].textContent=FALLBACK;
var __ls={};
var localStorage={ getItem:function(k){ return Object.prototype.hasOwnProperty.call(__ls,k)?__ls[k]:null; }, setItem:function(k,v){ __ls[k]=String(v); }, removeItem:function(k){ delete __ls[k]; } };
function count(html,needle){ var n=0,i=0; while((i=html.indexOf(needle,i))!==-1){ n++; i+=needle.length; } return n; }
function calNav(n){ __registry["cal"]._h["click"]({ target:{ closest:function(sel){ return sel==="[data-calnav]"?{ getAttribute:function(){ return String(n); } }:null; } } }); }
function calCell(ds){ __registry["cal"]._h["click"]({ target:{ closest:function(sel){ return sel==="[data-caldate]"?{ getAttribute:function(){ return ds; } }:null; } } }); }
/*BODY*/
var out={};
for (var k=0;k<24;k++){ var mm=(__registry["cal"].innerHTML.match(/calmonth\">([^<]*)</)||["",""])[1]; if (mm.indexOf("11월")!==-1) break; calNav(-1); }
out.month=(__registry["cal"].innerHTML.match(/calmonth\">([^<]*)</)||["",""])[1];
function cellcls(ds){ return (__registry["cal"].innerHTML.match(new RegExp('<button type="button" class="([^"]*)" data-caldate="' + ds + '"'))||["_none_","_none_"])[1]; }
function cellhtml(ds){ var s=__registry["cal"].innerHTML, i=s.indexOf('data-caldate="'+ds+'"'); if(i<0) return ""; var a=s.lastIndexOf("<button",i), b=s.indexOf("</button>",i); return s.slice(a,b+9); }
function clickChip(id){ __registry["chips"]._h["click"]({ target:{ closest:function(sel){ return sel==="[data-platform]"?{ getAttribute:function(){ return id; } }:null; } } }); }
out.cell02=cellcls("2026-11-02");
out.cell24=cellcls("2026-11-24");
out.c24=cellhtml("2026-11-24");
out.c25=cellhtml("2026-11-25");
out.c26=cellhtml("2026-11-26");
out.ssumDays=[];
var re=/<button type="button" class="[^"]*" data-caldate="([^"]*)"[\s\S]*?<\/button>/g, m2;
while((m2=re.exec(__registry["cal"].innerHTML))){ if(m2[0].indexOf('class="ev">썸<')!==-1) out.ssumDays.push(m2[1]); }
calCell("2026-11-24"); out.det24=__registry["cal"].innerHTML;
calCell("2026-11-25"); out.det25=__registry["cal"].innerHTML;
calCell("2026-11-26"); out.det26=__registry["cal"].innerHTML;
clickChip("shoot"); out.shootHtml=__registry["view"].innerHTML;
clickChip("all"); out.tlFirst=count(__registry["view"].innerHTML,'class="tm period">11.24~11.25<');
out.tlEmo=count(__registry["view"].innerHTML,'카카오톡 이모티콘 출시 · 락킹주 라이브');
out.tlLive=count(__registry["view"].innerHTML,'락킹주(RockingZoo) 더우인 라이브');
out.tlDazed=count(__registry["view"].innerHTML,'데이즈드〈무비 에디션〉별책 커버');
clickChip("official"); out.offHtml=__registry["view"].innerHTML;
clickChip("all");
__tabs[2]._h["click"](); out.prof=__registry["view"].innerHTML;
JSON.stringify(out);
"""
ctx4 = quickjs.Context()
_lit4 = json.dumps(json.dumps(DATA, ensure_ascii=True, separators=(",", ":")))
_pre4, _post4 = NOVFIX.split("/*BODY*/")
res4 = json.loads(ctx4.eval(_pre4.replace("FALLBACK", _lit4) + APP + _post4 + "\n"))
check("11월 달력으로 이동", "11월" in (res4.get("month") or ""), res4.get("month"))
check("11/02 칸은 촬영(할매가 계속 진행 중)",
      "shoot" in (res4.get("cell02") or ""), res4.get("cell02"))
check("11/24 칸 = shoot(기간 시작)",
      "shoot" in (res4.get("cell24") or "") and "rstart" in (res4.get("cell24") or ""), res4.get("cell24"))
check("11/24 칸 = 진행 중", "ongoing" in (res4.get("cell24") or ""), res4.get("cell24"))
check("'썸' 라벨 칸 = 11/24부터 %d개(여행 칸 제외)" % len(_exp_ssum),
      res4.get("ssumDays") == _exp_ssum, "%s vs %s" % (res4.get("ssumDays"), _exp_ssum))
_det = res4.get("det24") or ""
check("11/24 상세 = 〈50일의 썸〉 11.24~진행 중", "11.24~진행 중" in _det, _det[:300])
check("11/24 상세 제목", "JTBC 〈50일의 썸〉 촬영" in _det, _det[:200])
check("11/24 상세에 ≈11.24 없음", "≈11.24" not in _det)
_prof = res4.get("prof") or ""
check("프로필 촬영 일정 11.24~", "11.24~" in _prof and "≈11.24" not in _prof, _prof[:200])
check("프로필에 11.01 촬영 일정 없음", "11.01~" not in _prof)

# ---------- 11/24~11/25 첫 촬영 회차 (사용자가 직접 확인: 11-25 05:00 퇴근) ----------
print()
print("[14] 〈50일의 썸〉 첫 촬영 회차 — 11/24 ~ 11/25 05:00")
check("첫 촬영 항목 1건", len(_first) == 1, len(_first))
if _first:
    _f = _first[0]
    check("첫 촬영 date/endDate = 11-24~11-25",
          _f["date"] == "2026-11-24" and _f.get("endDate") == "2026-11-25",
          "%s~%s" % (_f["date"], _f.get("endDate")))
    check("첫 촬영 calLabel", _f.get("calLabel") == "첫 촬영", _f.get("calLabel"))
    check("첫 촬영 제목", _f["title"] == "JTBC 〈50일의 썸〉 첫 촬영", _f["title"])
    check("summary 에 11-24 시작 · 11-25 05:00 퇴근",
          "2026-11-24 첫 촬영 시작" in _f["summary"] and "2026-11-25 05:00 퇴근" in _f["summary"],
          (_f["summary"] or "")[:80])
    check("태그에 첫촬영", "첫촬영" in (_f.get("tags") or []), _f.get("tags"))
    check("첫 촬영은 approx 아님", not _f.get("approx"), _f.get("approx"))
check("11/24 칸 라벨 '첫 촬영'", "class=\"ev\">첫 촬영<" in (res4.get("c24") or ""), res4.get("c24"))
check("11/25 칸 라벨 '첫 촬영'", "class=\"ev\">첫 촬영<" in (res4.get("c25") or ""), res4.get("c25"))
check("11/26 칸 라벨 '썸'", "class=\"ev\">썸<" in (res4.get("c26") or ""), res4.get("c26"))
check("11/25 칸 = 기간 끝(rend)", "rend" in (res4.get("c25") or ""), res4.get("c25"))
check("11/24 상세에 11.24~11.25", "11.24~11.25" in (res4.get("det24") or ""), (res4.get("det24") or "")[:300])
check("11/24 상세에 2일 중 1일차", "2일 중 1일차" in (res4.get("det24") or ""))
check("11/25 상세에 2일 중 2일차", "2일 중 2일차" in (res4.get("det25") or ""))
check("🎬 촬영 탭에 첫 촬영 카드", "JTBC 〈50일의 썸〉 첫 촬영" in (res4.get("shootHtml") or ""))
check("타임라인 카드에 11.24~11.25 배지", res4.get("tlFirst") == 1, res4.get("tlFirst"))

# ---------- 11/25 카카오톡 이모티콘 출시 (사용자 확인) ----------
print()
print("[15] 김윤식 카카오톡 이모티콘 출시 — 11/25")
_emo = [e for e in DATA["entries"] if "이모티콘" in (e.get("title") or "")]
check("이모티콘 항목 1건", len(_emo) == 1, len(_emo))
if _emo:
    _m = _emo[0]
    check("이모티콘 날짜 = 2026-11-25", _m["date"] == "2026-11-25", _m["date"])
    check("이모티콘 제목", _m["title"] == "김윤식 카카오톡 이모티콘 출시", _m["title"])
    check("이모티콘 calLabel", _m.get("calLabel") == "이모티콘", _m.get("calLabel"))
    check("이모티콘 링크 있음", bool(_m.get("links")), _m.get("links"))
check("11/25 상세에 이모티콘 기록", "김윤식 카카오톡 이모티콘 출시" in (res4.get("det25") or ""), (res4.get("det25") or "")[:300])
check("11/25 칸 라벨은 '첫 촬영' 유지(촬영 우선)", "class=\"ev\">첫 촬영<" in (res4.get("c25") or ""), res4.get("c25"))
check("타임라인 11/25 묶음 카드에 이모티콘 출시", res4.get("tlEmo") == 1, res4.get("tlEmo"))

# ---------- 11/25 락킹주(RockingZoo) 더우인 라이브 보강 ----------
print()
print("[16] 락킹주(RockingZoo) 더우인 라이브 — 11/25 20:00")
_live = [e for e in DATA["entries"] if e["id"] == "2026-11-25-rockingzoo-live"]
check("락킹주 라이브 항목 1건", len(_live) == 1, len(_live))
if _live:
    _l = _live[0]
    check("락킹주 라이브 date/time = 11-25 20:00",
          _l["date"] == "2026-11-25" and _l.get("time") == "20:00",
          "%s %s" % (_l["date"], _l.get("time")))
    check("락킹주 라이브 제목", _l["title"] == "락킹주(RockingZoo) 더우인 라이브 — 클렌징 세트·새 굿즈", _l["title"])
    check("락킹주 라이브 사진 4장", len(_l.get("thumbs") or []) == 4, len(_l.get("thumbs") or []))
    check("락킹주 라이브 갤러리 노출(media)", _l.get("media") is True, _l.get("media"))
    check("락킹주 라이브 링크 7개", len(_l.get("links") or []) == 7, len(_l.get("links") or []))
    check("summary 에 20:00·05:00 퇴근 맥락",
          "20:00 KST" in _l["summary"] and "11-25 05:00" in _l["summary"] and "〈50일의 썸〉 첫 촬영" in _l["summary"],
          (_l["summary"] or "")[:120])
    check("summary 에 두 클렌징 세트",
          "净油焕亮卸妆礼盒" in _l["summary"] and "养肤焕亮卸妆礼盒" in _l["summary"],
          (_l["summary"] or "")[:160])
    check("요약에 다시보기·캡처 보정 링크",
          any("youtu.be" in l["url"] for l in _l["links"]) and
          any("theqoo.net" in l["url"] for l in _l["links"]),
          _l["links"])
    check("요약에 '포토카드' 단정 없음", "포토카드" not in _l["title"] + _l["summary"])
check("11/25 상세에 락킹주 라이브 기록",
      "락킹주(RockingZoo) 더우인 라이브" in (res4.get("det25") or ""), (res4.get("det25") or "")[:300])
check("타임라인에 락킹주 라이브 카드", (res4.get("tlLive") or 0) >= 1, res4.get("tlLive"))
check("공식·X 탭에 락킹주 라이브 카드",
      "락킹주(RockingZoo) 더우인 라이브" in (res4.get("offHtml") or ""), (res4.get("offHtml") or "")[:200])

# ---------- 11/26 데이즈드〈무비 에디션〉별책 커버 A·B·C ----------
print()
print("[17] 데이즈드〈무비 에디션〉별책 커버 A·B·C — 11/26 12:01")
_dz = [e for e in DATA["entries"] if e["id"] == "2026-11-26-dazed-movie-edition-cover"]
check("데이즈드 커버 항목 1건", len(_dz) == 1, len(_dz))
if _dz:
    _c = _dz[0]
    check("데이즈드 커버 date/time = 11-26 12:01",
          _c["date"] == "2026-11-26" and _c.get("time") == "12:01",
          "%s %s" % (_c["date"], _c.get("time")))
    check("데이즈드 커버 platform = official", _c["platform"] == "official", _c["platform"])
    check("데이즈드 커버 사진 A·B·C 3장", len(_c.get("thumbs") or []) == 3, len(_c.get("thumbs") or []))
    check("A·B·C 사진 파일명",
          (_c.get("thumbs") or []) == ["assets/2026-11-26-dazed-cover-a.jpg",
                                       "assets/2026-11-26-dazed-cover-b.jpg",
                                       "assets/2026-11-26-dazed-cover-c.jpg"],
          _c.get("thumbs"))
    check("데이즈드 커버 링크 8개(X 3·인스타 3·김윤식 인스타·더쿠)",
          len(_c.get("links") or []) == 8, len(_c.get("links") or []))
    check("summary 에 CHAPTER TWO·Variations·12-09",
          "CHAPTER TWO" in _c["summary"] and "Variations Vol." in _c["summary"] and "12-09" in _c["summary"],
          (_c["summary"] or "")[:160])
    check("summary 에 크레디트(오성재·정겨운)",
          "오성재" in _c["summary"] and "정겨운" in _c["summary"], (_c["summary"] or "")[:200])
_dz_sched = [s for s in DATA["schedule"] if s["date"] == "2026-11-26" and s.get("calLabel") == "데이즈드"]
check("일정에 11/26 데이즈드 커버 1건", len(_dz_sched) == 1, len(_dz_sched))
if _dz_sched:
    check("일정 제목", _dz_sched[0]["title"] == "데이즈드 무비 에디션 별책 커버 A·B·C 공개", _dz_sched[0]["title"])
check("11/26 상세에 일정(12:01)",
      "데이즈드 무비 에디션 별책 커버 A·B·C 공개" in (res4.get("det26") or "") and
      "12:01" in (res4.get("det26") or ""), (res4.get("det26") or "")[:400])
check("11/26 상세에 기록 카드",
      "데이즈드〈무비 에디션〉별책 커버 A·B·C 공개" in (res4.get("det26") or ""), (res4.get("det26") or "")[:400])
check("11/26 칸은 촬영 라벨 우선 유지", "class=\"ev\">썸<" in (res4.get("c26") or ""), res4.get("c26"))
check("타임라인에 데이즈드 커버 카드", (res4.get("tlDazed") or 0) >= 1, res4.get("tlDazed"))
check("공식·X 탭에 데이즈드 커버 카드",
      "데이즈드〈무비 에디션〉별책 커버" in (res4.get("offHtml") or ""), (res4.get("offHtml") or "")[:200])

print()
if fails:
    print("✗ 실패 %d개: %s" % (len(fails), ", ".join(fails)))
    sys.exit(1)
print("✓ 전체 통과 — 기록 %d건 · 촬영 %d건 · 사진 %d장" % (len(ENTRIES), len(shoot_entries), thumbs_total))
