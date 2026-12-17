#!/usr/bin/env python3
"""index.html 의 앱 스크립트를 QuickJS로 실제 실행해 로직을 검증한다.

2026-12-08 개편 기준
  · 탭은 사진 전체 · 🕒 타임라인 · 프로필(·일정) 세 개 — 메인은 전체보기(인스타 피드 3열 격자)
  · 🕒 타임라인 — 정거장 38개를 번호 없이 보라 노선·원으로 잇고, 최신 정거장이 맨 위(최근 기간부터 내림차순), 왼쪽 대표 사진(32개 채움 · 5개 빈 자리)
    + 이름·날짜 / 품목 한 줄 요약 / 기록 건수('N ›')만 보여 준다. 정거장을 누르면 그 자리의 기록이 열리고,
    정거장을 연 히스토리는 한 칸씩 쌓여 뒤로가기로 목록으로 돌아온다
  · 정거장을 열면 기록을 올린 매체(플랫폼 + 글쓴이)별로 세로 섹션이 나열되고, 섹션 안 사진·영상 카드는
    손가락으로 옆으로 밀어 넘기는 가로 줄에 놓인다 — 매체 헤더에 플랫폼 배지·매체명·장수, 카드를 누르면
    그 정거장 전체를 이어서 넘기는 크게 보기가 열린다 (2026-12-09)
  · 전체보기에서는 기사(press)·팬캠(fan)을 빼고 사진·영상이 있는 게시물만 — 사진 없는 촬영 일정도 빠진다
  · 대분류 13개: 전체보기 / 인스타 / 샤오홍슈 / 웨이보 / 애닉이엔티 / 홍보 / 유튜브 / 잡지 / 팬미팅 / 라이브 / 팬캠 / 촬영 / 기사
    (+ 🗓 달력 · 🧍 전신샷)
  · 인스타·샤오홍슈는 윤식 본인 계정 게시물만, 애닉이엔티는 소속사, 홍보는 브랜드·매체 영상,
    라이브는 생방송 다시보기 기록 (author 필드로 글쓴이를 적는다)
  · 유튜브에는 2022 한국가스공사 `구석구석` 8편만 — 단톡방에서 돌던 클립·짤은 팬캠,
    브랜드 광고·캠페인 영상은 홍보, 매거진 영상은 잡지에 모았고, 웨이보 원문 게시물(weibo.com·m.weibo.cn)은 웨이보 탭으로 옮겼다
  · 웨이보 탭 아이콘은 작은 웨이보 눈 로고(인라인 SVG) — 이모지 💬 아님
  · 휴대폰 뒤로가기(popstate)로 상세·라이트박스·메모 시트를 맨 위부터 하나씩 닫는다
  · 게시물을 누르면 인스타 게시물 스타일 상세(프로필·날짜·좌우 캐러셀·점 인디케이터·원문 캡션·원문 링크)
  · 기사는 기사 목록 카드, 전신샷은 착장별 1컷 3:4 세로 그리드
  · 사진을 크게 열면 그 사진의 기록 링크만 보인다 — 사진 칸에는 '▶ 영상 보기'·'Drive 영상 폴더'·'영상 N · …mp4' 같은
    영상 링크를 붙이지 않고(모든 글), 영상 칸·순수 영상 게시물에서만 그 영상 재생을 남긴다
  · 2026-12-09 — 게시글 하나에는 본체 영상 한 편만. 다른 날·다른 상황 영상(쇼츠)이 연관으로 붙어 있던 97건을 정리했고,
    10/20 쇼츠는 `2026-10-20-youtube-shorts` 로 따로 세웠다. 🎬 비하인드는 사용자가 고른 12건만.

DOM은 최소 스텁으로 대신하고, 렌더 결과 HTML을 세어 확인한다.
"""
import json
import os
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
CATS = ["all", "instagram", "xiaohongshu", "weibo", "anicent", "promo", "ambassador", "youtube",
        "magazine", "fanmeeting", "poca", "live", "fan", "shoot", "press"]
CHIP_LABELS = ["전체보기", "인스타", "샤오홍슈", "웨이보", "애닉이엔티", "행사", "앰배서더", "유튜브",
               "잡지", "브이로그", "인터뷰", "팬미팅", "포카·스캔본", "라이브", "팬캠", "촬영", "기사"]

# 🎬 비하인드 탭에 남길 10건 — 2026-12-09 사용자가 고른 12건에서
# 12-13 ‘요리하는 박정우’ 채널 북한산·글램핑 2건을 유튜브 탭으로만 옮겨 뺐다.
BEHIND_10 = [
    "2026-08-14-youtube",
    "2026-09-03-youtube",
    "2026-09-12-youtube",
    "2026-10-13-youtube",
    "2026-10-20-youtube",
    "2026-10-23-jungwoo-vlog-cannes",
    "2026-11-04-youtube",
    "2026-11-08-youtube",
    "2026-11-15-youtube",
    "2026-11-16-youtube",
]

YT_ID = re.compile(
    r"(?:youtube\.com/(?:watch\?v=|embed/|shorts/|live/|v/)|youtu\.be/)([\w-]{6,})", re.I)


def yt_ids(e):
    """그 기록의 링크에 달린 유튜브 영상 id 목록 (순서 유지)."""
    out = []
    for l in e.get("links") or []:
        m = YT_ID.search(str(l.get("url") or ""))
        if m:
            out.append(m.group(1))
    return out


ROUTE = DATA.get("route") or {}
RST = [st for p in ROUTE.get("periods") or [] for st in p.get("stations") or []]


def route_hay(e):
    return " ".join([e.get("title") or "", e.get("summary") or "", e.get("caption") or "",
                     e.get("captionKo") or "", e.get("date") or "",
                     " ".join(e.get("tags") or []), PLABEL.get(e["platform"], ""),
                     str(e.get("author") or ""), str(e.get("handle") or ""),
                     str(e.get("bundleTitle") or "")]).lower()


def route_rule_hit(r, e):
    if r.get("platforms") and e["platform"] not in r["platforms"]:
        return False
    if r.get("from") and e["date"] < r["from"]:
        return False
    if r.get("to") and e["date"] > r["to"]:
        return False
    if r.get("dates") and e["date"] not in r["dates"]:
        return False
    if r.get("tags") and not (set(r["tags"]) & set(e.get("tags") or [])):
        return False
    if r.get("kw") and not any(re.search(k, route_hay(e), re.I) for k in r["kw"]):
        return False
    for x in r.get("excl") or []:
        if re.search(x, route_hay(e), re.I):
            return False
    return True


def route_rows(st):
    return sorted([e for e in ALL if any(route_rule_hit(r, e) for r in st.get("rules") or [])],
                  key=lambda e: (e["date"], e.get("time") or ""))


def media_name(e):
    """매체 이름 — 앱의 mediaNameOf 와 같은 규칙."""
    actor = (DATA.get("profile") or {}).get("name") or ""
    a = str(e.get("author") or "").strip()
    if e["platform"] in ("instagram", "xiaohongshu", "weibo") and (not a or a == actor or a.startswith(actor)):
        return actor + " 본인"
    if a:
        i = a.find(" · ")
        return a[:i].strip() if i > 0 else a
    label = PLABEL.get(e["platform"], "")
    t = e.get("title") or ""
    j = t.find(" — ")
    if j > 0:
        src = t[:j].strip()
        if src and len(src) <= 20 and src != label:
            return src
    return label


def media_groups(rows):
    """플랫폼 순서 → 카드 많은 순으로 정렬한 매체 묶음 (앱의 routeMediaGroups 와 같은 규칙).

    여러 게시물을 한 박스로 합친 기록은 카드마다 적어 둔 매체(thumbMedia) 줄로 나뉜다.
    """
    groups, order = {}, []

    def group_of(e, name):
        key = (e["platform"], name)
        if key not in groups:
            groups[key] = {"p": e["platform"], "name": name, "rows": [], "photos": 0, "videos": 0, "cards": 0}
            order.append(key)
        return groups[key]

    for e in rows:
        name = media_name(e)
        th = tl(e)
        tm = e.get("thumbMedia") or []
        if not th:
            g = group_of(e, name)
            g["rows"].append(e)
            g["cards"] += 1          # 사진 없이 링크만 있는 기록 — 대체 카드 한 장
            continue
        for i in range(len(th)):
            g = group_of(e, tm[i] if i < len(tm) else name)
            if i == 0:
                g["rows"].append(e)
            g["cards"] += 1
            if video_of_thumb(e, i):
                g["videos"] += 1
            else:
                g["photos"] += 1
    pidx = {p["id"]: i for i, p in enumerate(DATA["platforms"])}
    order.sort(key=lambda k: (pidx.get(k[0], 99), -groups[k]["cards"], k[1]))
    return [groups[k] for k in order]


def media_title(g):
    label = PLABEL.get(g["p"], "")
    return label if g["name"] == label else label + " · " + g["name"]


ROUTE_COUNTS = {str(st["n"]): len(route_rows(st)) for st in RST}
ROUTE_SEEN = {e["id"] for st in RST for e in route_rows(st)}
STATION = [st for st in RST if st["n"] == 32][0]
STATION_ROWS = route_rows(STATION)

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


STATION_GROUPS = media_groups(STATION_ROWS)


def plat_list(rows, pid):
    return [e for e in rows if e["platform"] == pid]


FEED = [e for e in ALL if e["platform"] not in ("press", "fan", "poca") and tl(e)]
POCA = plat_list(ALL, "poca")
MEDIA = [e for e in ALL if tl(e)]
FAN = plat_list(ALL, "fan")
PRESS = plat_list(ALL, "press")
LIVE = plat_list(ALL, "live")
SHOOT = plat_list(ALL, "shoot")
BEHIND = [e for e in ALL if e.get("behind")]
# 📸 인스타 릴스 — 데이터에 reel 로 표시했거나 원문이 /reel/ 인 기록
IG = plat_list(ALL, "instagram")
REELS = sorted([e for e in IG if e.get("reel") or any("/reel/" in str(l.get("url") or "") for l in (e.get("links") or []))],
               key=lambda e: e["date"])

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
El.prototype.appendChild = function(el){ if (el) { this.firstChild = el; el.parentNode = this; } return el; };
El.prototype.removeChild = function(el){ if (this.firstChild === el) this.firstChild = null; if (el) el.parentNode = null; return el; };

var __tabs = [];
["gallery", "route", "profile"].forEach(function(v){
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
  createElement: function(tag){ var e = new El(""); e.tagName = String(tag).toUpperCase(); return e; },
  addEventListener: function(){}
};
var __winH = {};
var window = { scrollTo: function(){}, open: function(){}, addEventListener: function(t, f){ __winH[t] = f; } };
/* 히스토리 스텁 — pushState/back 을 브라우저처럼 흉내 낸다 (back 은 popstate 를 바로 던짐) */
var __hist = { list: [{ state: null }], i: 0, backs: 0 };
var history = {
  pushState: function(st){ __hist.list = __hist.list.slice(0, __hist.i + 1); __hist.list.push({ state: st }); __hist.i++; },
  replaceState: function(st){ __hist.list[__hist.i] = { state: st }; },
  back: function(){ __hist.backs++; if (__hist.i > 0) { __hist.i--; __firePop(); } }
};
function __firePop(){
  if (__winH.popstate) __winH.popstate({ state: __hist.list[__hist.i].state });
}
/* 손가락·브라우저 뒤로가기 = 그냥 back */
function userBack(){ history.back(); }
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
/* 크게 보기의 영상 iframe — 열 때마다 새로 만들어 #lbvidbox 에 넣는다 */
function lbFrame(){ var b = __registry["lbvidbox"]; return b ? b.firstChild : null; }
function lbFrameSrc(){ var f = lbFrame(); return f ? String(f.attrs["src"] || "") : ""; }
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
out.hasShootAllIds = false;
SHOOT_ALL_IDS.forEach(function(id){ if (view.innerHTML.indexOf('data-post="' + id + '"') !== -1) out.hasShootAllIds = true; });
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
out.chipWeibo = String((out.chipHTML.match(/data-platform="weibo"[\s\S]*?<\/button>/) || [""])[0]);

/* 1c. 🎬 비하인드 탭 — 플랫폼 탭과 별개로 behind 기록만 모아 본다 */
chip("behind");
out.behindPressed = __registry["chips"].innerHTML.indexOf('data-platform="behind" aria-pressed="true"') !== -1;
out.behindTiles = count(view.innerHTML, 'class="rmsect pbox"');
out.behindHit = 0;
BEHIND_IDS.forEach(function(id){ if (view.innerHTML.indexOf('data-post="' + id + '"') !== -1) out.behindHit++; });
out.behindInfo = String(__registry["info"].innerHTML || "");
out.behindCalHidden = __registry["cal"].hidden;
out.behindBadHtml = view.innerHTML.indexOf("undefined") !== -1 || view.innerHTML.indexOf("NaN") !== -1;
chip("all");

/* 2. 플랫폼별 인스타 스타일 */
function chip(id){
  __registry["chips"]._h["click"](fake("[data-platform]", id));
}
function tilesOf(){ return count(view.innerHTML, 'class="rmsect pbox"'); }
function gridOf(){ return count(view.innerHTML, 'class="igtile'); }
function platHtml(){ return String(view.innerHTML); }
function mixed(pid){
  var bad = 0;
  ALL_IDS.forEach(function(e){ if (e.platform !== pid && view.innerHTML.indexOf('data-post="' + e.id + '"') !== -1) bad++; });
  return bad;
}
out.plat = {};
["instagram", "xiaohongshu", "weibo", "anicent", "promo", "youtube", "fanmeeting", "live", "fan", "shoot"].forEach(function(pid){
  chip(pid);
  out.plat[pid] = { tiles: tilesOf(), mixed: mixed(pid), html: platHtml() };
});

/* 2c. 💬 웨이보 탭 — 3열 사진 격자 + 전체·사진·영상 갈래 (2026-12-13) */
chip("weibo");
out.wbTiles = gridOf();
out.wbBoxes = tilesOf();
out.wbDates = count(view.innerHTML, 'class="igdate"');
out.wbMulti = count(view.innerHTML, 'class="igmulti"');
out.wbPlay = count(view.innerHTML, 'class="igplay"');
out.wbSeg = count(view.innerHTML, 'data-wbkind="');
out.wbSegHtml = String(view.innerHTML).match(/<div class="wbkind"[\s\S]*?<\/div>/);
out.wbSegHtml = out.wbSegHtml ? out.wbSegHtml[0] : "";
out.wbAllPressed = out.wbSegHtml.indexOf('data-wbkind="all" aria-selected="true"') !== -1;
out.wbFirstPost = (String(view.innerHTML).match(/data-post="([^"]+)"/) || [])[1] || "";
out.wbBad = String(view.innerHTML).indexOf("undefined") !== -1 || String(view.innerHTML).indexOf("NaN") !== -1;
view._h["click"](fake("[data-wbkind]", "video"));
out.wbVideoTiles = gridOf();
out.wbVideoPlay = count(view.innerHTML, 'class="igplay"');
out.wbVideoSegOn = String(view.innerHTML).indexOf('data-wbkind="video" aria-selected="true"') !== -1;
view._h["click"](fake("[data-wbkind]", "photo"));
out.wbPhotoTiles = gridOf();
out.wbPhotoPlay = count(view.innerHTML, 'class="igplay"');
view._h["click"](fake("[data-wbkind]", "all"));
out.wbBackTiles = gridOf();
chip("all");

/* 2b. 🎤 팬미팅 탭 맨 위 — 『검사실의 제안』 팬미팅 풀버전 9편 한 박스 */
chip("fanmeeting");
out.fmSecBoxes = count(view.innerHTML, 'class="rmsect fmfull"');
out.fmSecCards = count(view.innerHTML, 'class="fmcard');
out.fmSecFirst = view.innerHTML.indexOf('class="rmsect fmfull"') !== -1 &&
  (view.innerHTML.indexOf('class="rmsect pbox"') === -1 ||
   view.innerHTML.indexOf('class="rmsect fmfull"') < view.innerHTML.indexOf('class="rmsect pbox"'));
out.fmSecHtml = String(view.innerHTML);
out.fmSecNames = (view.innerHTML.match(/<h3 class="fmname">([^<]*)<\/h3>/g) || []).map(function(x){ return x.replace(/<[^>]*>/g, ''); });
out.fmSecDates = (view.innerHTML.match(/<span class="fmdate">([^<]*)<\/span>/g) || []).map(function(x){ return x.replace(/<[^>]*>/g, ''); });
out.fmSecDurs = (view.innerHTML.match(/<span class="fmdur">([^<]*)<\/span>/g) || []).map(function(x){ return x.replace(/<[^>]*>/g, ''); });
out.fmSecBadges = (view.innerHTML.match(/<span class="fmbar"><i>([^<]*)<\/i>/g) || []).map(function(x){ return x.replace(/<[^>]*>/g, ''); });
(function(){
  var mm = /class="fmcard[^"]*"[^>]*data-shot="(\d+)"/.exec(view.innerHTML);
  out.fmFirstIdx = mm ? Number(mm[1]) : -1;
  if (mm){
    __registry["view"]._h["click"](fake("[data-shot]", mm[1]));
    out.fmLbOpen = __registry["lb"].hidden === false;
    out.fmLbVid = lbFrameSrc();
    out.fmLbLinks = String(__registry["lblinks"].innerHTML || "");
    out.fmLbCap = String(__registry["lbcap"].textContent || "");
    __registry["lbclose"]._h["click"]({ stopPropagation: function(){} });
  }
})();
chip("all");

/* 2c. 📚 잡지 — 이름별 박스 + 낱장 전체 펼침 + 정렬 토글 */
function boxNames(html){
  return (html.match(/class="mboxname">[^<]*/g) || []).map(function(x){ return x.replace('class="mboxname">', ''); });
}
chip("magazine");
out.magBoxes = count(view.innerHTML, 'class="mbox"') + count(view.innerHTML, 'class="mbox undecided"');
out.magTiles = count(view.innerHTML, 'class="rmcard');
out.magShotButtons = count(view.innerHTML, 'data-shot="');
out.magNilTiles = count(view.innerHTML, 'class="rmcard fallback"');
out.magCards = count(view.innerHTML, 'class="rmsect pbox"');
out.magRails = count(view.innerHTML, 'class="rmrail"');
out.magSlidetext = count(view.innerHTML, ' · 옆으로 →');
out.magTitles = (view.innerHTML.match(/<button type="button" class="pboxname"[^>]*>([\s\S]*?)<\/button>/g) || []).map(function(x){ return x.replace(/<[^>]*>/g, ''); });
out.magFirstCardPost = String((view.innerHTML.match(/class="pboxname" data-post="([^"]+)"/) || ["",""])[1]);
out.magNames = boxNames(view.innerHTML);
out.magHtml = String(view.innerHTML);
out.magInfo = String(__registry["info"].innerHTML || "");
out.magCalHidden = __registry["cal"].hidden === true;
out.magSortBtns = count(view.innerHTML, 'data-boxsort="');
out.magSortDesc = view.innerHTML.indexOf('data-boxsort="desc" aria-pressed="true"') !== -1;
out.magViolations = 0;
BOX_ROWS.forEach(function(e){ if (e.platform !== "magazine" && view.innerHTML.indexOf('data-post="' + e.id + '"') !== -1) out.magViolations++; });
out.magShots = 0;
BOX_ROWS.forEach(function(e){ if (e.platform === "magazine") out.magShots += e.shots; });
(function(){
  var mm = /class="rmcard[^"]*"[^>]*data-shot="(\d+)"/.exec(view.innerHTML);
  out.magShotIdx = mm ? Number(mm[1]) : -1;
  if (mm){
    __registry["view"]._h["click"](fake("[data-shot]", mm[1]));
    out.magLbOpen = __registry["lb"].hidden === false;
    out.magLbSrc = String(__registry["lbimg"].src || "");
    out.magLbVid = lbFrameSrc();
    __registry["lbclose"]._h["click"]({ stopPropagation: function(){} });
  }
})();
__registry["view"]._h["click"](fake("[data-boxsort]", "asc"));
out.magAscNames = boxNames(view.innerHTML);
out.magAscPressed = view.innerHTML.indexOf('data-boxsort="asc" aria-pressed="true"') !== -1 &&
                    view.innerHTML.indexOf('data-boxsort="desc" aria-pressed="false"') !== -1;
