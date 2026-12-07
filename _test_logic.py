#!/usr/bin/env python3
"""index.html 의 앱 스크립트를 QuickJS로 실제 실행해 로직을 검증한다.

2026-12-06 개편 기준
  · 타임라인 없음 — 전체보기(인스타 피드 3열 격자)가 메인
  · 전체보기에서는 기사(press)·팬캠(fan)·촬영(shoot)을 빼고 사진·영상이 있는 게시물만
  · 대분류 10개: 전체보기 / 인스타 / 샤오홍슈 / 애닉이엔티 / 홍보 / 유튜브 / 라이브 / 팬캠 / 촬영 / 기사
    (+ 🗓 달력 · 🧍 전신샷)
  · 인스타·샤오홍슈는 윤식 본인 계정 게시물만, 애닉이엔티는 소속사, 홍보는 잡지·브랜드·매체,
    라이브는 생방송 다시보기 기록 (author 필드로 글쓴이를 적는다)
  · 게시물을 누르면 인스타 게시물 스타일 상세(프로필·날짜·좌우 캐러셀·점 인디케이터·원문 캡션·원문 링크)
  · 기사는 기사 목록 카드, 전신샷은 착장별 1컷 3:4 세로 그리드

DOM은 최소 스텁으로 대신하고, 렌더 결과 HTML을 세어 확인한다.
"""
import json
import pathlib
import re
import sys

import quickjs

ROOT = pathlib.Path(__file__).resolve().parent
HTML = (ROOT / "index.html").read_text(encoding="utf-8")
DATA = json.loads((ROOT / "archive.json").read_text(encoding="utf-8"))
ALL = DATA["entries"]
LOOKS = DATA.get("looks") or []
PLABEL = {p["id"]: p["label"] for p in DATA["platforms"]}
PIDS = [p["id"] for p in DATA["platforms"]]
CATS = ["all", "instagram", "xiaohongshu", "anicent", "promo", "youtube", "live", "fan", "shoot", "press"]
CHIP_LABELS = ["전체보기", "인스타", "샤오홍슈", "애닉이엔티", "홍보", "유튜브", "라이브", "팬캠", "촬영", "기사"]

m = re.search(r"<script>\s*(\(function\(\)\{.*?\}\)\(\);)\s*</script>", HTML, re.S)
if not m:
    sys.exit("앱 스크립트를 찾지 못했습니다")
APP = m.group(1)
if "</script" in APP.lower():
    sys.exit("스크립트에 </script 문자열이 있습니다")

fallback = json.dumps(DATA, ensure_ascii=True, separators=(",", ":"))


def tl(e):
    t = list(e.get("thumbs") or [])
    if not t and e.get("thumb"):
        t = [e["thumb"]]
    return t


def video_of_thumb(e, i):
    th = tl(e)
    if i < 0 or i >= len(th):
        return None
    src = th[i]
    for v in (e.get("videos") or []):
        if v and (v.get("thumb") == src or v.get("poster") == src):
            return v
    if e.get("videos"):
        return None
    mm = re.search(r"/youtube/([\w-]{6,})\.(?:jpe?g|png|webp)$", src, re.I)
    if mm:
        return {"name": mm.group(1)}
    return None


def plat_list(rows, pid):
    return [e for e in rows if e["platform"] == pid]


FEED = [e for e in ALL if e["platform"] not in ("press", "fan", "shoot") and tl(e)]
MEDIA = [e for e in ALL if tl(e)]
FAN = plat_list(ALL, "fan")
PRESS = plat_list(ALL, "press")
LIVE = plat_list(ALL, "live")
SHOOT = plat_list(ALL, "shoot")

