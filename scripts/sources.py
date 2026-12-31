"""The sources beyond Wikipedia. Each function raises on failure, and update.py carries on without it."""
import csv, io, json, re, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import date, timedelta
from email.utils import parsedate_to_datetime

UA = "conflict-tracker/1.0 (https://github.com/steve-gregory036/steve-gregory036.github.io)"
UCDP = "https://ucdp.uu.se/downloads/"
FEEDS = {"UN News": "https://news.un.org/feed/subscribe/en/news/topic/peace-and-security/feed/rss.xml",
         "ReliefWeb": "https://reliefweb.int/updates/rss.xml"}
GDELT = "https://api.gdeltproject.org/api/v2/doc/doc?"
VIOLENCE = re.compile(r"\b(kill|dead|death|die[sd]?\b|attack|strike|airstrike|air strike|clash|fight|troop|soldier|rebel|militant|militia|gang|drone"
                      r"|missile|shell(ed|ing)|bomb|war\b|wartorn|ceasefire|truce|displac|offensive|army|insurgen|violen|hostage|massacre"
                      r"|peacekeep|siege|besieged|armed|conflict|gunm[ae]n|shot|shoot|front ?line|invasion|cartel)", re.I)

NOISE = re.compile(r"\b(plane|aircraft|bus|car|train|road) (crash|accident)|avalanche|landslide|relief fund|earthquake|cyclone|hurricane|football|cricket|soccer|box office|review:|Cuba", re.I)


def get(url, tries=3, timeout=90):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for n in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except OSError:
            if n == tries - 1:
                raise
            time.sleep(6 * (n + 1))


def tidy(s):
    s = re.sub(r"\s+", " ", (s or "").replace("\xa0", " ")).strip()
    return re.sub(r"\s+([,.;:?!)’])", r"\1", s)


def matcher(cfg):
    """Return a function giving the ids of the conflicts that a headline names."""
    pats = [(c["id"], re.compile(r"(?<![\w-])(" + "|".join(map(re.escape, c["terms"])) + r")(?![\w])", re.I)) for c in cfg]
    def ids(text):
        t = text.replace("South Sudan", "Sudan")
        return [i for i, p in pats if p.search(t)]
    return ids


# ---- Uppsala Conflict Data Program (academic event data, CC BY 4.0) ----

def ucdp_files(page):
    """Newest year's files: the longest January-to-month file, then single months after it."""
    found = re.findall(r"candidateged/(GEDEvent_v(\d\d)_(?:01_\2_(\d\d)|0_(\d{1,2}))\.csv)", page)
    if not found:
        raise RuntimeError("No UCDP files listed")
    yy = max(f[1] for f in found)
    span = {int(f[2]): f[0] for f in found if f[1] == yy and f[2]}
    month = {int(f[3]): f[0] for f in found if f[1] == yy and f[3]}
    top = max(span, default=0)
    files = ([span[top]] if top else []) + [month[m] for m in sorted(month) if m > top]
    return 2000 + int(yy), files, max([top, *month])


def ucdp_totals(texts, year, cfg):
    """Deaths by conflict, counting only events that UCDP has marked clear."""
    owner = {country: c["id"] for c in cfg for country in c["ucdp"]}
    tot = defaultdict(lambda: {"best": 0, "low": 0, "high": 0, "events": 0, "recent": []})
    other, seen = defaultdict(int), set()
    for text in texts:
        rd = csv.DictReader(io.StringIO(text))
        need = {"id", "country", "best", "low", "high", "date_start", "code_status", "source_office", "where_coordinates"}
        if not need <= set(rd.fieldnames or []):
            raise RuntimeError("UCDP file layout changed")
        for r in rd:
            if r["id"] in seen or r["code_status"].strip().lower() != "clear" or r["date_start"][:4] != str(year):
                continue
            seen.add(r["id"])
            country = re.sub(r"\s*\(.*?\)", "", r["country"]).strip()
            best, low, high = (int(float(r[k] or 0)) for k in ("best", "low", "high"))
            cid = owner.get(country)
            if not cid:
                other[country] += best
                continue
            t = tot[cid]
            t["best"] += best; t["low"] += low; t["high"] += high; t["events"] += 1
            if best:
                t["recent"].append({"date": r["date_start"][:10], "place": tidy(r["where_coordinates"])[:80], "deaths": best,
                                    "by": tidy(r["source_office"].split(";")[0])[:60]})
    if len(seen) < 50:
        raise RuntimeError("UCDP files look incomplete")
    for t in tot.values():
        t["recent"] = sorted(t["recent"], key=lambda e: (e["date"], e["deaths"]), reverse=True)[:3]
    extra = sorted(({"country": k, "deaths": v} for k, v in other.items() if v >= 25), key=lambda x: -x["deaths"])
    return dict(tot), extra