__registry["view"]._h["click"](fake("[data-boxsort]", "desc"));
out.magDescNames = boxNames(view.innerHTML);
out.magDescPressed = view.innerHTML.indexOf('data-boxsort="desc" aria-pressed="true"') !== -1;

/* 2d. ✨ 앰배서더 — 브랜드별 박스 */
chip("ambassador");
out.ambBoxes = count(view.innerHTML, 'class="mbox"') + count(view.innerHTML, 'class="mbox undecided"');
out.ambTiles = count(view.innerHTML, 'class="rmcard');
out.ambCards = count(view.innerHTML, 'class="rmsect pbox"');
out.ambNilCards = count(view.innerHTML, 'class="rmcard fallback"');
out.ambSlidetext = count(view.innerHTML, ' · 옆으로 →');
out.ambTitles = (view.innerHTML.match(/<button type="button" class="pboxname"[^>]*>([\s\S]*?)<\/button>/g) || []).map(function(x){ return x.replace(/<[^>]*>/g, ''); });
out.ambFirstCardPost = String((view.innerHTML.match(/class="pboxname" data-post="([^"]+)"/) || ["",""])[1]);
out.ambNames = boxNames(view.innerHTML);
out.ambInfo = String(__registry["info"].innerHTML || "");
out.ambSortBtns = count(view.innerHTML, 'data-boxsort="');
out.ambHtml = String(view.innerHTML);
out.ambViolations = 0;
BOX_ROWS.forEach(function(e){ if (e.platform !== "ambassador" && view.innerHTML.indexOf('data-post="' + e.id + '"') !== -1) out.ambViolations++; });
out.ambShots = 0;
BOX_ROWS.forEach(function(e){ if (e.platform === "ambassador") out.ambShots += e.shots; });
__registry["view"]._h["click"](fake("[data-boxsort]", "asc"));
out.ambAscNames = boxNames(view.innerHTML);
out.ambAscPressed = view.innerHTML.indexOf('data-boxsort="asc" aria-pressed="true"') !== -1;
__registry["view"]._h["click"](fake("[data-boxsort]", "desc"));
out.ambDescNames = boxNames(view.innerHTML);
/* 2d-1. ✨ 앰배서더 브랜드 버튼 — 누르면 그 브랜드만, 다시 누르면 전체 (2026-12-13) */
out.ambChips = (view.innerHTML.match(/class="bchip" data-brand=/g) || []).length;
out.ambChipAll = view.innerHTML.indexOf('class="bchip" data-brand="" aria-pressed="true"') !== -1;
out.ambChipNames = (view.innerHTML.match(/class="bchip" data-brand="([^"]*)"/g) || []).map(function(x){
  return x.replace(/.*data-brand="/, "").replace(/"$/, ""); });
var CHIP_BRAND = out.ambChipNames.filter(function(x){ return x; })[0];
__registry["view"]._h["click"](fake("[data-brand]", CHIP_BRAND));
out.ambFilterNames = boxNames(view.innerHTML);
out.ambFilterBoxes = count(view.innerHTML, 'class="mbox"') + count(view.innerHTML, 'class="mbox undecided"');
out.ambFilterPressed = view.innerHTML.indexOf('data-brand="' + CHIP_BRAND + '" aria-pressed="true"') !== -1;
out.ambFilterNote = count(view.innerHTML, 'class="bnote"');
out.ambFilterShots = count(view.innerHTML, 'class="rmcard');
__registry["view"]._h["click"](fake("[data-brand]", CHIP_BRAND));
out.ambResetNames = boxNames(view.innerHTML);
out.ambResetBoxes = count(view.innerHTML, 'class="mbox"') + count(view.innerHTML, 'class="mbox undecided"');
out.ambBrand = CHIP_BRAND;
chip("all");
out.allHasAmb = 0;
out.allAmbWant = 0;
BOX_ROWS.forEach(function(e){
  if (e.platform !== "ambassador") return;
  if (e.shots) out.allAmbWant++;
  if (view.innerHTML.indexOf('data-post="' + e.id + '"') !== -1) out.allHasAmb++;
});
chip("all");
out.backTiles = gridOf();

/* 3. 기사 */
chip("press");
out.pressCards = count(view.innerHTML, 'class="rmsect pbox"');
out.pressLinks = count(view.innerHTML, 'class="pboxlink"');
out.pressDates = count(view.innerHTML, 'class="pboxdate"');
out.pressTitles = count(view.innerHTML, 'class="pboxname"');
out.pressSums = count(view.innerHTML, 'class="pcx-sum"');
out.pressHasTiles = count(view.innerHTML, 'class="igtile');
out.pressFirstHref = String((view.innerHTML.match(/class="pboxlink" href="([^"]+)"/) || ["",""])[1]);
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

/* 10b. 🕒 타임라인 */
tab("route")._h["click"]();
out.routeTabSel = tab("route").attrs["aria-selected"];
out.routeGallerySel = tab("gallery").attrs["aria-selected"];
out.routeBodyView = String(document.body.attrs["data-view"] || "");
out.routeStops = count(view.innerHTML, 'data-station="');
out.routePeriods = count(view.innerHTML, 'class="rperiod"');
out.routeDots = count(view.innerHTML, 'class="rdot');
out.routeRing = count(view.innerHTML, 'class="rdot ring"');
out.routeUpDots = count(view.innerHTML, 'class="rdot up"');
out.routeShots = count(view.innerHTML, 'class="rshot');
out.routeShotImgs = count(view.innerHTML, 'class="rshot"><img');
out.routeBlank = count(view.innerHTML, 'class="rshot blank"');
out.routeUpcoming = count(view.innerHTML, '>예정<');
out.routeBadHtml = view.innerHTML.indexOf("undefined") !== -1 || view.innerHTML.indexOf("NaN") !== -1;
out.routeInfo = String(__registry["info"].innerHTML || "");
out.routeCalHidden = __registry["cal"].hidden === true;
out.routeItems = {};
(function(){ var re = /class="ritem">([^<]*)</g, m; while ((m = re.exec(view.innerHTML))) out.routeItems[m[1]] = 1; })();
out.routeCounts = {};
(function(){
  var re = /data-station="(\d+)"[\s\S]*?class="rcnt[^"]*"[^>]*>(\d+)</g, m;
  while ((m = re.exec(view.innerHTML))) out.routeCounts[m[1]] = Number(m[2]);
})();
out.routeNos = {};
(function(){ var re = /data-station="(\d+)"/g, m; while ((m = re.exec(view.innerHTML))) out.routeNos[Number(m[1])] = 1; })();
out.routeOrder = (function(){
  var re = /data-station="(\d+)"/g, m, a = [];
  while ((m = re.exec(view.innerHTML))) a.push(Number(m[1]));
  return a;
})();
out.routeCssHidden = String(document.body.attrs["data-view"] || "") === "route";
out.routeHtml = String(view.innerHTML || "");

/* 10c. 정거장 클릭 → 그 정거장 기록 목록 → 뒤로가기 */
var routeBase = __hist.i;
out.routeNavBase = routeBase;
__registry["view"]._h["click"](fake("[data-station]", "32"));
out.routeStationTitle = String((view.innerHTML.match(/<h2>([^<]+)<\/h2>/) || ["", ""])[1]);
out.routeStationHead = count(view.innerHTML, 'class="ronehead"');
out.routeStationBack = count(view.innerHTML, 'data-routback="');
out.routeStationList = count(view.innerHTML, 'data-station="');
out.routeStationTiles = count(view.innerHTML, 'class="rmcard');
out.routeStationShotBtns = count(view.innerHTML, 'data-shot="');
out.routeStationMulti = count(view.innerHTML, 'class="igmulti');
out.routeStationBundles = count(view.innerHTML, 'class="igtile');
out.routeStationSrcs = {};
(function(){ var re = /<img src="([^"]+)"/g, m; while ((m = re.exec(view.innerHTML))) out.routeStationSrcs[m[1]] = 1; })();
out.routeStationNav = __hist.i - routeBase;
out.routeStationIds = {};
(function(){ var re = /data-post="([^"]+)"/g, m; while ((m = re.exec(view.innerHTML))) out.routeStationIds[m[1]] = 1; })();
out.routeStationMeta = String((view.innerHTML.match(/class="rmeta">([^<]*)</) || ["", ""])[1]);
out.routeStationSections = count(view.innerHTML, 'class="rmsect"');
out.routeStationRails = count(view.innerHTML, 'class="rmrail"');
out.routeStationPills = count(view.innerHTML, 'class="rmpill"');
out.routeStationGroups = (function(){
  var re = /<section class="rmsect" data-media="([^"]*)" data-mcount="(\d+)"/g, m, a = [];
  while ((m = re.exec(view.innerHTML))) a.push([m[1], Number(m[2])]);
  return a;
})();
out.routeStationSectionShots = (function(){
  var re = /<section class="rmsect"[\s\S]*?<\/section>/g, m, a = [];
  while ((m = re.exec(view.innerHTML))) a.push(count(m[0], 'data-shot="'));
  return a;
})();
out.routeStationSectionSrcs = (function(){
  var re = /<section class="rmsect"[\s\S]*?<\/section>/g, m, a = [];
  while ((m = re.exec(view.innerHTML))) {
    var imgs = {}, r2 = /<img src="([^"]+)"/g, m2;
    while ((m2 = r2.exec(m[0]))) imgs[m2[1]] = 1;
    a.push(imgs);
  }
  return a;
})();
out.routeStationHeadText = (function(){
  var re = /<section class="rmsect"[\s\S]*?<div class="rmrail"/g, m, a = [];
  while ((m = re.exec(view.innerHTML))) a.push(String((m[0].match(/class="rmhead">([\s\S]*)$/) || ["", ""])[1]));
  return a;
})();
out.routeStationShotSeq = (function(){
  var re = /data-shot="(\d+)"/g, m, a = [];
  while ((m = re.exec(view.innerHTML))) a.push(Number(m[1]));
  return a;
})();
out.routeStationScroll = count(view.innerHTML, 'class="rmrail" role="list"');

/* 10d. 정거장 기록 → 게시물 상세 → 뒤로가기 두 번 */
var firstShot = (function(){ var m = /data-shot="(\d+)"/.exec(view.innerHTML); return m ? m[1] : ""; })();
out.routeFirstShot = firstShot;
__registry["view"]._h["click"](fake("[data-shot]", firstShot));
out.routePostOpen = __registry["lb"].hidden === false;
out.routeLbEntry = String(__registry["lbdetail"].attrs["data-entry"] || "");
out.routeLbImg = String(__registry["lbimg"].src || "");
out.routeLbPos = String(__registry["lbpos"].textContent || "");
out.routePostNav = __hist.i - routeBase;
userBack();
out.routePostClosed = __registry["lb"].hidden === true;
out.routePostBackKeepsStation = count(view.innerHTML, 'data-station="') === 0 && count(view.innerHTML, 'class="ronehead"') === 1;
out.routePostBackNav = __hist.i - routeBase;
var photoShot = (function(){ var m = /<button class="rmcard" type="button" data-shot="(\d+)"/.exec(view.innerHTML); return m ? m[1] : ""; })();
out.routePhotoShot = photoShot;
__registry["view"]._h["click"](fake("[data-shot]", photoShot));
out.routePhotoEntry = String(__registry["lbdetail"].attrs["data-entry"] || "");
out.routePhotoImg = String(__registry["lbimg"].src || "");
userBack();
out.routePhotoClosed = __registry["lb"].hidden === true;

/* 10e. 뒤로가기로 타임라인 목록 복귀 */
userBack();
out.routeBackToList = count(view.innerHTML, 'data-station="');
out.routeBackNav = __hist.i - routeBase;

/* 10f. 기록 없는 정거장 — 안내 문구 */
__registry["view"]._h["click"](fake("[data-station]", "36"));
out.routeEmptyShown = count(view.innerHTML, 'class="rempty"');
out.routeEmptyTiles = count(view.innerHTML, 'class="igtile');

/* 10f-2. 타임라인 1번(검사실의 제안) — STUDIO OAK 유튜브 6박스 */
__registry["view"]._h["click"](fake("[data-station]", "1"));
out.oakStOpen = count(view.innerHTML, 'class="ronehead"') === 1;
out.oakStMeta = String((view.innerHTML.match(/class="rmeta">([^<]*)</) || ["", ""])[1]);
out.oakStGroups = (function(){
  var re = /<section class="rmsect" data-media="([^"]*)" data-mcount="(\d+)"/g, m, a = [];
  while ((m = re.exec(view.innerHTML))) a.push([m[1], Number(m[2])]);
  return a;
})();
out.oakStHi = (function(){
  var re = /<section class="rmsect" data-media="[^"]*STUDIO OAK[^"]*"[\s\S]*?<\/section>/g, m, a = [];
  while ((m = re.exec(view.innerHTML))) a.push(m[0]);
  return a;
})();
out.oakStCards = 0;
out.oakStHi.forEach(function(h){ out.oakStCards += count(h, 'src="assets/youtube/'); });
out.oakStVideoBtns = count(view.innerHTML, 'class="rmcard vid"');
out.oakStBadHtml = view.innerHTML.indexOf("undefined") !== -1;
out.oakLbOpen = false; out.oakLbFrame = ""; out.oakLbTitle = ""; out.oakLbLinks = "";
(function(){
  var h = out.oakStHi.join("");
  var mm = /<button class="rmcard vid"[^>]*data-shot="(\d+)"/.exec(h);
  if (!mm) return;
  __registry["view"]._h["click"](fake("[data-shot]", mm[1]));
  out.oakLbOpen = __registry["lb"].hidden === false;
  out.oakLbFrame = lbFrameSrc();
  out.oakLbTitle = String(__registry["lbtitle"].textContent || "");
  out.oakLbCap = String(__registry["lbcap"].textContent || "");
  out.oakLbSum = String(__registry["lbsum"].textContent || "");
  out.oakLbLinks = String(__registry["lblinks"].innerHTML || "");
  userBack();
})();
out.oakStBack = count(view.innerHTML, 'class="ronehead"');
__registry["view"]._h["click"](fake("[data-station]", "36"));
out.oakRestore = count(view.innerHTML, 'class="rempty"');

/* 10f-3. 12.19 한국 정거장(35) — 플랫폼 대신 사진·영상·팬캠 셋으로 묶는다 (2026-12-17) */
__registry["view"]._h["click"](fake("[data-station]", "35"));
out.st35Open = count(view.innerHTML, 'class="ronehead"') === 1;
out.st35Meta = String((view.innerHTML.match(/class="rmeta">([^<]*)</) || ["", ""])[1]);
out.st35Pills = (function(){
  var re = /<span class="rmpill"[^>]*>([^<]*)</g, m, a = [];
  while ((m = re.exec(view.innerHTML))) a.push(m[1]);
  return a;
})();
out.st35Sects = (function(){
  var re = /<section class="rmsect" data-media="([^"]*)" data-mcount="(\d+)"[\s\S]*?<\/section>/g, m, a = [];
  while ((m = re.exec(view.innerHTML))) a.push([m[1], Number(m[2])]);
  return a;
})();
out.st35Cards = (function(){
  var re = /<section class="rmsect" data-media="([^"]*)" data-mcount="\d+"[\s\S]*?<\/section>/g, m, a = [];
  while ((m = re.exec(view.innerHTML))) {
    var labels = [], r2 = /aria-label="([^"]*)" title="/g, m2;
    while ((m2 = r2.exec(m[0]))) labels.push(m2[1]);
    a.push([m[1], labels]);
  }
  return a;
})();
out.st35Pics = (function(){
  var re = /<section class="rmsect"[\s\S]*?<\/section>/g, m, imgs = {};
  while ((m = re.exec(view.innerHTML))) {
    var r2 = /<img src="([^"]+)"/g, m2;
    while ((m2 = r2.exec(m[0]))) imgs[m2[1]] = 1;
  }
  return imgs;
})();
out.st35Bad = view.innerHTML.indexOf("undefined") !== -1;

/* 10g. 정거장을 연 채 다른 탭으로 오면 쌓아 둔 칸도 걷한다 */
tab("gallery")._h["click"]();
out.routeTabSwitchNav = __hist.i - routeBase;
out.routeTabSwitchView = count(view.innerHTML, 'class="gtile') > 0;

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

/* 13b. 🃏 포카·스캔본 탭 */
out.pocaChipText = String((__registry["chips"].innerHTML.match(/data-platform="poca"[\s\S]*?<\/button>/) || [""])[0]);
__registry["chips"]._h["click"](fake("[data-platform]", "poca"));
out.pocaPressed = __registry["chips"].innerHTML.indexOf('data-platform="poca" aria-pressed="true"') !== -1;
out.pocaTiles = count(view.innerHTML, 'class="looktile pocatile"');
out.pocaImgs = count(view.innerHTML, '<img src="assets/poca/');
out.pocaNums = count(view.innerHTML, 'class="pnum"');
out.pocaDriveLinks = count(view.innerHTML, "drive.google.com/drive/folders/");
out.pocaHero = (view.innerHTML.indexOf("소장 포토카드 스캔본") !== -1) && (view.innerHTML.indexOf("포카 · 스캔본") !== -1);
out.pocaInfo = String(__registry["info"].innerHTML || "");
out.pocaBadHtml = view.innerHTML.indexOf("undefined") !== -1 || view.innerHTML.indexOf("NaN") !== -1;
out.pocaBadShots = 0;
POCA_SHOTS.forEach(function(src){ if (view.innerHTML.indexOf('src="' + src + '"') === -1) out.pocaBadShots++; });
(function(){
  var mm = /class="looktile pocatile" data-shot="(\d+)"/.exec(view.innerHTML);
  out.pocaShot = mm ? Number(mm[1]) : -1;
  if (mm){
    __registry["view"]._h["click"](fake("[data-shot]", String(mm[1])));
    out.pocaLbOpen = __registry["lb"].hidden === false;
    out.pocaLbImg = String(__registry["lbimg"].src || "");
    out.pocaLbEntry = String(__registry["lbdetail"].attrs["data-entry"] || "");
    __registry["lbclose"]._h["click"]({ stopPropagation: function(){} });
  }
})();
__registry["chips"]._h["click"](fake("[data-platform]", "all"));
out.afterPocaTiles = count(view.innerHTML, 'class="igtile');
out.pocaInFeed = view.innerHTML.indexOf('data-post="' + POCA_ID + '"') !== -1;
out.pocaCountChip = String((__registry["chips"].innerHTML.match(/data-platform="poca"[\s\S]*?<\/button>/) || [""])[0]);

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

/* 16. 휴대폰 뒤로가기(popstate)로 상세·라이트박스 닫기 */
function clickPost(sel, val){ __registry["post"]._h["click"](fake(sel, val)); }
function lbCloseBtn(){ __registry["lbclose"]._h["click"]({ stopPropagation: function(){} }); }
var navBase = __hist.i;
out.navBase = navBase;
out.navDepthBefore = __hist.i - navBase;

/* 16a. 상세 열고 뒤로가기 → 상세 닫힘 */
openPost(MULTI_ID);
out.navPostDepth = __hist.i - navBase;
userBack();
out.navBackClosesPost = __registry["post"].hidden === true && __hist.i === navBase;

/* 16b. 중첩: 상세 → 라이트박스 → 뒤로가기 두 번 (라이트박스 → 상세 순서) */
openPost(MULTI_ID);
clickPost("[data-zoom]", "0");
out.navNestedDepth = __hist.i - navBase;
out.navNestedLb = __registry["lb"].hidden === false;
userBack();
out.navBack1LbClosed = __registry["lb"].hidden === true;
out.navBack1PostStays = __registry["post"].hidden === false;
userBack();
out.navBack2PostClosed = __registry["post"].hidden === true;
out.navBack2Base = __hist.i === navBase;