harness = r"""
var __registry = {};
function El(id){
  this.id = id; this.innerHTML = ""; this.textContent = ""; this.value = "";
  this.hidden = false; this.attrs = {}; this._h = {}; this.style = {};
  this.className = ""; this.src = ""; this.parentNode = null;
}
El.prototype.setAttribute = function(k, v){ this.attrs[k] = String(v); if (k === "src") this.src = String(v); };
El.prototype.getAttribute = function(k){ return this.attrs[k]; };
El.prototype.removeAttribute = function(k){ delete this.attrs[k]; if (k === "src") this.src = ""; };
El.prototype.addEventListener = function(t, f){ this._h[t] = f; };
El.prototype.focus = function(){};
El.prototype.select = function(){};
El.prototype.closest = function(){ return null; };
El.prototype.querySelectorAll = function(){ return []; };
El.prototype.appendChild = function(){};

var __tabs = [];
["gallery", "profile"].forEach(function(v){
  var b = new El("tab-" + v);
  b.setAttribute("data-view", v);
  b.setAttribute("aria-selected", "false");
  __tabs.push(b);
});

var document = {
  readyState: "complete",
  body: new El("body"),
  getElementById: function(id){
    if (!__registry[id]) __registry[id] = new El(id);
    return __registry[id];
  },
  querySelectorAll: function(sel){ return sel === ".tab" ? __tabs : []; },
  querySelector: function(){ return null; },
  addEventListener: function(){}
};
var window = { scrollTo: function(){}, open: function(){} };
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
function tab(v){ for (var i=0;i<__tabs.length;i++) if (__tabs[i].attrs["data-view"]===v) return __tabs[i]; }
function fake(sel, val){
  return { target: { closest: function(s){ return s === sel ? { getAttribute: function(){ return val; } } : null; } } };
}

var out = {};
""".replace("FALLBACK", json.dumps(fallback)) + APP + r"""

var view = __registry["view"];

/* 1. 전체보기(메인) */
out.feedTiles = count(view.innerHTML, 'class="igtile');
out.feedImgs = count(view.innerHTML, '<img src="assets/');
out.feedMulti = count(view.innerHTML, 'class="igmulti"');
out.feedPlay = count(view.innerHTML, 'class="igplay"');
out.feedDates = count(view.innerHTML, 'class="igdate"');
out.feedPress = count(view.innerHTML, 'class="pcardx"');
out.feedNoBlurb = view.innerHTML.indexOf('class="cathead"') === -1;
out.hasPressIds = false;
PRESS_IDS.forEach(function(id){ if (view.innerHTML.indexOf('data-post="' + id + '"') !== -1) out.hasPressIds = true; });
out.hasFanIds = false;
FAN_IDS.forEach(function(id){ if (view.innerHTML.indexOf('data-post="' + id + '"') !== -1) out.hasFanIds = true; });
out.hasShootIds = false;
SHOOT_IDS.forEach(function(id){ if (view.innerHTML.indexOf('data-post="' + id + '"') !== -1) out.hasShootIds = true; });
out.badHtml = view.innerHTML.indexOf("undefined") !== -1 || view.innerHTML.indexOf("NaN") !== -1;
out.countText = __registry["count"].innerHTML;
out.infoText = __registry["info"].innerHTML;

/* 1b. 대분류 칩 */
out.chips = count(__registry["chips"].innerHTML, 'data-platform="');
out.chipHTML = String(__registry["chips"].innerHTML || "");
out.chipLabels = (out.chipHTML.match(/<\/span>([^<]+)<span class="n">/g) || []).map(function(x){
  return x.replace("</span>", "").replace('<span class="n">', "");
});
out.chipAllPressed = out.chipHTML.indexOf('data-platform="all" aria-pressed="true"') !== -1;

/* 2. 플랫폼별 인스타 스타일 */
function chip(id){
  __registry["chips"]._h["click"](fake("[data-platform]", id));
}
function tilesOf(){ return count(view.innerHTML, 'class="igtile'); }
function mixed(pid){
  var bad = 0;
  ALL_IDS.forEach(function(e){ if (e.platform !== pid && view.innerHTML.indexOf('data-post="' + e.id + '"') !== -1) bad++; });
  return bad;
}
out.plat = {};
["instagram", "xiaohongshu", "anicent", "promo", "youtube", "live", "fan", "shoot"].forEach(function(pid){
  chip(pid);
  out.plat[pid] = { tiles: tilesOf(), mixed: mixed(pid), html: String(view.innerHTML) };
});
chip("all");
out.backTiles = tilesOf();

/* 3. 기사 */
chip("press");
out.pressCards = count(view.innerHTML, 'class="pcardx"');
out.pressLinks = count(view.innerHTML, 'class="pcx-link"');
out.pressDates = count(view.innerHTML, 'class="pcx-date"');
out.pressTitles = count(view.innerHTML, 'class="pcx-title"');
out.pressSums = count(view.innerHTML, 'class="pcx-sum"');
out.pressHasTiles = count(view.innerHTML, 'class="igtile');
out.pressFirstHref = String((view.innerHTML.match(/class="pcx-title"><a href="([^"]+)"/) || ["",""])[1]);
chip("all");

/* 4. 인스타 게시물 스타일 상세 */
function openPost(id){
  __registry["view"]._h["click"](fake("[data-post]", id));
}
function postInfo(){
  return {
    hidden: __registry["post"].hidden === true ? "closed" : "open",
    name: String(__registry["postname"].textContent || ""),
    handle: String(__registry["posthandle"].textContent || ""),
    date: String(__registry["postdate"].textContent || ""),
    img: String(__registry["postimg"].src || ""),
    imgHidden: __registry["postimg"].hidden === true,
    dots: count(__registry["postdots"].innerHTML, 'class="pdot'),
    dotsOn: count(__registry["postdots"].innerHTML, 'pdot on'),
    dotsHtml: String(__registry["postdots"].innerHTML || ""),
    cap: String(__registry["postcap"].textContent || ""),
    capHidden: __registry["postcap"].hidden === true,
    capKoHtml: String(__registry["postcapko"].innerHTML || ""),
    capKoHidden: __registry["postcapko"].hidden === true,
    tags: String(__registry["posttags"].innerHTML || ""),
    meta: String(__registry["postmeta"].textContent || ""),
    links: String(__registry["postlinks"].innerHTML || ""),
    prevHidden: __registry["postprev"].hidden === true,
    nextHidden: __registry["postnext"].hidden === true,
    playHidden: __registry["postplay"].hidden === true,
    phHidden: __registry["postph"].hidden === true
  };
}
openPost(MULTI_ID);
out.multi = postInfo();
out.multiBadHtml = __registry["post"].innerHTML.indexOf("undefined") !== -1;
out.multiDotsOnIdx = String(out.multi.dotsHtml).indexOf("pdot on");
__registry["post"]._h["click"](fake("[data-pnav]", "1"));
out.multiNext = postInfo();
out.multiStepChanged = out.multiNext.img !== out.multi.img;
out.multiDotsMoved = out.multiNext.dotsHtml.indexOf("pdot on") > out.multiDotsOnIdx;
__registry["post"]._h["click"](fake("[data-pnav]", "-1"));
out.multiBackImg = postInfo().img;
__registry["post"]._h["click"](fake("[data-pclose]", "1"));
out.multiClosed = __registry["post"].hidden === true;

openPost(SINGLE_ID);
out.single = postInfo();
__registry["post"]._h["click"](fake("[data-pclose]", "1"));

openPost(CAP_ID);
out.capPost = postInfo();
__registry["post"]._h["click"](fake("[data-pclose]", "1"));
openPost(NOCAP_ID);
out.nocapPost = postInfo();
__registry["post"]._h["click"](fake("[data-pclose]", "1"));

openPost(KO_ID);
out.koPost = postInfo();
__registry["post"]._h["click"](fake("[data-pclose]", "1"));
openPost(NOKO_ID);
out.nokoPost = postInfo();
__registry["post"]._h["click"](fake("[data-pclose]", "1"));

openPost(AUTHOR_ID);
out.authorPost = postInfo();
__registry["post"]._h["click"](fake("[data-pclose]", "1"));

/* 전체보기 첫 타일 = 최신 게시물 */
openPost(FIRST_ID);
out.first = postInfo();
__registry["post"]._h["click"](fake("[data-zoom]", "0"));
out.lbFromPost = __registry["lb"].hidden === false;
out.lbEntry = String(__registry["lbdetail"].attrs["data-entry"] || "");
out.lbPos = String(__registry["lbpos"].textContent || "");
__registry["lbclose"]._h["click"]({ stopPropagation: function(){} });
__registry["post"]._h["click"](fake("[data-pclose]", "1"));

/* 6. 달력 */
out.calHiddenDefault = __registry["cal"].hidden === true;
__registry["chipcal"]._h["click"]({});
out.calShown = __registry["cal"].hidden === false;
out.calCells = count(__registry["cal"].innerHTML, 'class="calcell');
out.calNav = count(__registry["cal"].innerHTML, 'data-calnav');
out.calHTML = String(__registry["cal"].innerHTML || "");
function calCell(ds){ __registry["cal"]._h["click"](fake("[data-caldate]", ds)); }
calCell("2026-12-02");
out.detDec2 = String(__registry["cal"].innerHTML || "");
calCell("2026-12-02");
out.detClosed = count(__registry["cal"].innerHTML, 'class="caldet"');
calCell("2026-12-19");
out.detDec19 = String(__registry["cal"].innerHTML || "");
__registry["cal"]._h["click"](fake("[data-calgoday]", "2026-12-02"));
out.dateFilterTiles = count(view.innerHTML, 'class="igtile');
out.dateBar = view.innerHTML.indexOf('class="datebar"') !== -1;
out.dateFilterOnlyDay = true;
ALL_IDS.forEach(function(e){
  if (e.date !== "2026-12-02" && view.innerHTML.indexOf('data-post="' + e.id + '"') !== -1) out.dateFilterOnlyDay = false;
});
__registry["cleardate"]._h["click"]({});
out.afterClearDateTiles = count(view.innerHTML, 'class="igtile');
__registry["chipcal"]._h["click"]({});
out.calHiddenAgain = __registry["cal"].hidden === true;

/* 7. 정렬 */
__registry["sort-asc"]._h["click"]({});
out.ascFirst = String((view.innerHTML.match(/data-post="([^"]+)"/) || ["",""])[1]);
out.ascPressed = __registry["sort-asc"].attrs["aria-pressed"] + "/" + __registry["sort-desc"].attrs["aria-pressed"];
__registry["sort-desc"]._h["click"]({});
out.descFirst = String((view.innerHTML.match(/data-post="([^"]+)"/) || ["",""])[1]);

/* 8. 검색 */
__registry["q"].value = "마카오";
__registry["q"]._h["input"]();
out.searchTiles = count(view.innerHTML, 'class="igtile');
out.searchInfo = __registry["info"].innerHTML;
__registry["q"].value = "없는키워드zzz";
__registry["q"]._h["input"]();
out.emptyShown = view.innerHTML.indexOf("조건에 맞는 게시물이 없어요") !== -1;
out.emptyBtn = view.innerHTML.indexOf("reset-filters") !== -1;
__registry["reset-filters"]._h["click"]({});
out.afterReset = count(view.innerHTML, 'class="igtile');

/* 9. 사진 전체(갤러리) */
tab("gallery")._h["click"]();
out.gTiles = count(view.innerHTML, 'class="gtile');
out.gImgs = count(view.innerHTML, '<img src="assets/');
out.tabSel = __tabs.map(function(b){ return b.attrs["data-view"] + ":" + b.attrs["aria-selected"]; }).join(",");
(function(){
  var mm = /class="gtile[^"]*" type="button" data-shot="(\d+)"/.exec(view.innerHTML);
  out.gShot = mm ? Number(mm[1]) : -1;
  if (mm){
    __registry["view"]._h["click"](fake("[data-shot]", String(mm[1])));
    out.gLbOpen = __registry["lb"].hidden === false;
    out.gLbEntry = String(__registry["lbdetail"].attrs["data-entry"] || "");
    __registry["lbclose"]._h["click"]({ stopPropagation: function(){} });
  }
})();

/* 10. 프로필·일정 */
tab("profile")._h["click"]();
out.olinks = count(view.innerHTML, 'class="olink"');
out.sitems = count(view.innerHTML, 'class="sitem"');
out.ddays = count(view.innerHTML, 'class="dday');
out.hasName = view.innerHTML.indexOf("김윤식") !== -1;
out.goFeed = view.innerHTML.indexOf("go-feed") !== -1;
__registry["go-feed"]._h["click"]({});
out.afterGoFeedTiles = count(view.innerHTML, 'class="igtile');

/* 13. 전신샷 구역 */
out.lookPressed0 = String(__registry["chiplook"].attrs["aria-pressed"] || "");
out.lookChipText = String(__registry["chiplook"].innerHTML || "");
__registry["chiplook"]._h["click"]({});
out.lookPressed1 = String(__registry["chiplook"].attrs["aria-pressed"] || "");
out.lookTiles = count(view.innerHTML, 'class="looktile');
out.lookImgs = count(view.innerHTML, '<img src="assets/');
out.lookBadges = count(view.innerHTML, 'class="lbadge');
out.lookCalHidden = __registry["cal"].hidden === true;
out.lookBadHtml = view.innerHTML.indexOf("undefined") !== -1;
out.lookInfo = String(__registry["info"].innerHTML || "");
out.lookBadShots = 0;
LOOK_SHOTS.forEach(function(src){ if (view.innerHTML.indexOf('src="' + src + '"') === -1) out.lookBadShots++; });
(function(){
  var mm = /class="looktile" data-shot="(\d+)"/.exec(view.innerHTML);
  out.lookShot = mm ? Number(mm[1]) : -1;
  if (mm){
    __registry["view"]._h["click"](fake("[data-shot]", String(mm[1])));
    out.lookLbOpen = __registry["lb"].hidden === false;
    out.lookLbEntry = String(__registry["lbdetail"].attrs["data-entry"] || "");
    __registry["lbclose"]._h["click"]({ stopPropagation: function(){} });
  }
})();
__registry["chiplook"]._h["click"]({});
out.lookClosed = count(view.innerHTML, 'class="looktile') === 0;
out.afterLooksTiles = count(view.innerHTML, 'class="igtile');
__registry["chiplook"]._h["click"]({});
__registry["chips"]._h["click"](fake("[data-platform]", "fan"));
out.looksOffByPlatform = String(__registry["chiplook"].attrs["aria-pressed"]) === "false";
__registry["chips"]._h["click"](fake("[data-platform]", "all"));
out.afterLooksReset = count(view.innerHTML, 'class="igtile');

/* 12. 수정 메모 */
openPost(MULTI_ID);
__registry["post"]._h["click"](fake("[data-zoom]", "0"));
out.memoPanel = __registry["lbmemo"].hidden === false;
out.memoTarget = String(__registry["lbmtarget"].textContent || "");
__registry["lbmtext"].value = "10/19 MLB로 이동";
__registry["lbmsave"]._h["click"]({ stopPropagation: function(){} });
out.memoStore = Object.keys(JSON.parse(__ls["yunsik:memos"] || "{}")).length;
out.memoBar = __registry["memobar"].hidden === false;
out.memoKey = Object.keys(JSON.parse(__ls["yunsik:memos"] || "{}"))[0] || "";
__registry["lbclose"]._h["click"]({ stopPropagation: function(){} });
__registry["post"]._h["click"](fake("[data-pclose]", "1"));
openPost(MULTI_ID);
__registry["post"]._h["click"](fake("[data-memo]", MULTI_ID));
out.memoModal = __registry["memobox"].hidden === false;
__registry["memotext"].value = "날짜 2026-09-24";
__registry["memosave"]._h["click"]({});
out.memoModalClosed = __registry["memobox"].hidden === true;
out.memoStore2 = Object.keys(JSON.parse(__ls["yunsik:memos"] || "{}")).length;
__registry["memocopy"]._h["click"]({});
out.copyShown = __registry["copybox"].hidden === false;
out.copyText = String(__registry["copytext"].value || "");
__registry["copyclose"]._h["click"]({});
__registry["post"]._h["click"](fake("[data-pclose]", "1"));
out.tagKeySep = __ls["yunsik:tagOverrides"] === undefined;

/* 14. 태그 → 키워드 검색 */
openPost(MULTI_ID);
var kw = String((__registry["posttags"].innerHTML.match(/data-kw="([^"]+)"/) || ["",""])[1]);
out.kw = kw;
__registry["post"]._h["click"](fake("[data-kw]", kw));
out.kwClosed = __registry["post"].hidden === true;
out.kwQ = String(__registry["q"].value || "");
out.kwTiles = count(view.innerHTML, 'class="igtile');
__registry["reset-filters"]._h["click"]({});
out.kwReset = count(view.innerHTML, 'class="igtile');

JSON.stringify(out);
"""


