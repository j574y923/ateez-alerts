#!/usr/bin/env python3
"""Watch the official ATEEZ RSS feed and push new keyword matches to an ntfy topic.

Run it on a schedule (GitHub Actions, cron, launchd). It remembers which posts it has
already sent in a small JSON file, so each post is pushed once. The first run only
records what is already in the feed (no flood of old posts); use --test to push the
newest match right away. Standard library only.

  python3 ateez_ntfy.py --topic ateez-xxxx              # normal run
  python3 ateez_ntfy.py --topic ateez-xxxx --test       # push the newest match now
  python3 ateez_ntfy.py --dry-run                       # just list matches
  NTFY_TOPIC=ateez-xxxx python3 ateez_ntfy.py           # topic from env
"""
import argparse, json, os, re, sys, urllib.request
import xml.etree.ElementTree as ET

FEED = "https://ateez.kqent.com/rss.xml"
NTFY = "https://ntfy.sh"
# Matching ignores case, spaces and hyphens ("presale" matches "Pre-Sale", "예약판매" matches "예약 판매").
KEYWORDS = ["presale", "선예매", "survey", "설문", "서베이", "preorder", "예약판매", "album", "앨범"]
UA = {"User-Agent": "Mozilla/5.0 (ateez-ntfy)"}


def norm(s):
    return re.sub(r"[\s\-_]+", "", (s or "").lower())


def fetch_items():
    xml = urllib.request.urlopen(urllib.request.Request(FEED, headers=UA), timeout=30).read()
    for it in ET.fromstring(xml).iter("item"):
        link = (it.findtext("link") or "").strip()
        yield {"id": (it.findtext("guid") or link).strip(), "title": (it.findtext("title") or "").strip(),
               "link": link, "desc": it.findtext("description") or "", "date": it.findtext("pubDate") or ""}


def matched(item, keywords):
    text = norm(item["title"] + " " + item["desc"])
    return [k for k in keywords if norm(k) in text]


def push(topic, item, hits):
    body = json.dumps({"topic": topic, "title": f"ATEEZ: {', '.join(hits)}", "message": item["title"],
                       "click": item["link"], "tags": ["bell"]}).encode()
    req = urllib.request.Request(NTFY, data=body, headers={**UA, "Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=30).read()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--topic", default=os.environ.get("NTFY_TOPIC"), help="ntfy topic (or env NTFY_TOPIC)")
    ap.add_argument("-k", "--keyword", action="append", help="override keywords (repeatable)")
    ap.add_argument("--state", default="seen.json", help="file that remembers sent posts")
    ap.add_argument("--dry-run", action="store_true", help="list matches, send nothing, save nothing")
    ap.add_argument("--test", action="store_true", help="also push the newest match now")
    a = ap.parse_args()
    kw = a.keyword or KEYWORDS
    items = [(i, matched(i, kw)) for i in fetch_items()]
    hits = [(i, h) for i, h in items if h]

    if a.dry_run:
        for i, h in hits:
            print(f"{i['date'][5:16]}  {h}  {i['title'][:70]}  {i['link']}")
        print(f"{len(hits)} of {len(items)} posts match")
        return
    if not a.topic:
        sys.exit("No topic: pass --topic or set NTFY_TOPIC")

    first_run = not os.path.exists(a.state)
    seen = set() if first_run else set(json.load(open(a.state)))
    new = [(i, h) for i, h in hits if i["id"] not in seen]
    if first_run:
        print(f"First run: recorded {len(items)} existing posts, nothing sent")
        new = []
    if a.test and hits:
        new = [hits[0]] + [x for x in new if x[0]["id"] != hits[0][0]["id"]]
    for i, h in reversed(new):  # oldest first
        push(a.topic, i, h)
        print(f"sent: {i['title']}")
    seen |= {i["id"] for i, _ in items}
    json.dump(sorted(seen), open(a.state, "w"), indent=0)
    print(f"{len(new)} sent, {len(hits)} matches, {len(items)} posts checked")


if __name__ == "__main__":
    main()
