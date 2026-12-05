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


def fail(msg):
    sys.exit("✗ " + msg)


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
    for p in data["platforms"]:
        for k in ("id", "label", "emoji"):
            if not p.get(k):
                fail("platforms 항목에 %s 없음: %r" % (k, p))
    if "shoot" not in pids:
        fail("platforms 에 shoot(🎬 촬영) 이 없습니다")

    ids = [e.get("id") for e in data["entries"]]
    if len(ids) != len(set(ids)):
        dup = sorted({i for i in ids if ids.count(i) > 1})
        fail("entries id 중복: %r" % dup)

    missing = []
    for e in data["entries"]:
        for k in ("id", "date", "platform", "title"):
            if not e.get(k):
                fail("entries 항목에 %s 없음: %r" % (k, e.get("id")))
        # 인스타 원문 캡션이 없는 게시물은 summary 가 빈 문자열일 수 있다 (키는 있어야 함)
        if "summary" not in e:
            fail("entries 항목에 summary 키 없음: %r" % e.get("id"))
        if not DATE.match(e["date"]):
            fail("날짜 형식 오류(%s): %r" % (e["id"], e["date"]))
        if e["platform"] not in pids:
            fail("알 수 없는 platform(%s): %s" % (e["id"], e["platform"]))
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
        for l in links:
            if not l.get("label"):
                fail("링크 label 없음(%s)" % e["id"])
            if not URL.match(str(l.get("url", ""))):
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

    p = data["profile"]
    photo = p.get("photo")
    if photo and photo.startswith("assets/") and not (ASSETS / photo.split("/", 1)[1]).exists():
        fail("프로필 사진이 없습니다: %s" % photo)

    for t in data.get("trips", []):
        for k in ("start", "end"):
            if not t.get(k) or not DATE.match(t[k]):
                fail("trips 날짜 오류: %r" % t)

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
    shoots = [e for e in data["entries"] if e["platform"] == "shoot"]
    shoot_days = [s for s in data["schedule"] if s.get("shoot") or s.get("tag") == "촬영"]
    print(
        "archive.json OK — 기록 %d건 · 사진 %d장 · 링크 %d개 · 일정 %d건(촬영 %d) · "
        "촬영 기록 %d건 · 기간 %s ~ %s"
        % (len(data["entries"]), thumbs, links, len(data["schedule"]), len(shoot_days),
           len(shoots), min(dates), max(dates))
    )


if __name__ == "__main__":
    main()