def pick(pred, key, rev=True):
    rows = [e for e in MEDIA if pred(e)]
    rows.sort(key=key, reverse=rev)
    return rows[0]


multi = [e for e in MEDIA if 1 < len(tl(e)) <= 12][0]
single = [e for e in MEDIA if len(tl(e)) == 1][0]
cap_post = [e for e in MEDIA if e["caption"].strip()][0]
nocap_post = [e for e in MEDIA if not e["caption"].strip()][0]
ko_post = [e for e in MEDIA if (e.get("captionKo") or "").strip()][0]
noko_post = [e for e in MEDIA if e["caption"].strip() and not (e.get("captionKo") or "").strip()][0]
author_post = [e for e in MEDIA if e.get("author")][0]
first_feed = max(FEED, key=lambda e: (e["date"], e.get("time") or ""))

harness = harness.replace("PRESS_IDS", json.dumps([e["id"] for e in PRESS]))
harness = harness.replace("FAN_IDS", json.dumps([e["id"] for e in FAN]))
harness = harness.replace("SHOOT_IDS", json.dumps([e["id"] for e in SHOOT]))
harness = harness.replace("LOOK_SHOTS", json.dumps([it["shot"] for it in LOOKS]))
harness = harness.replace("ALL_IDS", json.dumps([e["id"] for e in ALL]))
harness = harness.replace("MULTI_ID", json.dumps(multi["id"]))
harness = harness.replace("SINGLE_ID", json.dumps(single["id"]))
harness = harness.replace("NOCAP_ID", json.dumps(nocap_post["id"]))
harness = harness.replace("CAP_ID", json.dumps(cap_post["id"]))
harness = harness.replace("NOKO_ID", json.dumps(noko_post["id"]))
harness = harness.replace("KO_ID", json.dumps(ko_post["id"]))
harness = harness.replace("AUTHOR_ID", json.dumps(author_post["id"]))
harness = harness.replace("FIRST_ID", json.dumps(first_feed["id"]))