/* 16c. X 로 닫으면 쌓아 둔 칸도 걷어 낸다 — 그 뒤 뒤로가기 한 번이면 상세가 닫힌다 */
openPost(MULTI_ID);
clickPost("[data-zoom]", "0");
lbCloseBtn();
out.navXDepth = __hist.i - navBase;
out.navXKeepsPost = __registry["post"].hidden === false;
userBack();
out.navAfterXClosesPost = __registry["post"].hidden === true && __hist.i === navBase;

/* 16d. 라이트박스 안에서 옆 사진으로 넘겨도 칸은 하나 */
openPost(MULTI_ID);
clickPost("[data-zoom]", "0");
__registry["lbnext"]._h["click"]({ stopPropagation: function(){} });
out.navStepDepth = __hist.i - navBase;
userBack();
out.navStepClosesLb = __registry["lb"].hidden === true && __registry["post"].hidden === false;
userBack();
out.navStepClosesPost = __registry["post"].hidden === true && __hist.i === navBase;

/* 16e. 메모 시트가 맨 위 — 뒤로가기는 메모만 닫는다 */
openPost(MULTI_ID);
clickPost("[data-memo]", MULTI_ID);
out.navMemoOpen = __registry["memobox"].hidden === false;
out.navMemoDepth = __hist.i - navBase;
userBack();
out.navMemoBackClosesMemo = __registry["memobox"].hidden === true;
out.navMemoBackKeepsPost = __registry["post"].hidden === false;
userBack();
out.navMemoBackClosesPost = __registry["post"].hidden === true && __hist.i === navBase;

/* 16f. 배경(번 곳) 클릭으로 닫아도 칸이 걷힌다 */
openPost(MULTI_ID);
__registry["post"]._h["click"]({ target: __registry["post"] });
out.navBackdropClosesPost = __registry["post"].hidden === true && __hist.i === navBase;
openPost(MULTI_ID);
clickPost("[data-zoom]", "0");
__registry["lb"]._h["click"]({ target: __registry["lb"] });
out.navLbBackdropClosesLb = __registry["lb"].hidden === true && __registry["post"].hidden === false;
out.navLbBackdropDepth = __hist.i - navBase;
userBack();
out.navLbBackdropThenBack = __registry["post"].hidden === true && __hist.i === navBase;

/* 16g. 다 닫은 뒤 뒤로가기는 화면을 건드리지 않는다 */
userBack();
out.navIdleSafe = __registry["post"].hidden === true && __registry["lb"].hidden === true;

/* 16h. iframe 내비게이션이 끼어 state 가 지워진 칸(null) — 뒤로가기 한 번에 창 하나만 닫고 칸을 보정 */
openPost(MULTI_ID);
clickPost("[data-zoom]", "0");
__hist.list[__hist.i - 1] = { state: null };
userBack();
out.navNullClosesOne = __registry["lb"].hidden === true && __registry["post"].hidden === false;
out.navNullRepaired = __hist.i === navBase + 2;
userBack();
out.navNullThenPost = __registry["post"].hidden === true && __hist.i === navBase + 1;
userBack();
out.navNullIdle = __registry["post"].hidden === true && __registry["lb"].hidden === true;

/* 16i. 정거장 → 영상(iframe) → 뒤로가기 두 번 = 영상, 정거장 순서로 하나씩 */
(function(){
  var stBase = __hist.i;
  tab("route")._h["click"]();
  __registry["view"]._h["click"](fake("[data-station]", STVID_N));
  var re2 = /data-shot="(\d+)"/g, m2, found = "";
  while ((m2 = re2.exec(view.innerHTML))){
    __registry["view"]._h["click"](fake("[data-shot]", m2[1]));
    if (lbFrameSrc()){ found = m2[1]; break; }
    if (__registry["lb"].hidden === false) userBack();   /* 영상이 아닌 칸은 닫고 다음 칸 */
  }
  out.stVidShot = found;
  out.stVidFrame = lbFrameSrc();
  out.stVidOpen = found !== "" && __registry["lb"].hidden === false;
  userBack();
  out.stVidBack1 = __registry["lb"].hidden === true && count(view.innerHTML, 'class="ronehead"') === 1;
  out.stVidBack1Frame = lbFrameSrc();
  userBack();
  out.stVidBack2 = count(view.innerHTML, 'class="ronehead"') === 0 && count(view.innerHTML, 'data-station="') > 0;
  out.stVidNavClean = __hist.i === stBase;
  tab("gallery")._h["click"]();   /* 뒤 테스트는 사진 전체에서 시작 */
})();

/* 18. 🎙 인터뷰 게시판 */
chip("interview");
out.ivBoard = view.innerHTML.indexOf('class="ivlist"') !== -1;
out.ivRows = count(view.innerHTML, 'class="ivrow');
out.ivTitle = String((view.innerHTML.match(/<span class="ivmedia">([^<]*)/) || ["", ""])[1]);
out.ivDates = count(view.innerHTML, 'class="ivdate"');
out.ivQn = count(view.innerHTML, 'class="ivqn"');
out.ivThumbSrcs = [];
(function(){ var re = /class="ivthumb" src="([^"]+)"/g, mm, hh = view.innerHTML;
  while ((mm = re.exec(hh))) out.ivThumbSrcs.push(mm[1]); })();
out.ivInfo = String(__registry["info"].innerHTML);
out.ivChipPressed = __registry["chips"].innerHTML.indexOf('data-platform="interview" aria-pressed="true"') !== -1;
var firstIv = String((view.innerHTML.match(/data-iv="([^"]+)"/) || ["", ""])[1]);
out.ivFirstId = firstIv;
__registry["view"]._h["click"](fake("[data-iv]", firstIv));
out.ivOpenShown = __registry["ivpost"].hidden === false;
out.ivQmarks = count(__registry["ivcontent"].innerHTML, 'class="qmark"');
out.ivParas = count(__registry["ivcontent"].innerHTML, 'class="aline"');
out.ivMediaHead = String(__registry["ivo"].innerHTML);
out.ivLink = String((__registry["ivcontent"].innerHTML.match(/class="ivlinks"[\s\S]*?<a href="([^"]+)"/) || ["", ""])[1]);
out.ivBad = __registry["ivcontent"].innerHTML.indexOf("undefined") !== -1 ||
  __registry["ivcontent"].innerHTML.indexOf("NaN") !== -1;
__registry["ivclose"]._h["click"]({});
out.ivClosed = __registry["ivpost"].hidden === true;
chip("all")

/* 19. 사진 칸에는 '관련 영상' 링크를 붙이지 않는다 — 모든 글에 동일하게 적용 */
function lbLinks(){ return String(__registry["lblinks"].innerHTML || ""); }
/* (a) 사진+영상이 섞인 묶음의 사진 칸 */
openPost(MIX_ID);
clickPost("[data-zoom]", String(MIX_PHOTO_I));
out.mixLbOpen = __registry["lb"].hidden === false;
out.mixLbPhotoLinks = lbLinks();
out.mixLbPhotoPlay = count(out.mixLbPhotoLinks, "data-play=");
out.mixLbPhotoVideoWord = out.mixLbPhotoLinks.indexOf("영상") !== -1;
out.mixLbPhotoMp4 = out.mixLbPhotoLinks.indexOf(".mp4") !== -1;
out.mixLbPhotoKeepsPhoto = out.mixLbPhotoLinks.indexOf("사진 폴더") !== -1 || out.mixLbPhotoLinks.indexOf("원문") !== -1;
out.mixLbPhotoMeta = String(__registry["lbcap"].textContent || "");
out.mixLbPhotoImg = String(__registry["lbimg"].src || "");
out.mixLbPhotoFrame = lbFrameSrc();
userBack();
out.mixLbClosed = __registry["lb"].hidden === true;
out.mixPostStillOpen = __registry["post"].hidden === false;
userBack();
out.mixPostClosed = __registry["post"].hidden === true;
/* (b) 같은 묶음의 영상 칸 — 그 영상 자체는 그대로 열린다 */
openPost(MIX_ID);
for (var mi = 0; mi < MIX_VID_I; mi++) clickPost("[data-pnav]", "1");
out.mixVidPostPlay = __registry["postplay"].hidden === false;
out.mixVidPostLinks = String(__registry["postlinks"].innerHTML || "");
clickPost("[data-zoom]", String(MIX_VID_I));
out.mixVidLbLinks = lbLinks();
out.mixVidLbPlay = count(out.mixVidLbLinks, "data-play=");
out.mixVidLbFrame = lbFrameSrc();
out.mixVidLbMeta = String(__registry["lbcap"].textContent || "");
userBack();
userBack();
/* (c) 순수 영상 게시물(스틸 한 장)도 재생 버튼은 남는다 */
openPost(VID_ID);
out.vidPostPlay = __registry["postplay"].hidden === false;
clickPost("[data-zoom]", "0");
out.vidLbLinks = lbLinks();
out.vidLbPlay = count(out.vidLbLinks, "data-play=");
out.vidLbNoWord = out.vidLbLinks.indexOf("영상") !== -1 || out.vidLbLinks.indexOf("릴스") !== -1 || out.vidLbPlay > 0;
userBack();
userBack();
out.endPostClosed = __registry["post"].hidden === true && __registry["lb"].hidden === true;

/* 21b. 🗑️ 숨기기 — 상세에서 한 장 숨기면 그 자리에서 사라지고, 배지·복사·되돌리기가 따라온다 */
function hideDB(){ return String(__ls[HIDE_KEY] || ""); }
function hideBadge(){ return __registry["hidebar"].hidden === false; }
function hideCountText(){ return String(__registry["hidecount"].textContent || ""); }
chip(HIDE_PLAT);
out.hideStartShots = count(view.innerHTML, 'data-shot="');
out.hideStartHasAsset = view.innerHTML.indexOf(HIDE_ASSET) !== -1;
__registry["view"]._h["click"](fake("[data-post]", HIDE_ID));
out.hidePostOpen = __registry["post"].hidden === false;
clickPost("[data-hide]", HIDE_ID + "|0");
out.hidePostClosed = __registry["post"].hidden === true;
out.hideBarShown = hideBadge();
out.hideCount1 = hideCountText();
out.hideStore1 = hideDB();
out.hideAssetGone = view.innerHTML.indexOf(HIDE_ASSET) === -1;
out.hideAssetCountAfter = count(view.innerHTML, 'data-shot="');
/* 복사 — 이 환경에는 클립보드가 없어 복사 창(#copybox)으로 떨어진다 */
__registry["hidecopy"]._h["click"]({ stopPropagation: function(){} });
out.hideCopyBox = __registry["copybox"].hidden === false;
out.hideCopyText = String(__registry["copytext"].value || "");
/* 되돌리기 — 저장소를 비우고 원래 사진·카드를 되살린다 */
__registry["hideundo"]._h["click"]({ stopPropagation: function(){} });
out.hideBarHiddenAgain = __registry["hidebar"].hidden === true;
out.hideStoreEmpty = hideDB();
out.hideRestored = view.innerHTML.indexOf(HIDE_ASSET) !== -1;
out.hideRestoredCount = count(view.innerHTML, 'data-shot="');
/* 사진을 하나씩 다 숨기면 게시물 카드도 목록에서 사라진다 */
for (var hi = 0; hi < HIDE_COUNT; hi++){
  __registry["view"]._h["click"](fake("[data-post]", HIDE_ID));
  clickPost("[data-hide]", HIDE_ID + "|0");
}
out.hideCardGone = view.innerHTML.indexOf('data-post="' + HIDE_ID + '"') === -1;
out.hideCountAll = hideCountText();
out.hideStoreAll = hideDB();
__registry["hideundo"]._h["click"]({ stopPropagation: function(){} });
out.hideCardBack = view.innerHTML.indexOf('data-post="' + HIDE_ID + '"') !== -1;
out.hideBadgeOff = __registry["hidebar"].hidden === true;
chip("all");

/* 23. 📸 인스타 서브 탭 — 전체 · 게시글 · 릴스 (2026-12-13) */
function sub(v){ __registry["instasub"]._h["click"](fake("[data-subtab]", v)); }
chip("instagram");
out.subHtml = String(__registry["instasub"].innerHTML || "");
out.subBarShown = __registry["instasub"].hidden === false;
out.subAllTiles = tilesOf();
out.subAllPressed = out.subHtml.indexOf('data-subtab="" aria-pressed="true"') !== -1;
sub("reel");
out.subReelHtml = String(view.innerHTML);
out.subReelTiles = tilesOf();
out.subReelBar = String(__registry["instasub"].innerHTML || "");
out.subReelHasReel = out.subReelHtml.indexOf('data-post="' + REEL_ID + '"') !== -1;
out.subReelReelCount = 0;
REEL_IDS.forEach(function(id){ if (out.subReelHtml.indexOf('data-post="' + id + '"') !== -1) out.subReelReelCount++; });
sub("post");
out.subPostHtml = String(view.innerHTML);
out.subPostTiles = tilesOf();
out.subPostHasReel = out.subPostHtml.indexOf('data-post="' + REEL_ID + '"') !== -1;
out.subPostBad = out.subPostHtml.indexOf("undefined") !== -1 || out.subReelHtml.indexOf("undefined") !== -1;
sub("post");   /* 같은 버튼을 다시 누르면 전체 */
out.subToggleBack = String(__registry["instasub"].innerHTML || "").indexOf('data-subtab="" aria-pressed="true"') !== -1;
chip("all");
out.subHiddenElsewhere = __registry["instasub"].hidden === true;

/* 24. 📕 샤오홍슈 서브 탭 — 전체 · 이미지 · 영상 (2026-12-13) */
function xsub(v){ __registry["instasub"]._h["click"](fake("[data-subtab]", v)); }
chip("xiaohongshu");
out.xsubHtml = String(__registry["instasub"].innerHTML || "");
out.xsubShown = __registry["instasub"].hidden === false;
out.xsubAllTiles = tilesOf();
out.xsubAllPressed = out.xsubHtml.indexOf('data-subtab="" aria-pressed="true"') !== -1;
out.xsubHasInstaLabel = out.xsubHtml.indexOf("게시글") !== -1 || out.xsubHtml.indexOf("릴스") !== -1;
xsub("video");
out.xsubVidHtml = String(view.innerHTML);
out.xsubVidTiles = tilesOf();
out.xsubVidBar = String(__registry["instasub"].innerHTML || "");
out.xsubVidHasVideo = out.xsubVidHtml.indexOf('data-post="' + XSVIDPOST + '"') !== -1;
out.xsubVidMixed = 0;
XSIMGIDS.forEach(function(id){ if (out.xsubVidHtml.indexOf('data-post="' + id + '"') !== -1) out.xsubVidMixed++; });
out.xsubVidBad = out.xsubVidHtml.indexOf("undefined") !== -1 || out.xsubVidHtml.indexOf("NaN") !== -1;
xsub("image");
out.xsubImgHtml = String(view.innerHTML);
out.xsubImgTiles = tilesOf();
out.xsubImgHasVideo = out.xsubImgHtml.indexOf('data-post="' + XSVIDPOST + '"') !== -1;
xsub("image");   /* 같은 버튼을 다시 누르면 전체 */
out.xsubToggleBack = String(__registry["instasub"].innerHTML || "").indexOf('data-subtab="" aria-pressed="true"') !== -1;
chip("weibo");
out.xsubHiddenElsewhere = __registry["instasub"].hidden === true;
chip("all");

/* 25. 🎙 인터뷰 서브 탭 — 전체 · 영상 인터뷰 · 서면 인터뷰 (2026-12-13) */
function isub(v){ __registry["instasub"]._h["click"](fake("[data-subtab]", v)); }
var IVALL = IV_JSON;
var IVV = IVALL.filter(function(it){ return it.type === "video"; });
var IVW = IVALL.filter(function(it){ return it.type !== "video"; });
chip("interview");
out.isubHtml = String(__registry["instasub"].innerHTML || "");
out.isubShown = __registry["instasub"].hidden === false;
out.isubAllPressed = out.isubHtml.indexOf('data-subtab="" aria-pressed="true"') !== -1;
out.isubRows = count(view.innerHTML, 'class="ivrow');
out.isubWantAll = IVALL.length;
out.isubKindBadges = count(view.innerHTML, 'class="ivkind');
out.isubQnCount = count(view.innerHTML, 'class="ivqn"');
out.isubVidQnCount = count(view.innerHTML, 'class="ivqn vid"');
out.isubInfo = String(__registry["info"].innerHTML || "");
var IV_FIRST_VID = IVV.length ? IVV[0].id : "";
var IV_FIRST_WR = IVW.length ? IVW[0].id : "";
isub("video");
out.isubVidHtml = String(view.innerHTML);
out.isubVidRows = count(view.innerHTML, 'class="ivrow');
out.isubWantVid = IVV.length;
out.isubVidBar = String(__registry["instasub"].innerHTML || "");
out.isubVidOnly = true;
IVW.forEach(function(it){ if (out.isubVidHtml.indexOf('data-iv="' + it.id + '"') !== -1) out.isubVidOnly = false; });
out.isubVidHasVideo = IV_FIRST_VID ? out.isubVidHtml.indexOf('data-iv="' + IV_FIRST_VID + '"') !== -1 : false;
out.isubVidBad = out.isubVidHtml.indexOf("undefined") !== -1 || out.isubVidHtml.indexOf("NaN") !== -1;
/* 영상 인터뷰 줄을 누르면 게시글 상세(영상·원문 링크)가 열린다 */
__registry["view"]._h["click"](fake("[data-iv]", IV_FIRST_VID));
out.isubVidPostOpen = __registry["post"].hidden === false;
out.isubVidPostImg = String(__registry["postimg"].src || "");
out.isubVidPostLinks = String(__registry["postlinks"].innerHTML || "");
out.isubVidIvHidden = __registry["ivpost"].hidden === true;
__registry["post"]._h["click"](fake("[data-pclose]", "1"));
out.isubVidPostClosed = __registry["post"].hidden === true;
isub("written");
out.isubWrHtml = String(view.innerHTML);
out.isubWrRows = count(view.innerHTML, 'class="ivrow');
out.isubWantWr = IVW.length;
out.isubWrOnly = true;
IVV.forEach(function(it){ if (out.isubWrHtml.indexOf('data-iv="' + it.id + '"') !== -1) out.isubWrOnly = false; });
out.isubWrHasWritten = IV_FIRST_WR ? out.isubWrHtml.indexOf('data-iv="' + IV_FIRST_WR + '"') !== -1 : false;
out.isubWrThumbSrcs = [];
(function(){ var re = /class="ivthumb" src="([^"]+)"/g, mm, hh = out.isubWrHtml;
  while ((mm = re.exec(hh))) out.isubWrThumbSrcs.push(mm[1]); })();
/* 서면 인터뷰 줄은 지금처럼 본문(Q&A)이 열린다 */
__registry["view"]._h["click"](fake("[data-iv]", IV_FIRST_WR));
out.isubWrBodyOpen = __registry["ivpost"].hidden === false;
__registry["ivclose"]._h["click"]({});
out.isubWrBodyClosed = __registry["ivpost"].hidden === true;
isub("written");   /* 같은 버튼을 다시 누르면 전체 */
out.isubToggleBack = String(__registry["instasub"].innerHTML || "").indexOf('data-subtab="" aria-pressed="true"') !== -1;
chip("behind");
out.isubHiddenElsewhere = __registry["instasub"].hidden === true;
chip("all");

