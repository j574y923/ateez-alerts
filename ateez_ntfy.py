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