ctx = quickjs.Context()
result = json.loads(ctx.eval(harness))

fails = []


def check(name, cond, extra=""):
    print(("  ✓ " if cond else "  ✗ ") + name + ((" — " + str(extra)) if extra != "" else ""))
    if not cond:
        fails.append(name)


print("[0] 데이터 분류")
check("기록 409건", len(ALL) == 409, len(ALL))
check("플랫폼 순서 = 인스타·샤오홍슈·애닉이엔티·홍보·유튜브·라이브·팬캠·촬영·기사",
      PIDS == ["instagram", "xiaohongshu", "anicent", "promo", "youtube", "live", "fan", "shoot", "press"], PIDS)
check("플랫폼 라벨 = 인스타·샤오홍슈·애닉이엔티·홍보·유튜브·라이브·팬캠·촬영·기사",
      [PLABEL[p] for p in PIDS] == ["인스타", "샤오홍슈", "애닉이엔티", "홍보", "유튜브", "라이브", "팬캠", "촬영", "기사"],
      [PLABEL[p] for p in PIDS])
check("모든 기록 tags 는 1개", all(len(e["tags"]) == 1 for e in ALL))
check("caption 키는 모두 있고 문자열", all(isinstance(e["caption"], str) for e in ALL))
check("captionKo 는 원문이 있는 게시물에만",
      all(isinstance(e["captionKo"], str) and e["captionKo"].strip() and e["caption"].strip()
          for e in ALL if "captionKo" in e))