JSON.stringify(out);
"""


def pick(pred, key, rev=True):
    rows = [e for e in MEDIA if pred(e)]
    rows.sort(key=key, reverse=rev)
    return rows[0]


multi = [e for e in MEDIA if 1 < len(tl(e)) <= 12][0]
single = [e for e in MEDIA if len(tl(e)) == 1][0]


# 사진과 영상이 한 묶음에 섞인 기록(카톡방 묶음 등) — 사진 칸에는 영상 링크를 붙이지 않는다
# 사진 칸에는 영상 링크를 붙이지 않는다 (순수 영상 게시물은 그 영상 재생 유지)
def _mix_shots(e):
    if not (e.get("videos") or []):
        return None
    th = tl(e)
    vids = [i for i in range(len(th)) if video_of_thumb(e, i)]
    photos = [i for i in range(len(th)) if video_of_thumb(e, i) is None]
    if not vids or not photos:
        return None
    return photos, vids


mix_posts = [e for e in ALL if _mix_shots(e)]


def _has_video_link(e):
    for l in e.get("links") or []:
        if ".mp4" in str(l.get("url") or "") or "영상" in str(l.get("label") or ""):
            return True
    return False


mix_post = ([e for e in mix_posts if _has_video_link(e)] or mix_posts)[0]
MIX_PHOTO_I, MIX_VIDS = _mix_shots(mix_post)
MIX_VID_I = MIX_VIDS[0]
vid_post = [e for e in ALL if e["kind"] == "video" and len(tl(e)) == 1][0]
cap_post = [e for e in MEDIA if e["caption"].strip()][0]
nocap_post = [e for e in MEDIA if not e["caption"].strip()][0]
ko_post = [e for e in MEDIA if (e.get("captionKo") or "").strip()][0]
noko_post = [e for e in MEDIA if e["caption"].strip() and not (e.get("captionKo") or "").strip()][0]
author_post = [e for e in MEDIA if e.get("author")][0]
first_feed = max(FEED, key=lambda e: (e["date"], e.get("time") or ""))

harness = harness.replace("PRESS_IDS", json.dumps([e["id"] for e in PRESS]))
harness = harness.replace("FAN_IDS", json.dumps([e["id"] for e in FAN]))
# 전체보기는 사진 없는 촬영 일정을 빼고 보여 준다 — 사진이 있는 촬영 기록(12-04 예고편)은 전체보기에도 뜬다
harness = harness.replace("SHOOT_IDS", json.dumps([e["id"] for e in SHOOT if not tl(e)]))
harness = harness.replace("SHOOT_ALL_IDS", json.dumps([e["id"] for e in SHOOT]))
harness = harness.replace("BEHIND_IDS", json.dumps([e["id"] for e in BEHIND]))
harness = harness.replace("LOOK_SHOTS", json.dumps([it["shot"] for it in LOOKS]))
harness = harness.replace("IV_JSON", json.dumps([{"id": i["id"], "type": i.get("type")}
                                                for i in (DATA.get("interviews") or [])], ensure_ascii=False))
harness = harness.replace("ALL_IDS", json.dumps([e["id"] for e in ALL]))
harness = harness.replace("BOX_ROWS", json.dumps([
    {"id": e["id"], "platform": e["platform"], "date": e["date"],
     "magazine": e.get("magazine"), "brand": e.get("brand"), "shots": len(tl(e))}
    for e in ALL], ensure_ascii=False))
harness = harness.replace("MULTI_ID", json.dumps(multi["id"]))
harness = harness.replace("MIX_ID", json.dumps(mix_post["id"]))
harness = harness.replace("MIX_PHOTO_I", json.dumps(MIX_PHOTO_I))
harness = harness.replace("MIX_VID_I", json.dumps(MIX_VID_I))
harness = harness.replace("VID_ID", json.dumps(vid_post["id"]))
harness = harness.replace("SINGLE_ID", json.dumps(single["id"]))
harness = harness.replace("NOCAP_ID", json.dumps(nocap_post["id"]))
harness = harness.replace("CAP_ID", json.dumps(cap_post["id"]))
harness = harness.replace("NOKO_ID", json.dumps(noko_post["id"]))
harness = harness.replace("KO_ID", json.dumps(ko_post["id"]))
harness = harness.replace("AUTHOR_ID", json.dumps(author_post["id"]))
harness = harness.replace("FIRST_ID", json.dumps(first_feed["id"]))
harness = harness.replace("HIDE_KEY", json.dumps("yunsik_hidden_v1"))
harness = harness.replace("HIDE_HEAD", json.dumps("윤식 아카이브 삭제 요청:"))
harness = harness.replace("REEL_IDS", json.dumps([e["id"] for e in REELS]))
harness = harness.replace("REEL_ID", json.dumps(REELS[0]["id"]))
XHS = [e for e in ALL if e["platform"] == "xiaohongshu"]
XHS_VID = [e for e in XHS if e.get("videos")]
XHS_IMG = [e for e in XHS if not e.get("videos")]
harness = harness.replace("XSIMGIDS", json.dumps([e["id"] for e in XHS_IMG]))
harness = harness.replace("XSVIDPOST", json.dumps(XHS_VID[0]["id"]))

HIDE = [e for e in FAN if len(tl(e)) == 2][0]
HIDE_KEY = "yunsik_hidden_v1"
HIDE_HEAD = "윤식 아카이브 삭제 요청:"
HIDE_ASSET = tl(HIDE)[0]
HIDE_COUNT = len(tl(HIDE))
harness = harness.replace("HIDE_PLAT", json.dumps(HIDE["platform"]))
harness = harness.replace("HIDE_ID", json.dumps(HIDE["id"]))
harness = harness.replace("HIDE_ASSET", json.dumps(HIDE_ASSET))
harness = harness.replace("HIDE_COUNT", json.dumps(HIDE_COUNT))
harness = harness.replace("ROUTE_COUNTS", json.dumps(ROUTE_COUNTS))
harness = harness.replace("POCA_ID", json.dumps(POCA[0]["id"]))
harness = harness.replace("POCA_SHOTS", json.dumps([t for e in POCA for t in (e.get("thumbs") or [])]))
harness = harness.replace("STVID_N", json.dumps(str(STATION["n"])))

ctx = quickjs.Context()
result = json.loads(ctx.eval(harness))

fails = []


def check(name, cond, extra=""):
    print(("  ✓ " if cond else "  ✗ ") + name + ((" — " + str(extra)) if extra != "" else ""))
    if not cond:
        fails.append(name)


print("[0] 데이터 분류")
check("기록 %d건 (앰배서더는 브랜드 공식 계정분 29박스 · 2026-12-13 9/26 XCrossOver 2건 분리 · 12-14 STUDIO OAK 4박스 · 팬미팅 착장샷 20장)" % len(ALL), len(ALL) == 633, len(ALL))
check("링크 %d개 — 앰배서더 브랜드 박스마다 공식 계정·드라이브 폴더 2개" % sum(len(e["links"]) for e in ALL),
      sum(len(e["links"]) for e in ALL) == 1091, sum(len(e["links"]) for e in ALL))
REMOVED_8 = ["2026-11-25-kakaotalk-emoticon", "2026-09-27-weibo-5347874583612581",
             "2026-09-07-weibo-5340576522178756", "2026-08-20-weibo-5334011182319620",
             "2026-07-31-weibo-5326782052173197", "2026-07-30-weibo-5326461360935684",
             "2026-07-29-weibo-5325988426680658", "2026-09-06-youtube-mag"]
check("12-13 지정 8건(카카오 이모티콘·웨이보 글 6건·유튜브 쇼츠)은 아카이브에서 빠짐",
      not any(i in {e["id"] for e in ALL} for i in REMOVED_8),
      [i for i in REMOVED_8 if i in {e["id"] for e in ALL}])
check("빠진 8건의 썸네일 파일도 남지 않음 (assets/youtube/jKnLoH_UrL0.jpg)",
      not os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets/youtube/jKnLoH_UrL0.jpg")))
check("플랫폼 순서 = 인스타·샤오홍슈·웨이보·애닉이엔티·홍보·앰배서더·유튜브·잡지·팬미팅·포카·라이브·팬캠·촬영·기사",
      PIDS == ["instagram", "xiaohongshu", "weibo", "anicent", "promo", "ambassador", "youtube", "magazine", "fanmeeting",
              "poca", "live", "fan", "shoot", "press"], PIDS)
check("플랫폼 라벨 = 인스타·샤오홍슈·웨이보·애닉이엔티·행사·앰배서더·유튜브·잡지·팬미팅·포카·스캔본·라이브·팬캠·촬영·기사",
      [PLABEL[p] for p in PIDS] == ["인스타", "샤오홍슈", "웨이보", "애닉이엔티", "행사", "앰배서더", "유튜브", "잡지", "팬미팅",
                                   "포카·스캔본", "라이브", "팬캠", "촬영", "기사"],
      [PLABEL[p] for p in PIDS])
check("🎬 비하인드 = 사용자가 고른 10건 (12-13 북한산·글램핑은 유튜브 탭으로만)",
      [e["id"] for e in BEHIND] == BEHIND_10 or
      sorted(e["id"] for e in BEHIND) == sorted(BEHIND_10), [e["id"] for e in BEHIND])
check("behind 는 true 만 (형식)", all(e["behind"] is True for e in ALL if "behind" in e))
check("비하인드 10건이 모두 실제 기록", all(i in {e["id"] for e in ALL} for i in BEHIND_10))
check("비하인드 10건 = 브이로그·비하인드 영상 (영상 칸)",
      all(e["kind"] == "video" for e in BEHIND),
      [(e["id"], e["kind"]) for e in BEHIND if e["kind"] != "video"])
check("새 탭 세 개가 앱 탭 목록에도 들어 있음",
      CATS == ["all"] + PIDS, (CATS, PIDS))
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
      len(plat_list(ALL, "xiaohongshu")) == 66 and all(not e.get("author") for e in plat_list(ALL, "xiaohongshu")))
check("애닉이엔티는 소속사 게시물만 (%d건)" % len(plat_list(ALL, "anicent")),
      len(plat_list(ALL, "anicent")) == 30 and all(e.get("author") == "애닉이엔티" for e in plat_list(ALL, "anicent")))
check("행사는 다른 계정 게시물만 (%d건)" % len(plat_list(ALL, "promo")),
      all(e.get("author") for e in plat_list(ALL, "promo")))
check("라이브 %d건 — 전부 생방송 기록" % len(LIVE),
      len(LIVE) == 21 and all("라이브" in e["title"] for e in LIVE), len(LIVE))
check("라이브에 인스타·프롬·도우인·샤오홍슈 라이브", {"인스타 라이브", "프롬 라이브", "도우인 라이브", "샤오홍슈 라이브"} <=
      {e["tags"][0] for e in LIVE}, sorted({e["tags"][0] for e in LIVE}))
check("유튜브에는 라이브 다시보기가 섞이지 않음",
      not any(re.search(r"인스타그램 라이브|Fromm Live|도우인 라이브", l["label"]) for e in plat_list(ALL, "youtube") for l in e["links"]))
check("촬영 5건 = 사진 없는 촬영 일정 4건 + 12-04 〈영원의 밤〉 예고편 1건",
      len(SHOOT) == 5 and len([e for e in SHOOT if not tl(e)]) == 4 and
      [e["id"] for e in SHOOT if tl(e)] == ["2026-12-04-xhs-eternal-night-teaser"],
      [(e["id"], len(tl(e))) for e in SHOOT])
check("기사 3건 — 마카오 피날레·어반 소피스티케이션 행사·2026 iMGC 보도", len(PRESS) == 3, len(PRESS))
check("전신샷 %d착장" % len(LOOKS), 20 <= len(LOOKS) <= 60, len(LOOKS))
XHS12 = [e for e in ALL if e["id"] == "2026-12-09-xhs-6b19237a"]
ST34ROWS = {e["id"] for e in route_rows([st for p2 in (DATA.get("route") or {}).get("periods") or []
                                         for st in p2.get("stations") or [] if st["n"] == 34][0])}
check("샤오홍슈 12장 게시물 1건 — 사진 12장", len(XHS12) == 1 and len(tl(XHS12[0])) == 12,
      len(tl(XHS12[0])) if XHS12 else 0)
check("샤오홍슈 12장 게시물이 34번 정거장(어반 소피스티케이션)에 연결",
      bool(XHS12) and XHS12[0]["id"] in ST34ROWS, len(ST34ROWS))
DZWB = [e for e in ALL if e["id"] == "2026-12-11-weibo-dazed-behind"]
ST31ROWS = {e["id"] for e in route_rows([st for p2 in (DATA.get("route") or {}).get("periods") or []
                                        for st in p2.get("stations") or [] if st["n"] == 31][0])}
check("12-11 웨이보 데이즈드 비하인드 — 사진 9장 · 21:30 · 웨이보 링크",
      len(DZWB) == 1 and len(tl(DZWB[0])) == 9 and DZWB[0].get("time") == "21:30" and
      any("weibo.com" in l["url"] for l in DZWB[0]["links"]),
      len(tl(DZWB[0])) if DZWB else 0)
check("12-11 웨이보 데이즈드 비하인드가 31번 정거장(데이즈드)에 연결",
      bool(DZWB) and DZWB[0]["id"] in ST31ROWS, len(ST31ROWS))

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
check("전체보기에 사진 없는 촬영 일정은 없음", result["hasShootIds"] is False)
check("전체보기에 사진 있는 촬영 기록(12-04 〈영원의 밤〉 예고편)은 있음",
      result["hasShootAllIds"] is True)
check("전체보기 상단 사설 박스 없음", result["feedNoBlurb"] is True)
check("undefined/NaN 없음", not result["badHtml"])
check("헤더 총 건수", str(len(ALL)) in result["countText"], result["countText"])
exp_photos = sum(len(tl(e)) for e in ALL)
check("정보줄 기록·사진 수", ("<b>%d</b> 기록" % len(ALL)) in result["infoText"] and
      ("사진 <b>{:,}</b>장".format(exp_photos)) in result["infoText"], result["infoText"])

print()
print("[1b] 대분류 칩")
check("칩 17개", result["chips"] == 17, result["chips"])
check("칩 이름", result["chipLabels"] == CHIP_LABELS, result["chipLabels"])
check("전체보기 칩이 선택 상태", result["chipAllPressed"] is True)
check("🎬 비하인드 칩이 선택 표시", result["behindPressed"] is True)
check("비하인드 탭 = 비하인드 기록 %d건 전부" % len(BEHIND), result["behindTiles"] == len(BEHIND),
      "%s vs %s" % (result["behindTiles"], len(BEHIND)))
check("비하인드 탭에 비하인드 기록이 빠짐없이 등장", result["behindHit"] == len(BEHIND),
      "%s vs %s" % (result["behindHit"], len(BEHIND)))
check("브이로그 탭 정보줄", ("<b>%d</b>건 브이로그" % len(BEHIND)) in result["behindInfo"], result["behindInfo"])
check("비하인드 탭에서는 달력 숨김", result["behindCalHidden"] is True or result["behindCalHidden"] == "true",
      result["behindCalHidden"])
check("비하인드 탭에 undefined/NaN 없음", result["behindBadHtml"] is False)
check("비하인드 상세에 #비하인드 태그 칩", '<span class="ptag bh">#비하인드</span>' in HTML and "lbtags .bhtag" in HTML)
check("정거장 영상 카드 재생 버튼 = 글자 없는 원형 (vtag)",
      '<span class="vtag" aria-hidden="true">' in HTML and ".rmcard .vtag{" in HTML and
      '.rmcard .vtag svg{width:12px' in HTML)
check("웨이보 칩 아이콘 = 작은 눈 로고 SVG (💬 아님)",
      "<svg" in result["chipWeibo"] and "💬" not in result["chipWeibo"] and "웨이보" in result["chipWeibo"],
      result["chipWeibo"])

print()
print("[1c] 새 탭 분류 — 유튜브·웨이보·잡지·팬미팅")
YT = plat_list(ALL, "youtube")
MOVE_FROM_PROMO = ["2026-05-26-jungwoo-bukhansan", "2026-07-08-jungwoo-glamping",
                   "2026-10-23-jungwoo-vlog-cannes", "2026-08-19-sohu-korea-interview",
                   "2026-09-07-chaoroom-ep40"]
BY_ID_ALL = {e["id"]: e for e in ALL}
WB = plat_list(ALL, "weibo")
MAG = plat_list(ALL, "magazine")
FM = plat_list(ALL, "fanmeeting")
OAK = [e for e in YT if e.get("author") == "STUDIO OAK"]
OAK_IDS = {e["id"] for e in OAK}
OAK_BOXES = {"2026-06-19-oak-greeting": ("STUDIO OAK · 인사·대본리딩", 4),
             "2026-06-30-oak-commentary": ("STUDIO OAK · 코멘터리", 5),
             "2026-06-27-oak-behind": ("STUDIO OAK · 비하인드", 5),
             "2026-06-28-oak-content": ("STUDIO OAK · 채널 콘텐츠", 5)}
check("유튜브 %d건 = 2022 구석구석 8편 + 12-13 행사에서 옮긴 채널 영상 5편 + 12-01 데이즈드 무비 릴스 1편 + 12-14 STUDIO OAK 4박스" % len(YT),
      len(YT) == 19 and len(OAK) == 4 and len([e for e in YT if e["tags"] == ["구석구석"]]) == 8 and
      {e["id"] for e in YT} >= {"2026-05-26-jungwoo-bukhansan", "2026-07-08-jungwoo-glamping",
                              "2026-10-23-jungwoo-vlog-cannes", "2026-08-19-sohu-korea-interview",
                              "2026-09-07-chaoroom-ep40", "2026-12-01-dazed-movie-reel"},
      [e["title"][:20] for e in YT])
check("STUDIO OAK 4박스 = 인사·대본리딩 4 · 코멘터리 5 · 비하인드 5 · 채널 콘텐츠 5 (19장, 쇼츠 제외)",
      {e["id"]: (e["thumbMedia"][0], len(tl(e))) for e in OAK} == OAK_BOXES and
      sum(len(tl(e)) for e in OAK) == 19,
      {e["id"]: len(tl(e)) for e in OAK})
check("OAK 카드마다 assets/youtube/{영상ID}.jpg 썸네일 + 같은 영상의 유튜브 원문 링크",
      all(re.match(r"assets/youtube/[\w-]{6,}\.jpg$", src) and
          any(re.search(r"/([\w-]{6,})\.jpg$", src).group(1) in l["url"] for l in e["shotLinks"][i])
          for e in OAK for i, src in enumerate(tl(e))),
      [e["id"] for e in OAK if not all(re.match(r"assets/youtube/", s) for s in tl(e))])
check("OAK 카드마다 제목·촬영일·설명·원문 링크가 있고 날짜는 06-19~07-31",
      all(len(e["thumbTitles"]) == len(e["thumbDates"]) == len(e["thumbNotes"]) ==
          len(e["shotLinks"]) == len(tl(e)) and
          all("유튜브" in l["label"] and "youtube.com/" in l["url"] for g in e["shotLinks"] for l in g)
          for e in OAK) and
      min(e["dateFrom"] for e in OAK) == "2026-06-19" and max(e["date"] for e in OAK) == "2026-07-31",
      [(e["id"], e["dateFrom"], e["date"]) for e in OAK])
check("OAK 4박스는 타임라인 1번(검사실의 제안) 정거장에만 붙음",
      sorted({st["n"] for st in RST for e in route_rows(st) if e["id"] in OAK_IDS}) == [1],
      sorted({st["n"] for st in RST for e in route_rows(st) if e["id"] in OAK_IDS}))
check("행사를 떠난 5건은 이제 행사(promo)가 아님 — 칸 브이로그만 behind, 북한산·글램핑은 유튜브 탭만, 인터뷰 2건은 인터뷰 게시판",
      not any(e["platform"] == "promo" for e in ALL if e["id"] in MOVE_FROM_PROMO) and
      all(not BY_ID_ALL[i].get("behind") for i in ("2026-05-26-jungwoo-bukhansan",
                                                    "2026-07-08-jungwoo-glamping")) and
      BY_ID_ALL["2026-10-23-jungwoo-vlog-cannes"].get("behind") is True and
      all(not BY_ID_ALL[i].get("behind") for i in MOVE_FROM_PROMO[3:]),
      [(i, BY_ID_ALL[i]["platform"], BY_ID_ALL[i].get("behind")) for i in MOVE_FROM_PROMO])
check("12-01 데이즈드 무비 릴스는 유튜브 탭 — 잡지 탭에 남지 않음",
      BY_ID_ALL["2026-12-01-dazed-movie-reel"]["platform"] == "youtube" and
      "magazine" not in BY_ID_ALL["2026-12-01-dazed-movie-reel"],
      (BY_ID_ALL["2026-12-01-dazed-movie-reel"]["platform"],
       BY_ID_ALL["2026-12-01-dazed-movie-reel"].get("magazine")))
check("12-04 〈영원의 밤〉 예고편은 촬영 탭 — 행사 탭에 남지 않음",
      BY_ID_ALL["2026-12-04-xhs-eternal-night-teaser"]["platform"] == "shoot",
      BY_ID_ALL["2026-12-04-xhs-eternal-night-teaser"]["platform"])
WB_MIDS = [l["url"].rstrip("/").split("/")[-1] for e in WB for l in e["links"]
           if "weibo.com/9118458188/" in l["url"]]
check("웨이보 %d건 — 링크가 모두 웨이보 원문(9118458188)" % len(WB),
      len(WB) == 81 and all(any("weibo.com" in l["url"] or "weibo.cn" in l["url"] for l in e["links"])
                            for e in WB), len(WB))
check("웨이보 = 게시물 하나에 기록 하나 (두 글을 한 기록으로 합치지 않음)",
      len(WB_MIDS) == 81 and len(set(WB_MIDS)) == 81, (len(WB_MIDS), len(set(WB_MIDS))))
check("웨이보 제목은 윤식이 본문 한 줄 — ‘웨이보 — …’ 접두·중복 날짜 없음",
      not any(e["title"].startswith("웨이보 —") or "웨이보 —" in e["title"] for e in WB) and
      not any(re.match(r"^\d{1,2}/\d{1,2}\s", e["title"]) for e in WB) and
      len({e["title"] for e in WB}) == 81,
      [e["title"][:24] for e in WB if e["title"].startswith("웨이보")])
check("웨이보에 영상 27·사진 54·글 0 (글 6건은 12-13 지정 8건으로 삭제)",
      len([e for e in WB if e["kind"] == "video"]) == 27 and
      len([e for e in WB if e["kind"] == "photo"]) == 54 and
      len([e for e in WB if e["kind"] == "news"]) == 0,
      [e["kind"] for e in WB].count("video"))
check("웨이보 영상 27편 — 전부 Drive /preview 인라인 재생 연결",
      all("drive.google.com/file/d/" in (v.get("embed") or "") and (v.get("videoUrl") or "")
          for e in WB for v in (e.get("videos") or [])) and
      sum(len(e.get("videos") or []) for e in WB) == 27,
      sum(1 for e in WB if e.get("videos")))
check("웨이보 9/26 상하이 글과 9/27 창사 글이 각각 따로",
      any(e["date"] == "2026-09-26" and "상하이" in e["title"] for e in WB) and
      any(e["date"] == "2026-09-27" and "창사" in e["title"] for e in WB) and
      len([e for e in WB if e["date"] in ("2026-09-26", "2026-09-27")]) == 2,
      [(e["date"], e["title"][:16]) for e in WB if e["date"].startswith("2026-09-2")])
check("웨이보 리포스트 0건 — 4건 모두 12-13 삭제 대상이었음",
      len([e for e in WB if any("리포스트 원문" in l["label"] for l in e["links"])]) == 0,
      len([e for e in WB if any("리포스트 원문" in l["label"] for l in e["links"])]))

print()
print("[1c-1] 💬 웨이보 탭 — 3열 사진 격자 + 전체·사진·영상 갈래 (2026-12-13)")
check("웨이보 탭 = 3열 격자 칸 %d개 · 1열 박스 0개" % result["wbTiles"],
      result["wbTiles"] == 81 and result["wbBoxes"] == 0,
      (result["wbTiles"], result["wbBoxes"]))
check("칸마다 날짜(MM.DD) %d개 · 장수 배지 %d개 · ▶ 배지 %d개" % (
          result["wbDates"], result["wbMulti"], result["wbPlay"]),
      result["wbDates"] == 81 and result["wbMulti"] == 53 and result["wbPlay"] == 27,
      (result["wbDates"], result["wbMulti"], result["wbPlay"]))
WB_NEWEST = max(WB, key=lambda e: (e["date"], e.get("time") or ""))["id"]
check("첫 칸 = 최신 웨이보 게시물 (12-17 D-2 팬미팅 영상)",
      result["wbFirstPost"] == WB_NEWEST == "2026-12-17-weibo-fanmeeting-d2",
      (result["wbFirstPost"], WB_NEWEST))
check("위에 전체·사진·영상 버튼 3개 · 기본은 전체",
      result["wbSeg"] == 3 and result["wbAllPressed"] is True, result["wbSegHtml"][:90])
check("‘영상’을 누르면 영상 %d칸만 (전부 ▶)" % result["wbVideoTiles"],
      result["wbVideoTiles"] == 27 and result["wbVideoPlay"] == 27 and result["wbVideoSegOn"] is True,
      (result["wbVideoTiles"], result["wbVideoPlay"]))
check("‘사진’을 누르면 사진 %d칸만 (▶ 없음)" % result["wbPhotoTiles"],
      result["wbPhotoTiles"] == 54 and result["wbPhotoPlay"] == 0,
      (result["wbPhotoTiles"], result["wbPhotoPlay"]))
check("텍스트만 있는 칸이 사라진 뒤에도 칸마다 날짜 배지가 붙는다 — 사진 칸과 같은 모양",
      result["wbDates"] == 81)
check("‘전체’로 돌아오면 다시 81칸", result["wbBackTiles"] == 81, result["wbBackTiles"])
check("웨이보 격자에 undefined/NaN 없음", result["wbBad"] is False)
check("잡지 %d건 — 매거진 화보·커버·인터뷰" % len(MAG),
      len(MAG) == 39 and all(e.get("author") for e in MAG), len(MAG))
_PW = {e["id"]: e["title"] for e in MAG if e["id"] in ("2026-08-30-youtube-mag", "2026-08-31-youtube-mag")}
check("파워서클 영상 2건 제목 = ‘파워서클 비하인드’ · ‘파워서클 인터뷰’ (날짜만짜리 제목 아님, 12-13)",
      _PW == {"2026-08-30-youtube-mag": "파워서클 비하인드",
              "2026-08-31-youtube-mag": "파워서클 인터뷰"}, _PW)
for name in ("LOADING", "피가로", "SUPER ELLE", "POWERCIRCLES", "NYLON", "Snack Paper", "데이즈드"):
    check("잡지에 %s" % name,
          any(name.lower() in (e["title"] + " " + " ".join(e["tags"])).lower() for e in MAG))
check("팬미팅 %d건 — 공식 포스터·공지·무대 + 풀버전 9편" % len(FM),
      len(FM) == 27 and all(e.get("author") for e in FM), len(FM))
check("팬미팅에 첫 단독 팬미팅 공지·선예매·방콕 발표",
      any("첫 단독 팬미팅" in e["title"] for e in FM) and
      any("선예매" in (e.get("caption") or "") or "선예매" in e["title"] for e in FM) and
      any("방콕" in e["title"] for e in FM), [e["title"][:22] for e in FM][:6])
check("팬미팅에 검사실의 제안 팬미팅 포스터·FANMEETING 무대",
      any("FANMEETING" in e["title"] or "FANMEETING" in (e.get("caption") or "") or
          "𝙵𝙰𝙽𝙼𝙴𝙴𝚃𝙸𝙽𝙶" in e["title"] for e in FM) and
      sum(1 for e in FM if "ANICCAM" in (e.get("caption") or "")) == 5)
check("팬미팅에 단톡방 사진(카톡방)은 없음 — 팬캠에 둠",
      not any("카톡방" in e["title"] for e in FM))
check("애닉이엔티에 팬미팅 포스터가 남아 있지 않음",
      not any("FANMEETING" in e["title"] for e in plat_list(ALL, "anicent")))
check("팬캠 %d건 — 카톡방 클립 포함" % len(FAN),
      len(FAN) == 138 and any("카톡방" in e["title"] for e in FAN), len(FAN))
check("앰배서더 카드의 원문 링크는 전부 브랜드 공식 샤오홍슈 게시물 (유튜브·애닉이엔티 섞이지 않음)",
      all("rednote.com/discovery/item/" in (x.get("url") or "")
          for e in plat_list(ALL, "ambassador") for l in (e.get("shotLinks") or []) for x in l) and
      not any("youtube" in (x.get("url") or "") or "instagram" in (x.get("url") or "")
              for e in plat_list(ALL, "ambassador") for l in (e.get("shotLinks") or []) for x in l))

def is_video_shot(e, i):
    """앱의 isVideoShot 과 같은 규칙 — 썸네일이 영상 포스터이거나, 영상뿐인 글의 한 장짜리 스틸."""
    if video_of_thumb(e, i):
        return True
    if not (e.get("kind") == "video" or (e.get("videos") or []) or e.get("videoUrl")):
        return False
    return len(tl(e)) <= 1


def box_order(rows, field, sort):
    """앱의 boxGroups 와 같은 규칙 — 박스 이름 목록(미분류는 늘 맨 끝)."""
    groups = {}
    for e in rows:
        name = (e.get(field) or "").strip() or "미분류 (확인 필요)"
        g = groups.setdefault(name, {"name": name, "undecided": not (e.get(field) or "").strip(),
                                     "min": e["date"], "max": e["date"], "photos": 0, "videos": 0, "nil": 0})
        g["min"] = min(g["min"], e["date"])
        g["max"] = max(g["max"], e["date"])
        t = tl(e)
        if not t:
            g["nil"] += 1
            continue
        for i in range(len(t)):
            if is_video_shot(e, i):
                g["videos"] += 1
            else:
                g["photos"] += 1
    return sorted(groups.values(), key=lambda g: (
        g["undecided"],
        (-(int(g["max"].replace("-", ""))) if sort == "desc" else int(g["min"].replace("-", ""))),
        g["name"]))


def box_stat(rows, field, sort="desc"):
    g = box_order(rows, field, sort)
    return {"boxes": len(g), "photos": sum(x["photos"] for x in g),
            "videos": sum(x["videos"] for x in g), "nil": sum(x["nil"] for x in g),
            "undecided": sum(1 for x in g if x["undecided"]),
            "names": [x["name"] for x in g]}



def box_info_expect(rows, field, word, sort="desc"):
    """앱의 boxInfoHTML 과 같은 문자열."""
    st = box_stat(rows, field, sort)
    bits = []
    if st["photos"]:
        bits.append("사진 <b>%s</b>장" % format(st["photos"], ","))
    if st["videos"]:
        bits.append("영상 <b>%s</b>편" % format(st["videos"], ","))
    if not bits:
        bits.append("사진 <b>0</b>장")
    s = "<b>%d</b>%s · %s" % (st["boxes"], word, " · ".join(bits))
    if st["undecided"]:
        s += " · 미분류 <b>%d</b>박스" % st["undecided"]
    return s


print()
print("[1c] 📚 잡지 · ✨ 앰배서더 박스 분류 (2026-12-11)")
AMB = plat_list(ALL, "ambassador")
MAG_LABELS = sorted({(e.get("magazine") or "").strip() or "미분류 (확인 필요)" for e in MAG})
AMB_BRANDS = sorted({e.get("brand") for e in AMB})
MAG_ST = box_stat(MAG, "magazine", "desc")
MAG_ST_ASC = box_stat(MAG, "magazine", "asc")
AMB_ST = box_stat(AMB, "brand", "desc")
AMB_ST_ASC = box_stat(AMB, "brand", "asc")
check("platforms: ambassador=앰배서더(✨)", PLABEL.get("ambassador") == "앰배서더" and
      [p for p in DATA["platforms"] if p["id"] == "ambassador"][0].get("emoji") == "✨",
      PLABEL.get("ambassador"))
check("잡지 41건 모두 magazine(잡지명) 필드 — 못 정한 1건은 빈 문자열",
      all(isinstance(e.get("magazine"), str) for e in MAG) and
      len([e for e in MAG if not e["magazine"].strip()]) == 1,
      {e["id"]: e.get("magazine") for e in MAG if not (e.get("magazine") or "").strip()})
check("잡지 박스 %d종 = %r" % (len(MAG_LABELS), MAG_LABELS),
      len(MAG_LABELS) == MAG_ST["boxes"] and
      {"LOADING U", "마담 피가로 오뜨", "SUPER ELLE", "势界 POWERCIRCLES", "NYLON 尼龙", "NYLON Korea",
       "데이즈드 (무비 에디션)", "SnackPaper", "미분류 (확인 필요)"} == set(MAG_LABELS),
      MAG_LABELS)
check("잡지 박스 안 낱장 = 사진 %d장 · 영상 %d편 · 링크 %d건 (숨기지 않고 전부)" % (MAG_ST["photos"], MAG_ST["videos"], MAG_ST["nil"]),
      MAG_ST["photos"] + MAG_ST["videos"] + MAG_ST["nil"] == sum(len(tl(e)) or 1 for e in MAG), MAG_ST)
check("잡지 박스 순서 = 최신순 · 미분류 맨 끝",
      result["magDescNames"] == MAG_ST["names"] and MAG_ST["names"][-1] == "미분류 (확인 필요)",
      (result["magDescNames"], MAG_ST["names"]))
check("잡지 정렬 토글 오래된순으로 누르면 순서가 뒤집힘 (미분류는 그대로 끝)",
      result["magAscNames"] == MAG_ST_ASC["names"] and result["magAscNames"] != result["magDescNames"] and
      result["magAscNames"][-1] == "미분류 (확인 필요)",
      (result["magAscNames"], MAG_ST_ASC["names"]))
check("잡지 이름표 %d줄 · 낱장 수·정렬 토글 = 화면" % MAG_ST["boxes"],
      result["magBoxes"] == MAG_ST["boxes"] and
      result["magShotButtons"] == result["magShots"] == MAG_ST["photos"] + MAG_ST["videos"] and
      result["magTiles"] == MAG_ST["photos"] + MAG_ST["videos"] + MAG_ST["nil"] and
      result["magSortBtns"] == 2 and
      result["magSortDesc"] is True and result["magAscPressed"] is True and result["magDescPressed"] is True,
      (result["magBoxes"], result["magTiles"], result["magShots"], result["magShotButtons"]))
MAG_MULTI = len([e for e in MAG if 1 < len(tl(e)) <= 3])
MAG_WIDE = len([e for e in MAG if len(tl(e)) > 3])
MAG_NIL = len([e for e in MAG if not tl(e)])
check("잡지 = 게시물마다 1열 풀폭 박스 %d개 (2열 좁은 카드 아님 · 사진 없는 기록 %d개는 '사진 없음' 카드)" % (len(MAG), MAG_NIL),
      result["magCards"] == len(MAG) and
      result["magNilTiles"] == MAG_NIL and len(result["magTitles"]) == len(MAG) and
      result["magRails"] == len(MAG),
      (result["magCards"], result["magNilTiles"], result["magRails"], len(result["magTitles"])))
check("사진이 3장을 넘는 게시물 %d개만 '옆으로 →' 안내 (그 이하는 안내 없이 한눈에)" % MAG_WIDE,
      result["magSlidetext"] == MAG_WIDE, (result["magSlidetext"], MAG_WIDE))
check("잡지 박스 제목 = '날짜 · 제목' (끝의 '(사진 N장)' 꼬리는 뺌)",
      len(result["magTitles"]) == len(MAG) and
      all(re.match(r"^\d{2}\.\d{2} \S", t) and not re.search(r"\(사진\s*\d+\s*장", t) for t in result["magTitles"]),
      result["magTitles"][:3])
MAG_FIRST_BOX_IDS = {e["id"] for e in MAG
                     if ((e.get("magazine") or "").strip() or "미분류 (확인 필요)") == MAG_ST["names"][0]}
check("카드 제목을 누르면 그 게시물 상세 (data-post = 첫 박스의 카드)",
      result["magFirstCardPost"] in MAG_FIRST_BOX_IDS, (result["magFirstCardPost"], sorted(MAG_FIRST_BOX_IDS)[:2]))
check("타일의 1/9 같은 분수 번호 없음 · 1열 박스 뼈대(rmsect/rmrail/rmcard) 그대로",
      "boxnum" not in result["magHtml"] and "boxnum" not in HTML and
      ".pboxname{" in HTML and ".rmsect{" in HTML and ".rmrail{" in HTML and
      ".mboxposts{display:flex;flex-direction:column" in HTML and
      "grid-template-columns:repeat(2,minmax(0,1fr));gap:7px" not in HTML)
check("잡지 박스 정보줄 = N종 잡지 · 사진 X장 · 영상 Y편",
      box_info_expect(MAG, "magazine", "종 잡지") in result["magInfo"],
      (box_info_expect(MAG, "magazine", "종 잡지"), result["magInfo"]))
check("잡지 낱장을 누르면 라이트박스로 바로 열림",
      result["magLbOpen"] is True and
      (result["magLbSrc"].startswith("assets/") or "youtube" in result["magLbVid"]),
      (result["magLbOpen"], result["magLbSrc"], result["magLbVid"]))
check("잡지 탭에서는 달력 숨김", result["magCalHidden"] is True)
check("잡지 탭에 다른 플랫폼 안 섞임", result["magViolations"] == 0, result["magViolations"])
check("박스 낱장 영상 배지 = 글자 없는 원형 재생 아이콘 (vtag)",
      ".rmcard .vtag{" in HTML and ".rmcard .vtag svg{width:12px" in HTML)
check("앰배서더 %d건 — 브랜드 %d곳 박스" % (len(AMB), len(AMB_BRANDS)),
      len(AMB) == 29 and all(e.get("brand") for e in AMB) and len(AMB_BRANDS) == 13, AMB_BRANDS)
check("앰배서더 브랜드 13 = 공식 계정에서 윤식 사진·영상을 확인한 브랜드 (LEECN莉肯 샤오홍슈 공식 계정 포함)",
      {"SnackPaper", "SEROVA", "녹색동행 교통카드", "Mooekiss", "ROCKINGZOO", "XCrossOver", "MARIE DALGAR",
       "Spes", "Aarye", "Jmoon", "SANSHI", "freiol", "LEECN"} == set(AMB_BRANDS), AMB_BRANDS)
check("앰배서더 이름표 = 브랜드별 · 최신순 · 낱장 전부",
      result["ambBoxes"] == AMB_ST["boxes"] and result["ambNames"] == AMB_ST["names"] and
      result["ambTiles"] == AMB_ST["photos"] + AMB_ST["videos"] + AMB_ST["nil"] and
      result["ambShots"] == AMB_ST["photos"] + AMB_ST["videos"] and
      result["ambSortBtns"] == 2 and result["ambDescNames"] == AMB_ST["names"],
      (result["ambNames"], AMB_ST["names"]))
check("앰배서더 정렬 토글 = 오래된순으로 뒤집힘",
      result["ambAscNames"] == AMB_ST_ASC["names"] and result["ambAscNames"] != result["ambDescNames"] and
      result["ambAscPressed"] is True,
      (result["ambAscNames"], AMB_ST_ASC["names"]))
AMB_MULTI = len([e for e in AMB if 1 < len(tl(e)) <= 3])
AMB_WIDE = len([e for e in AMB if len(tl(e)) > 3])
AMB_NIL = len([e for e in AMB if not tl(e)])
check("앰배서더 = 게시물마다 1열 풀폭 박스 %d개 · '옆으로 →' %d개 · '사진 없음' 카드 %d개" % (len(AMB), AMB_WIDE, AMB_NIL),
      result["ambCards"] == len(AMB) and result["ambSlidetext"] == AMB_WIDE and result["ambNilCards"] == AMB_NIL,
      (result["ambCards"], result["ambSlidetext"], result["ambNilCards"]))
check("앰배서더 박스 제목 = '날짜 · 제목' ('(사진 N장)' 꼬리 없음)",
      len(result["ambTitles"]) == len(AMB) and
      all(re.match(r"^\d{2}\.\d{2} \S", t) and not re.search(r"\(사진\s*\d+\s*장", t) for t in result["ambTitles"]),
      result["ambTitles"][:3])
check("앰배서더 브랜드 버튼 = 13곳 + 전체 1 · 처음엔 전체 보기", 
      result["ambChips"] == 14 and result["ambChipAll"] is True and
      sorted([x for x in result["ambChipNames"] if x]) == AMB_BRANDS,
      (result["ambChips"], [x for x in result["ambChipNames"] if x]))
check("브랜드 버튼을 누르면 그 브랜드 박스만 위로 — 다시 누르면 전체 복귀 (%s)" % result["ambBrand"],
      result["ambFilterPressed"] is True and result["ambFilterNote"] == 1 and
      result["ambFilterBoxes"] > 0 and
      all(n.startswith(result["ambBrand"]) or n == result["ambBrand"] for n in result["ambFilterNames"]) and
      len(result["ambFilterNames"]) < len(result["ambResetNames"]) and
      result["ambResetBoxes"] == result["ambBoxes"] and result["ambResetNames"] == result["ambNames"],
      (result["ambFilterNames"], result["ambResetBoxes"], result["ambBoxes"]))
check("앰배서더 박스 정보줄 = N개 브랜드 · 사진 X장 · 영상 Y편",
      box_info_expect(AMB, "brand", "개 브랜드") in result["ambInfo"],
      (box_info_expect(AMB, "brand", "개 브랜드"), result["ambInfo"]))
check("앰배서더 탭에 다른 플랫폼 안 섞임", result["ambViolations"] == 0, result["ambViolations"])
check("전체보기(all)에 앰배서더 기록이 그대로 (%d건)" % result["allAmbWant"],
      result["allHasAmb"] == result["allAmbWant"] and result["allAmbWant"] > 0,
      (result["allHasAmb"], result["allAmbWant"]))
check("행사(promo) 탭에는 행사·매체 게시물만 — 브랜드 공식 광고 없음",
      len(plat_list(ALL, "promo")) == 5 and not any("brand" in e for e in plat_list(ALL, "promo")),
      len(plat_list(ALL, "promo")))
URBAN_IDS = ["2026-12-09-us-holiday-emoz", "2026-12-09-us-holiday-hiphye", "2026-12-09-us-holiday-halcyon",
             "2026-12-09-us-holiday-halcyon-30s", "2026-12-09-us-holiday-haokoreamag", "2026-12-09-us-holiday-coli-01",
             "2026-12-09-us-holiday-coli-02", "2026-12-09-us-holiday-haokoreamag-02",
             "2026-12-09-us-holiday-haokoreamag-03", "2026-12-09-us-holiday-catchup"]
BY_ID = {e["id"]: e for e in ALL}
URBAN = [BY_ID[i] for i in ["2026-12-09-urban-sofistication-holiday"] if i in BY_ID]
check("어반 소피스티케이션 10건은 행사(promo) 1박스로 (카드 11장 · 원본 10건은 따로 남지 않음)",
      len(URBAN) == 1 and URBAN[0]["platform"] == "promo" and "brand" not in URBAN[0] and
      len(URBAN[0]["thumbs"]) == 11 and len(URBAN[0].get("videos") or []) == 11 and
      not any(i in BY_ID for i in URBAN_IDS),
      [i for i in URBAN_IDS if i in BY_ID][:3])

print()
print("[2] 개별 플랫폼 탭 — 정거장 상세와 같은 1열 풀폭 박스 (2026-12-12)")
for pid in ("instagram", "xiaohongshu", "anicent", "promo", "youtube", "fanmeeting", "live", "fan", "shoot"):
    rows = plat_list(ALL, pid)
    # section 으로 묶은 기록(팬미팅 풀버전 9편)은 탭 맨 위 한 박스(.rmsect fmfull)로 빠진다
    plain = [e for e in rows if not (e.get("section") or "").strip()]
    got = result["plat"][pid]
    h = got["html"]
    want_cards = sum(len(tl(e)) or 1 for e in plain)   # 사진 없는 기록은 대체 카드 1장
    check("%s 박스 %d개 · [%s] 배지 · 날짜 · 사진 N장" % (PLABEL[pid], len(plain), PLABEL[pid]),
          got["tiles"] == len(plain) and
          h.count('<section class="rmsect pbox"') == len(plain) and
          ('<span class="rmpill"' in h and (">" + PLABEL[pid] + "</span>") in h) and
          h.count('class="pboxdate"') == len(plain) and
          h.count('class="rmrail"') == len(plain) and
          h.count('class="rmcard') == want_cards and
          'class="igtile' not in h,
          (got["tiles"], h.count('class="pboxdate"'), h.count('class="rmrail"'), h.count('class="rmcard')))
    check("%s 탭에 다른 플랫폼 안 섞임" % PLABEL[pid], got["mixed"] == 0, got["mixed"])

print()
print("[2a] 🎤 팬미팅 탭 맨 위 — 『검사실의 제안』 팬미팅 풀버전 9편 (2026-12-12)")
FULL = [e for e in FM if (e.get("section") or "").strip()]
FULL_IDS = ["2026-08-09-youtube-GpoT7VPcZ3U", "2026-08-22-youtube-En7-nZ50E9o",
            "2026-08-22-youtube-zp-ESYeNI3c", "2026-08-29-youtube-0s1n27ZbrKA",
            "2026-09-05-youtube-YEr4EbJof0A", "2026-09-06-youtube-TrkM5alozIU",
            "2026-10-18-youtube-ArhXuaxcSRs", "2026-10-31-youtube-USCSer8wcPU",
            "2026-11-21-youtube-sN1Thrw-xBQ"]
check("section 『검사실의 제안』 팬미팅 풀버전 = 9편",
      len(FULL) == 9 and all(e.get("section") == "『검사실의 제안』 팬미팅 풀버전" for e in FULL),
      len(FULL))
check("9편 id — 8.09 마카오 1차 → 11.21 호치민",
      sorted(e["id"] for e in FULL) == sorted(FULL_IDS),
      sorted(set(FULL_IDS) - {e["id"] for e in FULL}))
check("9편 모두 kind=video · 유튜브 링크 1편(본체) · embed 는 youtube/embed · 태그 1개",
      all(e["kind"] == "video" and len(e.get("videos") or []) == 1 and
          e["embed"].startswith("https://www.youtube.com/embed/") and
          len(e.get("tags") or []) == 1 and e["tags"] == ["검사실의 제안"] and
          e["thumbs"] == ["assets/youtube/%s.jpg" % e["videos"][0]["name"]] for e in FULL),
      [(e["id"], e.get("tags")) for e in FULL])
check("9편 모두 썸네일 파일이 저장소에 있음 (800px JPEG)",
      all((ROOT / t).is_file() for e in FULL for t in tl(e)),
      [t for e in FULL for t in tl(e) if not (ROOT / t).is_file()])
check("9편 길이(초)가 원제·설명과 일치",
      [f["videos"][0]["dur"] for f in sorted(FULL, key=lambda e: (e["date"], e.get("time") or ""))] ==
      [4439, 6500, 7382, 6371, 5665, 5867, 6001, 6432, 6165],
      [f["videos"][0]["dur"] for f in sorted(FULL, key=lambda e: (e["date"], e.get("time") or ""))])
check("팬미팅 탭 맨 위 = 섹션 박스 1개 · 칸 9장 · 섹션 뒤에 기존 기록 19박스",
      result["fmSecBoxes"] == 1 and result["fmSecCards"] == 9 and
      result["fmSecFirst"] is True and result["plat"]["fanmeeting"]["tiles"] == 19,
      (result["fmSecBoxes"], result["fmSecCards"], result["fmSecFirst"], result["plat"]["fanmeeting"]["tiles"]))
check("섹션 머리 = 『검사실의 제안』 팬미팅 풀버전 · 영상 9편 · 유튜브",
      result["fmSecNames"] == ["『검사실의 제안』 팬미팅 풀버전"] and
      "영상 9편 · 유튜브" in result["fmSecHtml"] and
      "2026.08.09 → 2026.11.21" in result["fmSecHtml"],
      result["fmSecNames"])
check("칸마다 날짜·길이·회차 이름 (08.09 → 11.21 · 1:13:59 → 1:42:45)",
      result["fmSecDates"] == ["08.09", "08.22", "08.22", "08.29", "09.05", "09.06",
                               "10.18", "10.31", "11.21"] and
      result["fmSecDurs"] == ["1:13:59", "1:48:20", "2:03:02", "1:46:11", "1:34:25",
                              "1:37:47", "1:40:01", "1:47:12", "1:42:45"] and
      result["fmSecBadges"] == ["마카오 1차", "서울 14:00", "서울 19:00", "방콕 1차", "홍콩 1일차",
                                "홍콩 2일차", "마카오 앵콜", "방콕 앵콜", "호치민"],
      (result["fmSecDates"], result["fmSecDurs"], result["fmSecBadges"]))
check("첫 칸을 누르면 아카이브 안에서 유튜브 임베드가 열림 (GpoT7VPcZ3U)",
      result["fmLbOpen"] is True and "youtube.com/embed/GpoT7VPcZ3U" in (result["fmLbVid"] or ""),
      (result["fmLbOpen"], result["fmLbVid"]))
check("크게 보기에 ‘유튜브에서 보기’ 원문 링크가 함께 있음",
      "유튜브에서 보기" in (result["fmLbLinks"] or "") and
      "youtube.com/watch?v=GpoT7VPcZ3U" in (result["fmLbLinks"] or ""),
      result["fmLbLinks"])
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
check("탭 선택 상태", result["tabSel"] == "gallery:true,route:false,profile:false", result["tabSel"])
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
print("[10b] 🕒 타임라인")
ring_n = len([st for st in RST if st["type"] in ("팬미팅", "패션위크", "전시") and not st.get("upcoming")])
up_n = len([st for st in RST if st.get("upcoming")])
thumb_n = len([st for st in RST if (st.get("thumb") or "").strip()])
dup_n = sum(ROUTE_COUNTS.values()) - len(ROUTE_SEEN)
check("타임라인 탭 선택·전체보기 탭 해제",
      result["routeTabSel"] == "true" and result["routeGallerySel"] == "false",
      "%s / %s" % (result["routeTabSel"], result["routeGallerySel"]))
check("화면 표시가 타임라인으로 바뀜 (body data-view)", result["routeBodyView"] == "route", result["routeBodyView"])
check("정거장 38개", result["routeStops"] == 38 and len(result["routeNos"]) == 38, result["routeStops"])
# 정거장 번호는 화면에 찍지 않는 내부 값 — 화면 순서는 날짜(최신 먼저)와 같아야 한다 (12-17 영통 정거장 뒤에 붙음)
EXP_ROUTE_ORDER = [st["n"] for per in reversed(ROUTE["periods"])
                   for st in sorted(per["stations"], key=lambda s: (s["date"], s["n"]), reverse=True)]
check("정거장이 최신 날짜부터 위에서부터 (12-17 영통 포함)",
      result["routeOrder"] == EXP_ROUTE_ORDER, result["routeOrder"][:5])
check("기간 4구역", result["routePeriods"] == 4, result["routePeriods"])
check("정거장별 기록 수 = archive.json 규칙 매칭",
      result["routeCounts"] == ROUTE_COUNTS,
      "%s vs %s" % (sorted(result["routeCounts"].items())[:3], sorted(ROUTE_COUNTS.items())[:3]))
check("기록 %d건이 정거장에 붙음 (겹친 기록 %d건)" % (len(ROUTE_SEEN), dup_n), len(ROUTE_SEEN) > 150)
check("기록 있는 정거장 %d개 · 기록 없는 정거장 %d개" %
      (len([n for n in ROUTE_COUNTS.values() if n]), len([n for n in ROUTE_COUNTS.values() if not n])),
      len([n for n in ROUTE_COUNTS.values() if not n]) == 1,
      sorted([k for k, v in ROUTE_COUNTS.items() if not v]))
check("대표 사진 %d개 · 빈 자리 %d개" % (thumb_n, 38 - thumb_n),
      result["routeShotImgs"] == thumb_n and result["routeBlank"] == 38 - thumb_n and result["routeShots"] == 38,
      "%s/%s/%s" % (result["routeShotImgs"], result["routeBlank"], result["routeShots"]))
check("예정 정거장 %d개는 연보라 빈 원" % up_n,
      result["routeUpcoming"] == up_n and result["routeUpDots"] == up_n,
      "%s/%s" % (result["routeUpcoming"], result["routeUpDots"]))
check("팬미팅·패션위크 %d개는 이중 원" % ring_n, result["routeRing"] == ring_n, result["routeRing"])
check("정거장마다 둘째 줄 품목이 있음", all(st["item"] in result["routeItems"] for st in RST))
check("정보줄 = 38개 정거장 · 연결 기록 수",
      "38</b>개 정거장" in result["routeInfo"] and str(len(ROUTE_SEEN)) in result["routeInfo"], result["routeInfo"])
check("타임라인엔 달력 숨김", result["routeCalHidden"] is True)
check("타임라인에 undefined·NaN 없음", result["routeBadHtml"] is False)
check("맨 아래 규칙 안내문", (ROUTE.get("ruleNote") or "")[:18] in result["routeHtml"], (ROUTE.get("ruleNote") or "")[:18])
check("정거장 열기 — 제목·머리글·그 정거장 기록만",
      result["routeStationTitle"] == STATION["name"] and result["routeStationHead"] == 1 and
      result["routeStationList"] == 0, result["routeStationTitle"])
exp_station_shots = sum(len(tl(e)) for e in STATION_ROWS)
exp_station_cards = exp_station_shots + len([e for e in STATION_ROWS if not tl(e)])
check("정거장 안 사진·영상 %d장이 카드 %d장으로 펼쳐짐" % (exp_station_shots, exp_station_cards),
      result["routeStationTiles"] == exp_station_cards and result["routeStationShotBtns"] == exp_station_shots,
      "%s / %s" % (result["routeStationTiles"], result["routeStationShotBtns"]))
check("정거장 안에 묶음 타일(1/N)·멀티 배지 없음",
      result["routeStationBundles"] == 0 and result["routeStationMulti"] == 0,
      "%s / %s" % (result["routeStationBundles"], result["routeStationMulti"]))
check("정거장 사진 = 그 정거장 기록의 사진 전부",
      set(result["routeStationSrcs"]) == {src for e in STATION_ROWS for src in tl(e)},
      len(result["routeStationSrcs"]))
check("정거장 머리 날짜·품목 요약", STATION["item"] in result["routeStationMeta"] and
      STATION["date"].replace("-", ".") in result["routeStationMeta"], result["routeStationMeta"])

# 매체별 세로 섹션 + 가로 슬라이드
exp_titles = [media_title(g) for g in STATION_GROUPS]
exp_counts = [g["cards"] for g in STATION_GROUPS]
check("매체 %d곳이 세로 섹션으로 나뉨" % len(STATION_GROUPS),
      result["routeStationSections"] == len(STATION_GROUPS) and
      result["routeStationRails"] == len(STATION_GROUPS) and
      result["routeStationScroll"] == len(STATION_GROUPS),
      "%s / %s" % (result["routeStationSections"], result["routeStationRails"]))
check("섹션 머리 = 매체 이름·장수, 순서는 플랫폼 순서 → 많은 순",
      [g[0] for g in result["routeStationGroups"]] == exp_titles,
      [g[0] for g in result["routeStationGroups"]])
check("섹션마다 카드 수가 머리에 적힌 수와 같음",
      [g[1] for g in result["routeStationGroups"]] == exp_counts, [g[1] for g in result["routeStationGroups"]])
check("플랫폼 배지가 매체 섹션마다 하나", result["routeStationPills"] == len(STATION_GROUPS),
      result["routeStationPills"])
exp_section_shots = [len([s for e in g["rows"] for s in tl(e)]) for g in STATION_GROUPS]
_sec_diff = [(i, media_title(g), sorted(result["routeStationSectionSrcs"][i]),
              sorted({src for e in g["rows"] for src in tl(e)}))
             for i, g in enumerate(STATION_GROUPS)
             if set(result["routeStationSectionSrcs"][i]) != {src for e in g["rows"] for src in tl(e)}]
check("섹션 안 카드 = 그 매체 사진만 (가로 줄 순서대로)",
      result["routeStationSectionShots"] == exp_section_shots and not _sec_diff,
      "%s | %s" % (result["routeStationSectionShots"], _sec_diff[:1]))
check("매체 헤더에 플랫폼 이름·매체명·'사진 N장'이 함께 적힘",
      all(PLABEL[g["p"]] in result["routeStationHeadText"][i] and "사진 " in result["routeStationHeadText"][i]
          for i, g in enumerate(STATION_GROUPS) if g["photos"]),
      result["routeStationHeadText"][:2])
check("영상은 '영상 N편'으로 셈", all(("영상 %d편" % g["videos"]) in result["routeStationHeadText"][i]
      for i, g in enumerate(STATION_GROUPS) if g["videos"]), result["routeStationHeadText"])
check("사진 없이 링크만 있는 매체는 '기록 N건'으로 셈",
      all(("기록 %d건" % len(g["rows"])) in result["routeStationHeadText"][i]
          for i, g in enumerate(STATION_GROUPS) if not g["photos"] and not g["videos"]),
      result["routeStationHeadText"][-1])
check("정거장 머리에 매체 수·사진 수·영상 수",
      ("매체 %d곳" % len(STATION_GROUPS)) in result["routeStationMeta"] and
      ("사진 %d장" % sum(g["photos"] for g in STATION_GROUPS)) in result["routeStationMeta"],
      result["routeStationMeta"])
check("카드 순서 = 섹션 순서 (0부터 빈틈없이)",
      result["routeStationShotSeq"] == list(range(exp_station_shots)), result["routeStationShotSeq"][:6])
check("정거장 카드를 넘기면 정거장 전체(%d장)를 이어서 봄" % exp_station_shots,
      result["routeLbPos"] == "1 / %d" % exp_station_shots, result["routeLbPos"])
check("정거장을 열면 히스토리 한 칸", result["routeStationNav"] == 1, result["routeStationNav"])
check("정거장 첫 카드 → 크게 보기(그 기록, 영상 칸이면 재생)",
      result["routePostOpen"] is True and result["routePostNav"] == 2 and
      result["routeLbEntry"] in {e["id"] for e in STATION_ROWS},
      "%s / %s" % (result["routeLbEntry"], result["routeLbImg"]))
check("정거장 사진 카드 → 그 사진 크게 보기",
      result["routePhotoImg"].startswith("assets/") and result["routePhotoEntry"] in {e["id"] for e in STATION_ROWS},
      "%s / %s" % (result["routePhotoEntry"], result["routePhotoImg"]))
check("뒤로가기 → 크게 보기만 닫히고 정거장 유지",
      result["routePostClosed"] is True and result["routePostBackKeepsStation"] is True and
      result["routePostBackNav"] == 1, "%s/%s" % (result["routePostClosed"], result["routePostBackNav"]))
check("뒤로가기 한 번 더 → 타임라인 목록",
      result["routeBackToList"] == 38 and result["routeBackNav"] == 0,
      "%s/%s" % (result["routeBackToList"], result["routeBackNav"]))
check("기록 없는 정거장 — 안내 문구", result["routeEmptyShown"] == 1 and result["routeEmptyTiles"] == 0,
      "%s/%s" % (result["routeEmptyShown"], result["routeEmptyTiles"]))

print()
print("[10f-2] 타임라인 1번 『검사실의 제안』 — STUDIO OAK 유튜브 4박스 19편")
check("1번 정거장이 열림 (머리글 하나)", result["oakStOpen"] is True, result["oakStMeta"])
OAK_SEC = {g[0].split(" · ", 1)[1]: g[1] for g in result["oakStGroups"] if "STUDIO OAK" in g[0]}
check("STUDIO OAK 4줄이 각각 따로 (인사·대본리딩·코멘터리·비하인드·채널 콘텐츠)",
      OAK_SEC == {"STUDIO OAK · 인사·대본리딩": 4, "STUDIO OAK · 코멘터리": 5, "STUDIO OAK · 비하인드": 5,
                  "STUDIO OAK · 채널 콘텐츠": 5},
      result["oakStGroups"])
check("줄마다 카드 수 = 4·5·5·5 (합 19장)", sum(OAK_SEC.values()) == 19, sum(OAK_SEC.values()))
check("STUDIO OAK 줄 카드 19장이 전부 썸네일로 그려짐", result["oakStCards"] == 19, result["oakStCards"])
check("영상 카드에 재생 표시가 붙음", result["oakStVideoBtns"] >= 19, result["oakStVideoBtns"])
check("STUDIO OAK 줄 화면에 undefined 없음", result["oakStBadHtml"] is False)
check("끝나고 정거장 화면 유지 (기록 없는 36번으로 복귀)", result["oakStBack"] == 1 and result["oakRestore"] == 1,
      (result["oakStBack"], result["oakRestore"]))
check("영상 카드를 누르면 유튜브 임베드가 그 자리에서 열림",
      result["oakLbOpen"] is True and "youtube.com/embed/" in (result["oakLbFrame"] or ""),
      (result["oakLbOpen"], (result["oakLbFrame"] or "")[:100]))
check("크게 보기 카드마다 제목·유튜브 원문 링크",
      result["oakLbTitle"].strip() != "" and "유튜브 원문" in result["oakLbLinks"] and
      "youtube.com/" in result["oakLbLinks"],
      (result["oakLbTitle"], result["oakLbLinks"][:120]))
check("크게 보기는 그 카드의 작성일·차례(1/5)와 카드 설명을 보여 줌",
      result["oakLbCap"].startswith("2026.06.27") and "영상 1/5" in result["oakLbCap"] and
      "STUDIO OAK" in result["oakLbSum"],
      (result["oakLbCap"], result["oakLbSum"][:60]))
check("정거장을 연 채 탭을 옮기면 쌓아 둔 칸도 걷힘",
      result["routeTabSwitchNav"] == 0 and result["routeTabSwitchView"] is True,
      "%s/%s" % (result["routeTabSwitchNav"], result["routeTabSwitchView"]))

print()
print("[10f-3] 12.19 한국 정거장 — 플랫폼 대신 사진·영상·팬캠 셋으로 묶기 (2026-12-17)")
ST35 = [st for st in RST if st["n"] == 35][0]
ST35_ROWS = route_rows(ST35)


def _kind(e, i):
    return "video" if video_of_thumb(e, i) else "photo"


ST35_PHOTOS = [src for e in ST35_ROWS for i, src in enumerate(tl(e)) if _kind(e, i) == "photo"]
ST35_VIDEOS = [src for e in ST35_ROWS for i, src in enumerate(tl(e)) if _kind(e, i) == "video"]
ST35_VID_ORDER = [e["title"] for e in ST35_ROWS for i, src in enumerate(tl(e)) if _kind(e, i) == "video"]
check("35번 정거장이 열림", result["st35Open"] is True, result["st35Meta"])
check("섹션은 사진·영상 둘뿐 — 인스타·웨이보·애닉이엔티로 쪼개지 않음",
      result["st35Pills"] == ["사진", "영상"], result["st35Pills"])
check("사진 줄 = 사진 %d장" % len(ST35_PHOTOS),
      result["st35Sects"][:1] == [["사진", len(ST35_PHOTOS)]], result["st35Sects"])
check("영상 줄 = 영상 %d편 (11-27 예고 + D-5·D-4·D-3·D-2 인스타·웨이보)" % len(ST35_VIDEOS),
      result["st35Sects"][1:] == [["영상", len(ST35_VIDEOS)]], result["st35Sects"])
check("영상 줄 순서 = 날짜·시각 오름차순 (D-5 → D-4 → D-3 → D-2 인스타 → D-2 웨이보)",
      [c[1] for c in result["st35Cards"]][1:] == [[t + " 영상 재생" for t in ST35_VID_ORDER]],
      [c[1] for c in result["st35Cards"]])
_vid_titles = [c[1] for c in result["st35Cards"]][-1] if len(result["st35Cards"]) > 1 else []
_pos = {}
for _i, _t in enumerate(_vid_titles):
    for _k in ("D-5", "D-4", "D-3", "D-2"):
        if _k in _t and _k not in _pos:
            _pos[_k] = _i
check("카운트다운은 D-5 → D-4 → D-3 → D-2 차례",
      list(_pos) == ["D-5", "D-4", "D-3", "D-2"] and list(_pos.values()) == sorted(_pos.values()),
      _pos)
check("사진 줄은 사진만 (영상 포스터가 섞이지 않음)",
      [c[1] for c in result["st35Cards"]][0] and
      not any("영상 재생" in t for t in ([c[1] for c in result["st35Cards"]][0])),
      [c[1] for c in result["st35Cards"]][0])
check("팬캠 줄은 아직 없으면 만들지 않음 (빈 줄 금지)", "팬캠" not in result["st35Pills"],
      result["st35Pills"])
check("정거장 안 사진 = 그 정거장 사진 전부 (플랫폼 상관없이 한 번씩)",
      set(result["st35Pics"]) == set(ST35_PHOTOS) | set(ST35_VIDEOS),
      sorted(set(result["st35Pics"]) ^ (set(ST35_PHOTOS) | set(ST35_VIDEOS)))[:3])
check("정거장 머리에 사진·영상 장수 (매체 수는 안 적음)",
      ("사진 %d장" % len(ST35_PHOTOS)) in result["st35Meta"] and
      ("영상 %d편" % len(ST35_VIDEOS)) in result["st35Meta"] and
      "매체" not in result["st35Meta"], result["st35Meta"])
check("정거장 35 화면에 undefined 없음", result["st35Bad"] is False)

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
print("[13b] 🃏 포카·스캔본 탭 (2026-12-10)")
check("포카 칩 있음 · 기록 1건", ("포카·스캔본" in result["pocaChipText"]) and ("<span class=\"n\">1</span>" in result["pocaChipText"]),
      result["pocaChipText"])
check("포카 탭 누르면 열림", result["pocaPressed"] is True)
check("포카 카드 %d장" % sum(len(e.get("thumbs") or []) for e in POCA),
      result["pocaTiles"] == sum(len(e.get("thumbs") or []) for e in POCA), result["pocaTiles"])
check("포카 사진 = assets/poca 6장", result["pocaImgs"] == 6 and result["pocaBadShots"] == 0,
      "%s/%s" % (result["pocaImgs"], result["pocaBadShots"]))
check("카드 번호 01~06", result["pocaNums"] == 6, result["pocaNums"])
check("Drive 원본 폴더 링크 2곳 (윤식·시우)", result["pocaDriveLinks"] == 2, result["pocaDriveLinks"])
check("포카 구역 머리글", result["pocaHero"] is True)
check("포카 정보줄", "건" in result["pocaInfo"], result["pocaInfo"])
check("포카 undefined 없음", not result["pocaBadHtml"])
check("포카 카드 → 전체화면 뷰어", result.get("pocaLbOpen") is True and result.get("pocaLbImg", "").startswith("assets/poca/"),
      "%s/%s" % (result.get("pocaLbOpen"), result.get("pocaLbImg")))
check("포카 뷰어 상세 = 그 기록", result.get("pocaLbEntry") == POCA[0]["id"], result.get("pocaLbEntry"))
check("전체보기에는 포카 스캔본이 섞이지 않음", result["pocaInFeed"] is False)
check("포카 탭 뒤 전체보기 복귀", result["afterPocaTiles"] == len(FEED), result["afterPocaTiles"])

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
print("[16] 휴대폰 뒤로가기(popstate)로 상세·라이트박스 닫기")
check("처음엔 쌓인 히스토리 없음", result["navBase"] == 0, result["navBase"])
check("상세를 열면 히스토리 한 칸", result["navPostDepth"] == 1, result["navPostDepth"])
check("뒤로가기 → 상세 닫힘", result["navBackClosesPost"] is True)
check("상세 → 라이트박스 = 두 칸", result["navNestedDepth"] == 2 and result["navNestedLb"] is True,
      "%s / %s" % (result["navNestedDepth"], result["navNestedLb"]))
check("뒤로가기 1번 — 라이트박스만 닫힘", result["navBack1LbClosed"] is True and result["navBack1PostStays"] is True)
check("뒤로가기 한 번 더 → 상세 닫힘", result["navBack2PostClosed"] is True and result["navBack2Base"] is True)
check("X 로 라이트박스 닫으면 칸도 하나 줄어듦", result["navXDepth"] == 1 and result["navXKeepsPost"] is True,
      result["navXDepth"])
check("히스토리 안 꼬임 — 뒤로가기 1번에 상세가 닫힘",
      result["navAfterXClosesPost"] is True)
check("라이트박스 사진 넘기기는 칸을 더 쌓지 않음", result["navStepDepth"] == 2, result["navStepDepth"])
check("넘긴 뒤에도 뒤로가기 순서는 라이트박스 → 상세",
      result["navStepClosesLb"] is True and result["navStepClosesPost"] is True)
check("메모 시트까지 열면 두 칸", result["navMemoDepth"] == 2 and result["navMemoOpen"] is True,
      result["navMemoDepth"])
check("뒤로가기 → 메모만 닫힘, 상세는 남음",
      result["navMemoBackClosesMemo"] is True and result["navMemoBackKeepsPost"] is True)
check("뒤로가기 한 번 더 → 상세 닫힘", result["navMemoBackClosesPost"] is True)
check("상세 배경 클릭으로 닫혀도 칸이 걷힌다", result["navBackdropClosesPost"] is True)
check("라이트박스 배경 클릭 — 라이트박스만 닫히고 한 칸 남음",
      result["navLbBackdropClosesLb"] is True and result["navLbBackdropDepth"] == 1,
      result["navLbBackdropDepth"])
check("그 뒤 뒤로가기 → 상세 닫힘", result["navLbBackdropThenBack"] is True)
check("다 닫은 뒤 뒤로가기는 화면을 건드리지 않음", result["navIdleSafe"] is True)
check("상태가 지워진 칸으로 돌아와도(iframe 내비게이션) 뒤로가기 한 번 = 창 하나만",
      result["navNullClosesOne"] is True, result["navNullClosesOne"])
check("그때 히스토리 칸을 남은 창 수로 보정", result["navNullRepaired"] is True, result["navNullRepaired"])
check("보정 뒤 뒤로가기 → 남은 상세가 닫힘", result["navNullThenPost"] is True)
check("그 다음 뒤로가기는 화면을 건드리지 않음", result["navNullIdle"] is True)
check("정거장 영상 카드 → 영상 열림(iframe 새로 만듦)",
      result["stVidOpen"] is True and result["stVidFrame"] != "",
      (result["stVidShot"], result["stVidFrame"][:60]))
check("뒤로가기 1번 → 영상만 닫히고 정거장 유지",
      result["stVidBack1"] is True and result["stVidBack1Frame"] == "",
      (result["stVidBack1"], result["stVidBack1Frame"][:40]))
check("뒤로가기 2번 → 정거장 닫히고 타임라인 복귀", result["stVidBack2"] is True)
check("정거장·영상 히스토리 칸이 원래대로", result["stVidNavClean"] is True)

print()
print("[18] 🎙 인터뷰 게시판 — 목록은 매체 이름, 누르면 Q&A 본문")
IV = DATA.get("interviews") or []
IV_QA = sum(len(i.get("qa") or []) for i in IV)
IV_VIDEO = [i for i in IV if i.get("type") == "video"]
IV_WRITTEN = [i for i in IV if i.get("type") != "video"]
check("interviews %d편 (서면 %d · 영상 %d) · Q&A %d개 — 12-13 영상 인터뷰 2편 추가" %
      (len(IV), len(IV_WRITTEN), len(IV_VIDEO), IV_QA),
      len(IV) == 5 and len(IV_VIDEO) == 2 and len(IV_WRITTEN) == 3 and IV_QA == 30, (len(IV), IV_QA))
check("영상 인터뷰 = SOHU KOREA·차오룸 — 기록 entryId·유튜브 원문·썸네일이 짝을 이룸",
      {i["id"] for i in IV_VIDEO} == {"iv-2026-08-19-sohu-korea", "iv-2026-09-07-chaoroom"} and
      all(i.get("entryId") in {e["id"] for e in ALL} and "youtube.com" in i["videoUrl"] and
          i["thumb"].startswith("assets/youtube/") for i in IV_VIDEO),
      [(i["id"], i.get("entryId")) for i in IV_VIDEO])
check("서면 인터뷰는 type=written · Q&A 가 비어 있지 않음",
      all(i.get("type") == "written" and i.get("qa") for i in IV_WRITTEN),
      [i["id"] for i in IV_WRITTEN])
check("데이즈드 인터뷰 = 2026-12-09 · 16문 16답 · 지면 스캔",
      any(i["id"] == "iv-2026-12-09-dazed-movie-edition" and i["date"] == "2026-12-09" and
          len(i["qa"]) == 16 and any("interview/" in p for p in (i.get("photos") or [])) for i in IV),
      [i["id"] for i in IV])
check("인터뷰 탭은 게시판 목록 (ivlist · 줄 %d개)" % len(IV),
      result["ivBoard"] is True and result["ivRows"] == len(IV), (result["ivBoard"], result["ivRows"]))
check("목록 제목 = 매체 이름 (%s)" % IV[0]["outlet"], result["ivTitle"] == IV[0]["outlet"], result["ivTitle"])
check("줄마다 날짜 · 서면은 Q&A 수, 영상은 ▶ 영상 표시",
      result["ivDates"] == len(IV) and result["ivQn"] == len(IV_WRITTEN),
      (result["ivDates"], result["ivQn"], len(IV_WRITTEN)))
check("인터뷰 칩이 선택 표시", result["ivChipPressed"] is True)
check("정보줄 = 편수·영상·서면·질문 수", ("<b>%d</b>편 인터뷰" % len(IV)) in result["ivInfo"] and
      ("영상 <b>%d</b>" % len(IV_VIDEO)) in result["ivInfo"] and
      ("질문 <b>%d</b>개" % IV_QA) in result["ivInfo"], result["ivInfo"])
check("제목(매체)을 누르면 본문이 열림", result["ivOpenShown"] is True)
check("본문 헤더 = 매체·호수", IV[0]["outlet"] in result["ivMediaHead"], result["ivMediaHead"])
check("Q %d개가 질문 표시로 나뉨" % len(IV[0]["qa"]), result["ivQmarks"] == len(IV[0]["qa"]),
      (result["ivQmarks"], len(IV[0]["qa"])))
check("답변은 단락으로 나뉨 (단락 %d개)" % result["ivParas"], result["ivParas"] >= len(IV[0]["qa"]),
      result["ivParas"])
check("본문에 원문 링크", result["ivLink"].startswith("https://"), result["ivLink"])
check("본문에 undefined/NaN 없음", result["ivBad"] is False)
check("닫기 → 목록으로", result["ivClosed"] is True)

print()
print("[19] 사진 칸의 무관한 영상 링크 제거 — 모든 글")
check("묶음(%s) 사진 칸 라이트박스가 열림" % mix_post["id"], result.get("mixLbOpen") is True)
check("사진 칸에 '▶ 영상 보기' 버튼 없음", result.get("mixLbPhotoPlay") == 0, result.get("mixLbPhotoPlay"))
check("사진 칸 링크에 영상·.mp4 없음",
      result.get("mixLbPhotoVideoWord") is False and result.get("mixLbPhotoMp4") is False,
      result.get("mixLbPhotoLinks"))
check("사진 칸에는 사진·원문 링크는 남음", result.get("mixLbPhotoKeepsPhoto") is True,
      result.get("mixLbPhotoLinks"))
check("사진 칸은 사진으로 열림 (영상 프레임 없음)",
      result.get("mixLbPhotoFrame") == "" and str(result.get("mixLbPhotoImg") or "").startswith("assets/"),
      (result.get("mixLbPhotoImg"), result.get("mixLbPhotoFrame")))
check("사진 칸 정보줄은 사진으로 표기",
      "사진" in str(result.get("mixLbPhotoMeta") or "") and "· 영상" not in str(result.get("mixLbPhotoMeta") or ""),
      result.get("mixLbPhotoMeta"))
check("라이트박스 닫으면 상세로 돌아옴", result.get("mixLbClosed") is True and result.get("mixPostStillOpen") is True)
check("상세까지 닫힘", result.get("mixPostClosed") is True)
check("같은 묶음의 영상 칸은 재생 버튼 유지", result.get("mixVidPostPlay") is True)
check("영상 칸 라이트박스에 영상 링크·재생 유지",
      result.get("mixVidLbPlay") >= 1 and "영상" in str(result.get("mixVidLbLinks") or ""),
      (result.get("mixVidLbPlay"), str(result.get("mixVidLbLinks") or "")[:120]))
check("순수 영상 게시물(%s)도 재생 버튼 유지" % vid_post["id"],
      result.get("vidPostPlay") is True and result.get("vidLbPlay") >= 1,
      (result.get("vidPostPlay"), result.get("vidLbPlay")))
check("테스트 끝 상태 = 모든 창 닫힘", result.get("endPostClosed") is True)

print()
print("[20] 게시글마다 본체 영상 한 편 — 연관 영상 붙이지 않음 (2026-12-09)")
BY_ID = {e["id"]: e for e in ALL}
multi_vid = [e["id"] for e in ALL if len(set(yt_ids(e))) > 1]
check("유튜브 영상이 2편 이상 달린 게시글 0건", multi_vid == [], multi_vid[:6])
check("쇼츠 링크가 다른 영상 글에 붙어 있지 않음",
      not any("/shorts/" in str(l.get("url") or "") for e in ALL if len(yt_ids(e)) > 1
              for l in e.get("links") or []))
b03 = BY_ID.get("2026-09-03-youtube")
check("09-03 = 방콕·상하이 브이로그 1편만 (쇼츠 3편 없음)",
      b03 is not None and len(b03["links"]) == 1 and yt_ids(b03) == ["ShX6ubwflwE"] and len(tl(b03)) == 1,
      b03 and (yt_ids(b03), len(tl(b03))))
b12 = BY_ID.get("2026-09-12-youtube")
check("09-12 = 홍콩 브이로그 1편만 (쇼츠 4편 없음)",
      b12 is not None and len(b12["links"]) == 1 and yt_ids(b12) == ["IAty5-22xRE"] and len(tl(b12)) == 1,
      b12 and (yt_ids(b12), len(tl(b12))))
b20 = BY_ID.get("2026-10-20-youtube")
check("10-20 = 나일론 파리 브이로그 본편만",
      b20 is not None and len(b20["links"]) == 1 and yt_ids(b20) == ["9By6vy8JmoU"],
      b20 and yt_ids(b20))
sc = BY_ID.get("2026-10-20-youtube-shorts")
check("10-20 쇼츠는 따로 선 기록 (비하인드 아님 · 쇼츠 1편)",
      sc is not None and not sc.get("behind") and yt_ids(sc) == ["Zgt9tC6trDY"]
      and sc["date"] == "2026-10-20" and len(tl(sc)) == 1,
      sc and (sc.get("behind"), yt_ids(sc)))
check("본체 영상이 지워진 기록 없음 (영상 글은 링크 1개 이상)",
      all(len(e["links"]) >= 1 for e in ALL))

print()
print("[21] 📢 행사 탭 — 같은 주제·같은 날짜는 1박스로 (2026-12-12)")
MERGED = [e for e in plat_list(ALL, "promo") if e.get("merged")]
URB = [e for e in MERGED if e["id"] == "2026-12-09-urban-sofistication-holiday"]
check("행사 탭에 합친 박스 %d개 — 12.09 어반 · 11.01 프라이웰 닝보 · 11.14 리켄 살롱" % len(MERGED),
      sorted(e["id"] for e in MERGED) == sorted(["2026-12-09-urban-sofistication-holiday",
                                                 "2026-11-01-freiol-ningbo-event",
                                                 "2026-11-14-leecn-perfume-salon"]), [e["id"] for e in MERGED])
if URB:
    u = URB[0]
    th = tl(u)
    check("합친 박스 카드 11장 = 원본 10건의 영상 11편 (EMOZ 2 · HIPHYE 1 · 할시온 2 · HAOKOREAMAG 3 · C-Oli 2 · 캐치업 1)",
          len(th) == 11 and
          u["thumbMedia"].count("HAOKOREAMAGㅣ好脉") == 3 and u["thumbMedia"].count("C-Oli") == 2 and
          u["thumbMedia"].count("EMOZ MAG") == 2 and u["thumbMedia"].count("Halcyon Magazine 할시온 매거진") == 2,
          u["thumbMedia"])
    ok_len = (len(u.get("thumbMedia") or []) == len(th) == len(u.get("thumbTitles") or [])
              == len(u.get("shotLinks") or []))
    ok_file = all((ROOT / t).is_file() for t in th)
    ok_links = all(len(g) and all(l.get("label") and str(l.get("url", "")).startswith("http") for l in g)
                   for g in u.get("shotLinks") or [])
    ok_vid = all(vd.get("thumb") in th and vd.get("embed") for vd in u.get("videos") or [])
    check("합친 박스는 카드마다 매체·제목·원문 링크·재생 영상이 있고 썸네일 파일도 있음",
          ok_len and ok_file and ok_links and ok_vid, (ok_len, ok_file, ok_links, ok_vid))
    check("합친 박스는 윤식 아카이브 규칙대로 summary 없이 caption 빈 문자열",
          "summary" not in u and u.get("caption") == "",
          (u.get("summary") is not None, u.get("caption")))
    check("합친 박스 머리 = [행사] 12.09 · 어반 소피스티케이션 홀리데이 행사 — 매체 현장 영상 모음 · 영상 11편 · 옆으로 →",
          "어반 소피스티케이션 홀리데이 행사 — 매체 현장 영상 모음" in result["plat"]["promo"]["html"] and
          result["plat"]["promo"]["html"].count("영상 11편 · 옆으로 →") >= 1,
          result["plat"]["promo"]["html"].count("영상 11편 · 옆으로 →"))
    URB_ST = [st for st in RST if "어반" in st["name"]]
    if URB_ST:
        GROUPS = media_groups(route_rows(URB_ST[0]))
        check("타임라인 어반 정거장은 매체별 %d줄 (합친 박스도 매체별로 나뉜다)" % len(GROUPS),
              len(GROUPS) >= 6 and
              {g["name"] for g in GROUPS} >= {"EMOZ MAG", "HIPHYE", "C-Oli", "캐치업 (CATCHUP)"},
              [g["name"] for g in GROUPS])

print("[22] 🗑️ 숨기기 — 내 폰에서만 즉시 감추고 목록 복사·되돌리기 (2026-12-12)")
_s1 = json.loads(result["hideStore1"] or "[]")
check("숨기기 전 팬캠 탭에 그 사진이 보임", result["hideStartHasAsset"] is True)
check("상세에서 숨기면 상세가 닫히고 그 사진이 목록에서 즉시 사라짐",
      result["hidePostOpen"] is True and result["hidePostClosed"] is True and
      result["hideAssetGone"] is True and
      result["hideAssetCountAfter"] == result["hideStartShots"] - 1,
      (result["hidePostOpen"], result["hidePostClosed"], result["hideAssetGone"],
       result["hideAssetCountAfter"], result["hideStartShots"]))
check("‘숨긴 1건’ 배지 + localStorage 에 entryId·asset·title·date 로 저장",
      result["hideBarShown"] is True and result["hideCount1"] == "숨긴 1건" and
      len(_s1) == 1 and _s1[0].get("entryId") == HIDE["id"] and
      _s1[0].get("asset") == HIDE_ASSET and _s1[0].get("date") == HIDE["date"] and
      _s1[0].get("title"), (_s1, result["hideCount1"]))
check("목록 복사 = ‘%s’ 머리 + [날짜] entryId / 사진경로" % HIDE_HEAD.rstrip(":"),
      result["hideCopyBox"] is True and
      result["hideCopyText"].startswith(HIDE_HEAD) and
      ("- [%s] %s / %s" % (HIDE["date"], HIDE["id"], HIDE_ASSET)) in result["hideCopyText"],
      result["hideCopyText"][:120])
check("되돌리기 = 저장소를 비우고 사진·배지를 원래대로",
      result["hideBarHiddenAgain"] is True and result["hideStoreEmpty"] == "[]" and
      result["hideRestored"] is True and
      result["hideRestoredCount"] == result["hideStartShots"],
      (result["hideStoreEmpty"], result["hideRestoredCount"], result["hideStartShots"]))
_s2 = json.loads(result["hideStoreAll"] or "[]")
check("사진을 다 숨기면 게시물 카드도 사라짐 (숨긴 %d건 · 마지막은 게시물 전체)" % HIDE_COUNT,
      result["hideCardGone"] is True and result["hideCountAll"] == ("숨긴 %d건" % HIDE_COUNT) and
      len(_s2) == HIDE_COUNT and _s2[-1].get("asset") == "*" and
      sum(1 for it in _s2 if it.get("asset") == "*") == 1,
      (result["hideCountAll"], len(_s2), _s2[-1:] if _s2 else None))
check("되돌리면 카드도 배지도 원래대로",
      result["hideCardBack"] is True and result["hideBadgeOff"] is True)


print()
print("[23] 📸 인스타 서브 탭 — 전체 · 게시글 · 릴스 (2026-12-13)")
check("서브 탭 줄은 인스타 탭에서만 보이고 다른 탭에서는 숨김",
      result["subBarShown"] is True and result["subHiddenElsewhere"] is True,
      (result["subBarShown"], result["subHiddenElsewhere"]))
check("버튼 세 개 — 전체 %d · 게시글 %d · 릴스 %d" % (len(IG), len(IG) - len(REELS), len(REELS)),
      ('>전체<span class="n">%d</span>' % len(IG)) in result["subHtml"] and
      ('>게시글<span class="n">%d</span>' % (len(IG) - len(REELS))) in result["subHtml"] and
      ('>릴스<span class="n">%d</span>' % len(REELS)) in result["subHtml"],
      result["subHtml"])
check("기본은 ‘전체’가 눌린 상태", result["subAllPressed"] is True)
check("전체 = 인스타 %d건 전부" % len(IG), result["subAllTiles"] == len(IG),
      "%s vs %s" % (result["subAllTiles"], len(IG)))
check("릴스 = %d건만 (릴스 %d/%d · 예: %s)" % (len(REELS), result["subReelReelCount"], len(REELS), REELS[0]["id"]),
      result["subReelTiles"] == len(REELS) and result["subReelReelCount"] == len(REELS) and
      result["subReelHasReel"] is True and
      ('data-subtab="reel" aria-pressed="true"') in result["subReelBar"],
      (result["subReelTiles"], result["subReelReelCount"]))
check("게시글 = 릴스 아닌 %d건 (릴스 섞이지 않음)" % (len(IG) - len(REELS)),
      result["subPostTiles"] == len(IG) - len(REELS) and result["subPostHasReel"] is False,
      (result["subPostTiles"], len(IG) - len(REELS)))
check("같은 버튼을 다시 누르면 전체로 돌아옴", result["subToggleBack"] is True)
check("서브 탭 화면에 undefined/NaN 없음", result["subPostBad"] is False)


print()
print("[24] 📕 샤오홍슈 서브 탭 — 전체 · 이미지 · 영상 (2026-12-13)")
check("샤오홍슈 탭에서도 서브 탭 줄이 보이고 다른 탭에서는 숨김",
      result["xsubShown"] is True and result["xsubHiddenElsewhere"] is True,
      (result["xsubShown"], result["xsubHiddenElsewhere"]))
check("인스타식 게시글·릴스 라벨이 아니라 이미지·영상 라벨",
      result["xsubHasInstaLabel"] is False, result["xsubHtml"])
check("버튼 세 개 — 전체 %d · 이미지 %d · 영상 %d" % (len(XHS), len(XHS_IMG), len(XHS_VID)),
      ('>전체<span class="n">%d</span>' % len(XHS)) in result["xsubHtml"] and
      ('>이미지<span class="n">%d</span>' % len(XHS_IMG)) in result["xsubHtml"] and
      ('>영상<span class="n">%d</span>' % len(XHS_VID)) in result["xsubHtml"],
      result["xsubHtml"])
check("기본은 ‘전체’가 눌린 상태", result["xsubAllPressed"] is True)
check("전체 = 샤오홍슈 %d건 전부" % len(XHS), result["xsubAllTiles"] == len(XHS),
      "%s vs %s" % (result["xsubAllTiles"], len(XHS)))
check("영상 = %d건만 (사진 글 %d건 섞이지 않음 · 예: %s)" % (len(XHS_VID), result["xsubVidMixed"], XHS_VID[0]["id"]),
      result["xsubVidTiles"] == len(XHS_VID) and result["xsubVidHasVideo"] is True and
      result["xsubVidMixed"] == 0 and
      ('data-subtab="video" aria-pressed="true"') in result["xsubVidBar"],
      (result["xsubVidTiles"], result["xsubVidMixed"]))
check("이미지 = 사진 글 %d건 (영상 글 없음)" % len(XHS_IMG),
      result["xsubImgTiles"] == len(XHS_IMG) and result["xsubImgHasVideo"] is False,
      (result["xsubImgTiles"], len(XHS_IMG)))
check("같은 버튼을 다시 누르면 전체로 돌아옴", result["xsubToggleBack"] is True)
check("샤오홍슈 영상 화면에 undefined/NaN 없음", result["xsubVidBad"] is False)

print()
print("[24b] 📕 샤오홍슈 제목 정비 · 애닉 10/19 영상 3편 · 9/26 분리 (2026-12-13)")
import re as _re
check("샤오홍슈 66건 제목에 ‘샤오홍슈 —’ 머리말 없음",
      all(not e["title"].startswith("샤오홍슈") for e in XHS) and
      all("샤오홍슈 —" not in e["title"] for e in XHS))
check("샤오홍슈 제목에 중복 날짜(M/D) 없음",
      all(not _re.search(r"\b\d{1,2}/\d{1,2}\b", e["title"]) for e in XHS),
      [e["title"] for e in XHS if _re.search(r"\b\d{1,2}/\d{1,2}\b", e["title"])])
_by = {e["id"]: e for e in ALL}
cover = _by["2026-10-19-anicent-nylon-cover"]
_drive = [v for v in cover.get("videos") or [] if "drive.google.com/file/d/" in (v.get("embed") or "")]
check("애닉 10/19 NYLON 커버 = 영상 3편 모두 드라이브 인라인 재생",
      cover["kind"] == "video" and len(cover.get("videos") or []) == 3 and len(_drive) == 3,
      (cover["kind"], len(cover.get("videos") or []), len(_drive)))
check("애닉 10/19 영상 썸네일이 카드 사진과 1:1로 이어짐",
      [v.get("thumb") for v in cover["videos"]] == cover["thumbs"], cover.get("thumbs"))
_0926 = [e for e in ALL if e["date"] == "2026-09-26" and e["platform"] == "anicent"]
_0924 = [e for e in ALL if e["date"] == "2026-09-24" and e["platform"] == "anicent"]
check("9/26 XCrossOver = 9/26(7장) · 9/24(5장) 두 게시물로 분리",
      len(_0924) == 1 and len(_0926) == 1 and
      len(_0926[0]["thumbs"]) == 7 and len(_0924[0]["thumbs"]) == 5 and
      "DdvIFOhkTdw" in _0926[0]["links"][0]["url"] and "DdvIHFVkQbP" in _0924[0]["links"][0]["url"] and
      not any(e.get("merged") for e in _0926 + _0924),
      ([e["id"] for e in _0926], [e["id"] for e in _0924]))

print()
print("[25] 🎙 인터뷰 탭 서브 탭 — 전체 · 영상 인터뷰 · 서면 인터뷰 (2026-12-13)")
check("인터뷰 탭에서만 서브 탭 줄이 보이고 다른 탭(브이로그)에서는 숨김",
      result["isubShown"] is True and result["isubHiddenElsewhere"] is True,
      (result["isubShown"], result["isubHiddenElsewhere"]))
check("버튼 세 개 — 전체 · 영상 인터뷰 · 서면 인터뷰 (인스타식 릴스 라벨 없음)",
      ('>전체<span class="n">%d</span>' % len(IV)) in result["isubHtml"] and
      ('>영상 인터뷰<span class="n">%d</span>' % len(IV_VIDEO)) in result["isubHtml"] and
      ('>서면 인터뷰<span class="n">%d</span>' % len(IV_WRITTEN)) in result["isubHtml"] and
      "릴스" not in result["isubHtml"], result["isubHtml"])
check("기본은 ‘전체’가 눌린 상태", result["isubAllPressed"] is True)
check("전체 = 인터뷰 %d편 전부 — 줄 %d개 · 종류 배지 %d개" % (len(IV), result["isubRows"], result["isubKindBadges"]),
      result["isubRows"] == len(IV) and result["isubKindBadges"] == len(IV),
      (result["isubRows"], result["isubKindBadges"]))
check("영상 줄에는 ▶ 영상, 서면 줄에는 Q&A 수",
      result["isubVidQnCount"] == len(IV_VIDEO) and result["isubQnCount"] == len(IV_WRITTEN),
      (result["isubVidQnCount"], result["isubQnCount"]))
check("영상 인터뷰 = %d편만 (서면 인터뷰 안 섮임)" % len(IV_VIDEO),
      result["isubVidRows"] == len(IV_VIDEO) and result["isubVidOnly"] is True and
      result["isubVidHasVideo"] is True and
      ('data-subtab="video" aria-pressed="true"') in result["isubVidBar"],
      (result["isubVidRows"], result["isubVidOnly"]))
check("영상 인터뷰 줄을 누르면 게시글 상세가 열림 (인터뷰 본문이 아니라 영상 재생)",
      result["isubVidPostOpen"] is True and result["isubVidIvHidden"] is True and
      result["isubVidPostImg"].startswith("assets/youtube/") and
      "youtube.com" in result["isubVidPostLinks"],
      (result["isubVidPostOpen"], result["isubVidPostImg"], result["isubVidIvHidden"]))
check("영상 상세를 닫으면 목록으로 돌아옴", result["isubVidPostClosed"] is True)
check("서면 인터뷰 = %d편만 (영상 안 섮임)" % len(IV_WRITTEN),
      result["isubWrRows"] == len(IV_WRITTEN) and result["isubWrOnly"] is True and
      result["isubWrHasWritten"] is True, (result["isubWrRows"], result["isubWrOnly"]))
check("서면 인터뷰 줄은 Q&A 본문이 열리고 닫힘",
      result["isubWrBodyOpen"] is True and result["isubWrBodyClosed"] is True,
      (result["isubWrBodyOpen"], result["isubWrBodyClosed"]))
IV_BY_ID_ = {i["id"]: i for i in (DATA.get("interviews") or [])}
IV_COVER = {
    "iv-2026-12-09-dazed-movie-edition": "assets/2026-11-26-dazed-cover-a.jpg",
    "iv-2026-10-19-nylon": "assets/mag/nylonA_01.jpg",
    "iv-2026-09-04-superelle": "assets/anicent/2026-08-23_DcaAuZ0D7nJ_01.jpg",
}
check("서면 인터뷰 3편 모두 표지 썸네일을 가짐 (12-13)",
      all(IV_BY_ID_.get(i, {}).get("thumb") == t for i, t in IV_COVER.items()) and
      all(i.get("thumb") for i in IV_WRITTEN),
      {i["id"]: i.get("thumb") for i in IV_WRITTEN})
check("표지 썸네일 = 그 잡지의 진짜 표지 파일 (파일 있음)",
      all((ROOT / t).exists() for t in IV_COVER.values()),
      [t for t in IV_COVER.values() if not (ROOT / t).exists()])
check("인터뷰 목록 썸네일 5개 = 영상 2 + 서면 3",
      len(result["ivThumbSrcs"]) == 5, result["ivThumbSrcs"])
check("서면 인터뷰 줄에도 영상과 같은 썸네일이 보임",
      sorted(result["isubWrThumbSrcs"]) == sorted(IV_COVER.values()),
      result["isubWrThumbSrcs"])
check("같은 버튼을 다시 누르면 전체로 돌아옴", result["isubToggleBack"] is True)
check("영상 인터뷰 화면에 undefined/NaN 없음", result["isubVidBad"] is False)

print()
print("[26] 🎬 브이로그 탭 제목 — 도시·무슨 브이로그인지 바로 보이게 (2026-12-13)")
BEHIND_BY_ID = {e["id"]: e for e in BEHIND}
check("브이로그 %d건 제목이 ‘유튜브 — M/D’ 같은 날짜만짜리 제목이 아님" % len(BEHIND),
      all(not _re.match(r"^유튜브\s*—?\s*\d{1,2}/\d{1,2}", e["title"]) for e in BEHIND),
      [e["title"] for e in BEHIND if _re.match(r"^유튜브\s*—?\s*\d{1,2}/\d{1,2}", e["title"])])
CITY_TITLES = {
    "2026-08-14-youtube": "마카오",
    "2026-09-03-youtube": "방콕",
    "2026-09-12-youtube": "홍콩",
    "2026-10-13-youtube": "상하이",
    "2026-10-20-youtube": "파리",
    "2026-11-04-youtube": "파리",
    "2026-11-08-youtube": "마카오",
    "2026-11-15-youtube": "방콕",
    "2026-11-16-youtube": "방콕",
    "2026-10-23-jungwoo-vlog-cannes": "칸",
}
_missing = [i for i, w in CITY_TITLES.items() if i not in BEHIND_BY_ID or w not in BEHIND_BY_ID[i]["title"]]
check("제목마다 도시·장소가 들어 있음 (10건)", not _missing,
      [(i, BEHIND_BY_ID.get(i, {}).get("title")) for i in _missing])
check("브이로그 제목에 ‘브이로그’ 또는 장소가 드러나는 말이 있음",
      all(("브이로그" in e["title"] or "V-Log" in e["title"] or "vlog" in e["title"].lower() or
           "등산" in e["title"] or "글램핑" in e["title"] or "칸" in e["title"]) for e in BEHIND),
      [e["title"] for e in BEHIND if "브이로그" not in e["title"]])
check("브이로그 제목은 서로 겹치지 않음", len({e["title"] for e in BEHIND}) == len(BEHIND),
      [e["title"] for e in BEHIND])
check("행사 탭에 남은 %d건은 행사·매체 게시물" % len(plat_list(ALL, "promo")),
      all(not e.get("behind") for e in plat_list(ALL, "promo")), [e["id"] for e in plat_list(ALL, "promo")])


print()
if fails:
    print("실패 %d건: %s" % (len(fails), fails))
    sys.exit(1)
print("QuickJS 로직 검증 전부 통과 — 기록 %d건 · 전체보기 %d개 묶음 · 사진 %d장 · 웨이보 %d · 잡지 %d · 팬미팅 %d · 팬캠 %d · 기사 %d · 전신샷 %d착장"
      % (len(ALL), len(FEED), sum(len(tl(e)) for e in FEED), len(plat_list(ALL, "weibo")),
         len(plat_list(ALL, "magazine")), len(plat_list(ALL, "fanmeeting")), len(FAN),
         len(PRESS), len(LOOKS)))
