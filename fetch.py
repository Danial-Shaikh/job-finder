import json, re, html, datetime, urllib.request

cfg = json.load(open("config.json"))

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "job-finder"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def text(s):
    return re.sub(r"<[^>]+>", " ", html.unescape(s or ""))

def has(word, s):
    return re.search(r"(?<![a-z0-9])" + re.escape(word) + r"(?![a-z0-9+#])", s) is not None

def remotive():
    for j in get("https://remotive.com/api/remote-jobs?category=software-dev")["jobs"]:
        yield (j["title"], j["company_name"], "Remote, " + j.get("candidate_required_location", ""),
               j["url"], text(j["description"]), "Remotive")

def greenhouse(c):
    for j in get(f"https://boards-api.greenhouse.io/v1/boards/{c}/jobs?content=true")["jobs"]:
        yield (j["title"], c.title(), j["location"]["name"], j["absolute_url"], text(j.get("content")), "Greenhouse")

def lever(c):
    for j in get(f"https://api.lever.co/v0/postings/{c}?mode=json"):
        yield (j["text"], c.title(), j["categories"].get("location", ""), j["hostedUrl"], j.get("descriptionPlain", ""), "Lever")

sources = [("remotive", remotive)]
sources += [(c, lambda c=c: greenhouse(c)) for c in cfg["greenhouse"]]
sources += [(c, lambda c=c: lever(c)) for c in cfg["lever"]]

jobs, failed, seen, ok = [], [], set(), 0
for name, fn in sources:
    try:
        for title, company, loc, url, desc, src in fn():
            t, l = title.lower(), loc.lower()
            if url in seen or not any(has(w, t) for w in cfg["title_must_include"]):
                continue
            if any(has(w.rstrip("."), t) for w in cfg["title_exclude"]):
                continue
            if not any(w in l for w in cfg["locations"]):
                continue
            seen.add(url)
            body = (title + " " + desc).lower()
            skills = [s for s in cfg["skills"] if has(s, body)]
            junior = any(has(w, t) for w in ["junior", "new grad", "graduate", "entry level", "intern", "associate"])
            score = min(100, len(skills) * 10 + (25 if junior else 0))
            jobs.append(dict(title=title, company=company, location=loc, url=url, source=src,
                             skills=skills, junior=junior, score=score))
        ok += 1
    except Exception as e:
        failed.append(name)
        print("Skipped", name, e)

if not ok:
    raise SystemExit("Every source failed, keeping the last published list")
jobs.sort(key=lambda j: -j["score"])
json.dump(dict(updated=datetime.datetime.now(datetime.timezone.utc).isoformat(), failed=failed, jobs=jobs),
          open("jobs.json", "w"))
print(len(jobs), "jobs saved")