check("captionKo 는 원문과 다름", all(e["captionKo"].strip() != e["caption"].strip() for e in ALL if "captionKo" in e))
check("AI 요약(summary) 필드 없음", all("summary" not in e for e in ALL))
check("인스타는 윤식 본인만 author 없음 (%d건)" % len(plat_list(ALL, "instagram")),
      all(not e.get("author") for e in plat_list(ALL, "instagram")))
check("샤오홍슈는 윤식 본인만 (%d건)" % len(plat_list(ALL, "xiaohongshu")),
      len(plat_list(ALL, "xiaohongshu")) == 65 and all(not e.get("author") for e in plat_list(ALL, "xiaohongshu")))
check("애닉이엔티는 소속사 게시물만 (%d건)" % len(plat_list(ALL, "anicent")),
      len(plat_list(ALL, "anicent")) == 46 and all(e.get("author") == "애닉이엔티" for e in plat_list(ALL, "anicent")))
check("홍보는 다른 계정 게시물만 (%d건)" % len(plat_list(ALL, "promo")),
      all(e.get("author") for e in plat_list(ALL, "promo")))
check("라이브 %d건 — 전부 생방송 기록" % len(LIVE),
      len(LIVE) == 23 and all("라이브" in e["title"] for e in LIVE), len(LIVE))
check("라이브에 인스타·프롬·도우인·샤오홍슈 라이브", {"인스타 라이브", "프롬 라이브", "도우인 라이브", "샤오홍슈 라이브"} <=
      {e["tags"][0] for e in LIVE}, sorted({e["tags"][0] for e in LIVE}))