def ucdp(cfg, old):
    year, files, month = ucdp_files(get(UCDP).decode("utf-8", "replace"))
    if old.get("files") == files and old.get("by"):
        return old
    texts = [get(UCDP + "candidateged/" + f, timeout=300).decode("utf-8-sig", "replace") for f in files]
    by, extra = ucdp_totals(texts, year, cfg)
    return {"year": year, "month": month, "files": files, "by": by, "extra": extra}


# ---- UN News and ReliefWeb (headlines and links from their public feeds) ----

def feed(name, xml, ids, since):
    out = []
    for it in ET.fromstring(xml).iter("item"):
        title, link = tidy(it.findtext("title")), (it.findtext("guid") or it.findtext("link") or "").strip()
        day = parsedate_to_datetime(it.findtext("pubDate")).date()
        hit = ids(title)
        if day < since or not link.startswith("https://") or not hit:
            continue
        if name == "ReliefWeb" and not VIOLENCE.search(title):
            continue
        out.append({"date": str(day), "topic": "", "text": title, "ids": hit, "via": name, "sources": [{"name": name, "url": link}]})
    return out


def un_feed(name, ids, today):
    return feed(name, get(FEEDS[name]), ids, today - timedelta(days=7))


# ---- GDELT (free index of the world's online news; we keep headlines from named outlets) ----

def headline(t):
    """Drop site names around a headline, as in 'Arab News | Troops killed'."""
    return max((p.strip() for p in re.split(r"\s\|\s", tidy(t))), key=len)


def gdelt_items(raw, ids, outlets, count):
    """Keep conflict headlines from named outlets, up to five per conflict and one per outlet for each."""
    out = []
    for a in json.loads(raw, strict=False).get("articles", []):
        host = (a.get("domain") or "").lower()
        site = next((d for d in outlets if host == d or host.endswith("." + d)), None)
        title, s = headline(a.get("title")), a.get("seendate", "")
        url = re.sub(r"^http://", "https://", a.get("url", ""))
        if not site or not url.startswith("https://") or not re.match(r"\d{8}T", s) or not VIOLENCE.search(title) or NOISE.search(title):
            continue
        name = outlets[site]
        hit = [i for i in ids(title) if len(count[i]) < 5 and name not in count[i]]
        if not hit:
            continue
        for i in hit:
            count[i].add(name)
        out.append({"date": f"{s[:4]}-{s[4:6]}-{s[6:8]}", "topic": "", "text": title, "ids": ids(title), "via": "GDELT",
                    "sources": [{"name": name, "url": url}]})
    return out


def gdelt(cfg, ids, outlets, pause=8, size=5):
    """A few grouped searches, spaced out, because GDELT slows down callers who ask too often."""
    out, count, good = [], defaultdict(set), 0
    groups = [cfg[i:i + size] for i in range(0, len(cfg), size)]
    for n, group in enumerate(groups):
        terms = [t for c in group for t in c["terms"][:2] if len(t) > 2]
        q = "(" + " OR ".join(f'"{t}"' if re.search(r"[^A-Za-z]", t) else t for t in terms) + ")"
        url = GDELT + urllib.parse.urlencode({"query": q + " (killed OR attack OR airstrike OR clashes OR troops) sourcelang:english",
                                              "mode": "artlist", "format": "json", "timespan": "2d", "maxrecords": 250, "sort": "hybridrel"})
        for attempt in range(2):
            time.sleep(pause * (1 + 2 * attempt))
            try:
                got = gdelt_items(get(url, tries=1, timeout=60), ids, outlets, count)
                out += got
                good += 1
                break
            except (OSError, ValueError) as e:
                print(f"GDELT search {n + 1}: {str(e)[:80]}")
        if n == 2 and not good:
            break
    print(f"GDELT searches answered: {good} of {len(groups)}")
    if not good:
        raise RuntimeError("GDELT did not answer")
    return out