check("유튜브에는 라이브 다시보기가 섞이지 않음",
      not any(re.search(r"인스타그램 라이브|Fromm Live|도우인 라이브", l["label"]) for e in plat_list(ALL, "youtube") for l in e["links"]))
check("촬영 5건 — 전부 사진 없음", len(SHOOT) == 5 and all(not tl(e) for e in SHOOT))
check("기사 3건", len(PRESS) == 3, len(PRESS))
check("전신샷 %d착장" % len(LOOKS), 20 <= len(LOOKS) <= 60, len(LOOKS))

print()
print("[1] 전체보기 (메인)")
check("첫 화면이 전체보기 — 게시물 타일 %d개" % len(FEED), result["feedTiles"] == len(FEED),
      "%s vs %s" % (result["feedTiles"], len(FEED)))
check("타일마다 대표 썸네일 1장", result["feedImgs"] == len(FEED), "%s vs %s" % (result["feedImgs"], len(FEED)))
exp_multi = len([e for e in FEED if len(tl(e)) > 1])
check("2장 이상 묶음에 멀티포토 배지 %d개" % exp_multi, result["feedMulti"] == exp_multi,
      "%s vs %s" % (result["feedMulti"], exp_multi))
exp_play = len([e for e in FEED if video_of_thumb(e, 0)])
check("영상 게시물에 재생 아이콘 %d개" % exp_play, result["feedPlay"] == exp_play,
      "%s vs %s" % (result["feedPlay"], exp_play))
check("타일마다 날짜", result["feedDates"] == len(FEED), result["feedDates"])
check("전체보기에 기사 카드 없음", result["feedPress"] == 0, result["feedPress"])
check("전체보기에 기사 항목 없음", result["hasPressIds"] is False)
check("전체보기에 팬캠 항목 없음", result["hasFanIds"] is False)
check("전체보기에 촬영 항목 없음", result["hasShootIds"] is False)
check("전체보기 상단 사설 박스 없음", result["feedNoBlurb"] is True)
check("undefined/NaN 없음", not result["badHtml"])
check("헤더 총 건수", str(len(ALL)) in result["countText"], result["countText"])
exp_photos = sum(len(tl(e)) for e in ALL)
check("정보줄 기록·사진 수", ("<b>%d</b> 기록" % len(ALL)) in result["infoText"] and
      ("사진 <b>{:,}</b>장".format(exp_photos)) in result["infoText"], result["infoText"])

print()
print("[1b] 대분류 칩")
check("칩 10개", result["chips"] == 10, result["chips"])
check("칩 이름", result["chipLabels"] == CHIP_LABELS, result["chipLabels"])
check("전체보기 칩이 선택 상태", result["chipAllPressed"] is True)

print()
print("[2] 플랫폼별 인스타 스타일 그리드")
for pid in ("instagram", "xiaohongshu", "anicent", "promo", "youtube", "live", "fan", "shoot"):
    rows = plat_list(ALL, pid)
    got = result["plat"][pid]
    check("%s 타일 %d개" % (PLABEL[pid], len(rows)), got["tiles"] == len(rows), "%s vs %s" % (got["tiles"], len(rows)))
    check("%s 탭에 다른 플랫폼 안 섞임" % PLABEL[pid], got["mixed"] == 0, got["mixed"])
xhs = result["plat"]["xiaohongshu"]
check("샤오홍슈 탭 %d개 — 빈 안내 문구 없음" % len(plat_list(ALL, "xiaohongshu")),
      xhs["tiles"] == len(plat_list(ALL, "xiaohongshu")) and "샤오홍슈 게시물이 아직 없어요" not in xhs["html"], xhs["tiles"])
check("전체보기로 복귀", result["backTiles"] == len(FEED), result["backTiles"])

print()
print("[3] 기사 전용")
check("기사 카드 %d개" % len(PRESS), result["pressCards"] == len(PRESS), "%s vs %s" % (result["pressCards"], len(PRESS)))
check("카드마다 날짜·제목", result["pressDates"] == len(PRESS) and result["pressTitles"] == len(PRESS),
      "%s / %s" % (result["pressDates"], result["pressTitles"]))
check("기사 카드에 AI 요약 없음", result["pressSums"] == 0, result["pressSums"])
check("카드마다 원문 링크", result["pressLinks"] == len(PRESS), "%s vs %s" % (result["pressLinks"], len(PRESS)))
check("기사 탭에 사진 격자 없음", result["pressHasTiles"] == 0, result["pressHasTiles"])
check("첫 기사 원문 주소", result["pressFirstHref"].startswith("https://"), result["pressFirstHref"])

print()
print("[4] 인스타 게시물 스타일 상세")
mu = result["multi"]
check("게시물 열림", mu["hidden"] == "open", mu["hidden"])
check("프로필 이름", mu["name"] == "김윤식", mu["name"])
check("플랫폼 핸들 표기", mu["handle"] != "", mu["handle"])
check("날짜 표기", re.match(r"^\d{4}\.\d{2}\.\d{2}", mu["date"] or "") is not None, mu["date"])
check("대표 사진 표시", mu["img"].startswith("assets/") and mu["imgHidden"] is False, mu["img"])
check("점 인디케이터 %d개 (사진 장수만큼)" % len(tl(multi)), mu["dots"] == len(tl(multi)),
      "%s vs %s" % (mu["dots"], len(tl(multi))))
check("첫 점이 활성", mu["dotsOn"] == 1, mu["dotsOn"])
check("좌우 캐러셀 버튼", mu["prevHidden"] is False and mu["nextHidden"] is False)
check("원문 캡션이 있는 게시물은 그대로", result["capPost"]["cap"] == cap_post["caption"] and
      result["capPost"]["capHidden"] is False, result["capPost"]["cap"][:40])
check("원문 캡션 없는 게시물은 비움", result["nocapPost"]["cap"] == "" and result["nocapPost"]["capHidden"] is True,
      repr(result["nocapPost"]["cap"])[:40])
check("번역 있는 게시물 — 원문 그대로 + 아래에 한국어 번역",
      result["koPost"]["cap"] == ko_post["caption"] and result["koPost"]["capHidden"] is False and
      ko_post["captionKo"] in result["koPost"]["capKoHtml"] and "한국어 번역" in result["koPost"]["capKoHtml"] and
      result["koPost"]["capKoHidden"] is False,
      result["koPost"]["capKoHtml"][:60])
check("번역 없는 게시물 — 번역 블록 숨김",
      result["nokoPost"]["capKoHtml"] == "" and result["nokoPost"]["capKoHidden"] is True,
      repr(result["nokoPost"]["capKoHtml"])[:40])
check("다른 계정 게시물은 글쓴이 표시", result["authorPost"]["name"] == author_post["author"],
      "%r vs %r" % (result["authorPost"]["name"], author_post["author"]))
check("태그 버튼", mu["tags"].count('data-kw="') >= 1, mu["tags"][:60])
check("플랫폼·종류 메타", mu["meta"] != "", mu["meta"])
check("원문·크게 보기 링크", ('href="http' in mu["links"]) and ('data-zoom=' in mu["links"]), mu["links"][:80])
check("다음 사진으로 넘김", result["multiStepChanged"] is True)
check("넘기면 점 인디케이터 이동", result["multiDotsMoved"] is True)
check("이전 사진으로 복귀", result["multiBackImg"] == mu["img"], result["multiBackImg"])
check("게시물 닫기", result["multiClosed"] is True)
check("상세에 undefined 없음", result["multiBadHtml"] is False)
sg = result["single"]
check("사진 1장 게시물은 캐러셀·점 없음", sg["prevHidden"] is True and sg["dots"] == 0)
check("첫 타일 = 최신 게시물", result["first"]["img"].startswith("assets/"), result["first"]["img"])
check("게시물 사진 클릭 → 전체화면 뷰어", result["lbFromPost"] is True)
check("뷰어가 그 게시물", result["lbEntry"] == first_feed["id"], result["lbEntry"])
check("뷰어 순번 표기", "/" in result["lbPos"], result["lbPos"])

print()
print("[6] 달력")
check("기본은 접힘", result["calHiddenDefault"] is True)
check("🗓 달력 버튼으로 펼침", result["calShown"] is True)
check("달력 칸 렌더", result["calCells"] >= 28, result["calCells"])
check("월 이동 버튼 2개", result["calNav"] == 2, result["calNav"])
check("12/2 날짜 상세 — 일정·시간", 'class="caldet"' in result["detDec2"] and "JTBC" in result["detDec2"])
check("같은 날짜 다시 → 상세 닫힘", result["detClosed"] == 0, result["detClosed"])
check("12/19 단독 팬미팅 일정", "반가워요" in result["detDec19"] or "팬미팅" in result["detDec19"], result["detDec19"][:80])
check("날짜 상세 → 그 날짜만 보기", result["dateBar"] is True and result["dateFilterOnlyDay"] is True)
check("그 날짜 게시물만 (%d건)" % len([e for e in FEED if e["date"] == "2026-12-02"]),
      result["dateFilterTiles"] == len([e for e in FEED if e["date"] == "2026-12-02"]), result["dateFilterTiles"])
check("날짜 필터 해제", result["afterClearDateTiles"] == len(FEED), result["afterClearDateTiles"])
check("달력 다시 접힘", result["calHiddenAgain"] is True)

print()
print("[7] 정렬·검색")
oldest_feed = min(FEED, key=lambda e: (e["date"], e.get("time") or ""))
check("과거순 첫 게시물", result["ascFirst"] == oldest_feed["id"], result["ascFirst"])
check("정렬 토글 상태", result["ascPressed"] == "true/false", result["ascPressed"])
check("최신순 복귀", result["descFirst"] == first_feed["id"], result["descFirst"])
q_hits = [e for e in FEED
          if "마카오" in " ".join([e["title"], e["caption"], e.get("captionKo") or "", e["date"],
                                   " ".join(e["tags"]), PLABEL[e["platform"]]])]
check("'마카오' 결과 %d개" % len(q_hits), result["searchTiles"] == len(q_hits),
      "%s vs %s" % (result["searchTiles"], len(q_hits)))
check("빈 결과 안내", result["emptyShown"] is True)
check("초기화 후 전체 복귀", result["afterReset"] == len(FEED), result["afterReset"])

print()
print("[9] 사진 전체(갤러리)")
exp_g = sum(len(tl(e)) for e in ALL)
exp_gtiles = exp_g + len([e for e in ALL if not tl(e)])
check("갤러리 타일 = 모든 사진 %d장 + 사진 없는 기록 %d칸" % (exp_g, len([e for e in ALL if not tl(e)])),
      result["gTiles"] == exp_gtiles, "%s vs %s" % (result["gTiles"], exp_gtiles))
check("갤러리 사진 수", result["gImgs"] == exp_g, result["gImgs"])
check("탭 선택 상태", result["tabSel"] == "gallery:true,profile:false", result["tabSel"])
check("갤러리 타일 → 전체화면 뷰어", result.get("gLbOpen") is True, result.get("gLbOpen"))

print()
print("[10] 프로필·일정")
check("공식 링크", result["olinks"] == len(DATA["official"]), result["olinks"])
check("일정", result["sitems"] == len(DATA["schedule"]), result["sitems"])
check("D-day 칩", result["ddays"] == len(DATA["schedule"]), result["ddays"])
check("프로필 이름", result["hasName"] is True)
check("전체보기로 버튼", result["goFeed"] is True)
check("프로필 → 전체보기 복귀", result["afterGoFeedTiles"] == len(FEED), result["afterGoFeedTiles"])

print()
print("[13] 전신샷 구역")
check("전신샷 버튼 처음엔 꺼짐", result["lookPressed0"] == "false", result["lookPressed0"])
check("전신샷 버튼 착장 수", ("전신샷" in result["lookChipText"]) and (str(len(LOOKS)) in result["lookChipText"]),
      result["lookChipText"])
check("전신샷 누르면 열림", result["lookPressed1"] == "true", result["lookPressed1"])
check("전신샷 타일 %d장" % len(LOOKS), result["lookTiles"] == len(LOOKS), result["lookTiles"])
check("전신샷 사진 %d장" % len(LOOKS), result["lookImgs"] == len(LOOKS), result["lookImgs"])
check("전신샷 = 기록의 사진 그대로", result["lookBadShots"] == 0, result["lookBadShots"])
check("전신샷 날짜 배지", result["lookBadges"] == len(LOOKS), result["lookBadges"])
check("전신샷 정보줄", "착장" in result["lookInfo"], result["lookInfo"])
check("전신샷엔 달력 숨김", result["lookCalHidden"] is True)
check("전신샷 undefined 없음", not result["lookBadHtml"])
check("전신샷 타일 → 전체화면 뷰어", result.get("lookLbOpen") is True, result.get("lookLbOpen"))
check("다시 누르면 닫힘", result["lookClosed"] is True)
check("닫으면 전체보기 복귀", result["afterLooksTiles"] == len(FEED), result["afterLooksTiles"])
check("플랫폼 누르면 전신샷 꺼짐", result["looksOffByPlatform"] is True)
check("전신샷 후 전체보기 복귀", result["afterLooksReset"] == len(FEED), result["afterLooksReset"])

print()
print("[12] 수정 메모")
check("라이트박스에 사진 메모", result["memoPanel"] is True)
check("메모 대상 = 기록ID·날짜·파일명",
      bool(re.search(r"\d{4}\.\d{2}\.\d{2}", result["memoTarget"])) and
      (".jpg" in result["memoTarget"] or ".png" in result["memoTarget"]) and multi["id"] in result["memoTarget"],
      result["memoTarget"])
check("메모 저장", result["memoStore"] == 1, result["memoStore"])
check("저장 키 = 사진(기록ID:번호)", result["memoKey"].startswith("p:" + multi["id"] + ":"), result["memoKey"])
check("플로팅 메모 바", result["memoBar"] is True)
check("게시물 메모 모달", result["memoModal"] is True)
check("게시물 메모 저장·닫힘", result["memoModalClosed"] is True and result["memoStore2"] == 2,
      "%s / %s" % (result["memoModalClosed"], result["memoStore2"]))
check("모아 복사 창", result["copyShown"] is True)
check("복사 포맷 [기록ID | 날짜 | 파일명]",
      bool(re.search(r"^- \[[^\]|]+ \| \d{4}-\d{2}-\d{2}( \| [^\]]+)?\] .+", result["copyText"], re.M)),
      result["copyText"][:120])

print()
print("[14] 태그 → 키워드 검색")
check("게시물 태그 클릭 → 그 키워드로 검색", result["kwClosed"] is True and result["kwQ"] == result["kw"],
      "%r / %r" % (result["kwQ"], result["kw"]))
check("키워드 결과 있음", result["kwTiles"] > 0, result["kwTiles"])
check("초기화 후 전체 복귀", result["kwReset"] == len(FEED), result["kwReset"])

print()
if fails:
    print("실패 %d건: %s" % (len(fails), fails))
    sys.exit(1)
print("QuickJS 로직 검증 전부 통과 — 기록 %d건 · 전체보기 %d개 묶음 · 사진 %d장 · 인스타 %d · 라이브 %d · 팬캠 %d · 기사 %d · 전신샷 %d착장"
      % (len(ALL), len(FEED), sum(len(tl(e)) for e in FEED), len(plat_list(ALL, "instagram")), len(LIVE), len(FAN),
         len(PRESS), len(LOOKS)))
