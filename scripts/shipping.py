"""Daily data for the shipping tracker: traffic through key passages (IMF PortWatch), new attack reports (US NGA) and headlines.

incidents.json is the reviewed incident list and is edited by hand. This script never changes it.
"""
import json, math, re, sys, time
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlencode
import sources as src
from logistics import allowed, clean, merge

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "site/shipping-tracker"
PORTWATCH = "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/Daily_Chokepoints_Data/FeatureServer/0/query?"
DISRUPTIONS = PORTWATCH.replace("Daily_Chokepoints_Data", "portwatch_disruptions_database")
ASAM = "https://msi.nga.mil/api/publications/asam?"
R = lambda s: re.compile(r"(?<!\w)(" + s + r")", re.I)
# The first group that matches the headline decides where it is filed.
TAGS = [
    ("piracy", R(r"pira(te|cy)|hijack|armed robber|sea robber|boarded by|kidnap|ReCAAP|stowaway")),
    ("attack", R(r"attack|missile|drone|projectile|struck by|mines?\b|houthi|UKMTO|war.risk|blockade|seiz(e|es|ed|ure)|struck|hit (by|across|off|and damaged)|sabotage|airstrike|warship|escort|shadow fleet|dark fleet")),
    ("accident", R(r"collision|collid|aground|grounding|capsiz|sinks?\b|sank|sunk|sinking|fire\b|ablaze|explosion|oil spill|overboard|salvage|adrift|engine failure|allision|lost containers")),
    ("lanes", R(r"canal\b|strait|suez|hormuz|red sea|cape of good hope|congestion|port strike|dockworker|longshore|ILWU|ILA\b|tug ?boat strike|port clos|reopen|divert|reroute|transit|draft|draught|typhoon|cyclone|hurricane|low water|terminal")),
    ("company", R(r"maersk|MSC\b|CMA CGM|hapag|COSCO|evergreen|ONE\b|ocean network express|HMM\b|yang ming|ZIM\b|wan hai|PIL\b|wallenius|frontline|euronav|carriers?\b|shipowner|liner|alliance|freight rate|spot rate|surcharge|charter|fleet|newbuild|orderbook|merger|acqui|earnings|profit|bankrupt|insolven|abandon|sanction")),
]
TAGCASE = re.compile(r"\b(ONE|PIL|ILA|MSC|ZIM|HMM)\b")
SKIP = R(r"podcast|webinar|sponsored|cruise (deal|review)|superyacht|yacht|sailing race|regatta|obituar|recipe|job of|jobs?:|navy (commission|christen)")


OFFTOPIC = R(r"aircraft carrier|(ford|nimitz).class|generation carrier|carrier (fighter|liaoning|fujian|shandong)|chinese carrier|attack boat|amphib|iron dome|raytheon|lockheed|missile (test|for army)|defen[cs]e budget|marine tracker|runway"
             r"|aegis|parcel|uniuni|truck|brokers?\b|rail (merger|backlog)|railroad|union pacific|wind turbine|cruise terminal|cruise,|schooner|dredger|cocaine|narcotic|splinter fleet|drone facilities|PPI falls|terminals? . \d|surveillance drone")
# General, naval and freight outlets: keep a headline only if it is plainly about merchant shipping.
BROAD = {"USNI News", "Naval News", "The Defense Post", "FreightWaves", "Supply Chain Dive", "CIMSEC"}
MERCHANT = R(r"ships?\b|shipping|vessels?|tankers?|ports?\b|pira(te|cy)|canal|strait|maritime|seafarer|hormuz|red sea|container|cargo|ocean|maersk|MSC\b|CMA CGM|hapag|COSCO|forwarder")


def wanted(title, source=""):
    return not SKIP.search(title) and not OFFTOPIC.search(title) and (source not in BROAD or bool(MERCHANT.search(title)))


def tag(title):
    if SKIP.search(title):
        return None
    for name, pat in TAGS:
        for m in pat.finditer(title):
            # "one" and "pil" are ordinary words unless they are in capitals
            if m.group(0).upper() in {"ONE", "PIL", "ILA"} and not TAGCASE.fullmatch(m.group(0)):
                continue
            return name
    return None


ATOM = "{http://www.w3.org/2005/Atom}"


def entries(xml):
    """Title, link and date text for each story in an RSS or Atom feed."""
    root = ET.fromstring(xml)
    for it in root.iter("item"):
        yield clean(it.findtext("title")), (it.findtext("link") or "").strip(), (it.findtext("pubDate") or "").strip()
    for it in root.iter(ATOM + "entry"):
        link = next((x.get("href", "") for x in it.iter(ATOM + "link") if x.get("rel", "alternate") == "alternate"), "")
        yield clean(it.findtext(ATOM + "title")), link, (it.findtext(ATOM + "updated") or "").strip()


def headlines(name, xml, since, cap=14):
    out, seen = [], 0
    for title, link, when in entries(xml):
        seen += 1
        try:
            day = date.fromisoformat(when[:10]) if re.match(r"\d{4}-", when) else parsedate_to_datetime(when).date()
        except (TypeError, ValueError):
            continue
        t = tag(title)
        if t and wanted(title, name) and day >= since and link.startswith("https://") and len(out) < cap:
            out.append({"date": str(day), "title": title, "url": link.split("?utm")[0], "source": name, "tag": t})
    return out, seen


# ---- IMF PortWatch: ships through each passage, counted from tracking signals ----

def rows(raw):
    d = json.loads(raw)
    if "features" not in d:
        raise RuntimeError("PortWatch did not return data")
    out = []
    for f in d["features"]:
        a = f["attributes"]
        day = a["date"]
        if isinstance(day, (int, float)):
            day = datetime.fromtimestamp(day / 1000, timezone.utc).strftime("%Y-%m-%d")
        out.append((str(day)[:10], a["portname"], a["n_total"]))
    return out


def week(end=None):
    where = f"date<='{end}'" if end else "1=1"
    return rows(src.get(PORTWATCH + urlencode({"where": where, "outFields": "date,portname,n_total", "resultRecordCount": 196,
                                               "f": "json", "orderByFields": "date DESC"}), 2, 60))


def averages(data):
    """Average ships a day over the newest seven days, for passages with at least six of them."""
    days = sorted({d for d, _, _ in data}, reverse=True)[:7]
    got = defaultdict(list)
    for d, port, n in data:
        if d in days and n is not None:
            got[port].append(n)
    return days[0], {p: sum(v) / len(v) for p, v in got.items() if len(v) >= 6}


def passages(places, now, before):
    end, a = averages(now)
    last, b = averages(before)
    out = [{"name": n, "at": at, "now": round(a[n], 1), "year": round(b[n], 1)} for n, at in places.items() if n in a and n in b]
    if len(out) < len(places) * .7:
        raise RuntimeError("PortWatch figures look incomplete")
    return {"to": end, "yearTo": last, "list": out}


def year_back(day):
    d = date.fromisoformat(day)
    return str(d.replace(year=d.year - 1, day=28) if (d.month, d.day) == (2, 29) else d.replace(year=d.year - 1))


# ---- US National Geospatial-Intelligence Agency: anti-shipping activity messages (public domain) ----

def region(lon, lat):
    if 32 <= lon <= 62 and 10.5 <= lat <= 31:
        return "Gulf and Red Sea"
    if -30 <= lon <= 50 and lat > 30:
        return "Europe and Black Sea"
    if -30 <= lon <= 62:
        return "Africa"
    return "Asia-Pacific" if lon > 62 else "Americas"


def km(a, b):
    p, q = math.radians(a[1]), math.radians(b[1])
    h = math.sin((q - p) / 2) ** 2 + math.cos(p) * math.cos(q) * math.sin(math.radians(b[0] - a[0]) / 2) ** 2
    return 12742 * math.asin(min(1, math.sqrt(h)))


def asam(raw, reviewed, since):
    """Reports not already in the reviewed list. A close match in place and day counts as already listed."""
    out = []
    for r in json.loads(raw).get("asam", []):
        try:
            day, lat, lon = date.fromisoformat(r["date"][:10]), float(r["latitude"]), float(r["longitude"])
        except (KeyError, TypeError, ValueError):
            continue
        text = clean(r.get("description"))
        if day < since or not text or not (-90 <= lat <= 90 and -180 <= lon <= 180):
            continue
        if any(km(x["at"], [lon, lat]) < 80 and abs((date.fromisoformat(x["date"]) - day).days) <= 1 for x in reviewed):
            continue
        t = f"{r.get('hostility') or ''} {text}"
        kind = "attack" if re.search(r"missile|drone|projectile|UAV|explosion|mine\b|military|uncrewed|unmanned", t, re.I) else "piracy"
        victim = clean(r.get("victim")) or "Vessel"
        out.append({"id": "nga-" + re.sub(r"\W", "", str(r.get("reference"))), "date": str(day), "type": kind, "title": victim[:80],
                    "place": clean(r.get("subregion") or r.get("navArea") and f"Navigation area {r['navArea']}"), "at": [lon, lat], "region": region(lon, lat),
                    "text": text[:420], "auto": True,
                    "sources": [{"name": "US NGA, report " + str(r.get("reference")), "url": "https://msi.nga.mil/Piracy"}]})
    return out


# ---- Natural hazards near ports and passages (PortWatch, drawing on the GDACS alert system) ----

HAZARD = {"TC": "Tropical cyclone", "EQ": "Earthquake", "FL": "Flood", "VO": "Volcano", "DR": "Drought", "WF": "Wildfire", "TS": "Tsunami"}


def hazards(raw, since):
    out = []
    found = json.loads(raw)
    if "features" not in found:
        raise RuntimeError("no data: " + str(found)[:90])
    print("Hazard records:", len(found["features"]), "Newest:", str(found["features"][:1])[:600])
    for f in found["features"]:
        a = {k.lower(): v for k, v in f["attributes"].items()}
        try:
            day = a["fromdate"]
            day = datetime.fromtimestamp(day / 1000, timezone.utc).date() if isinstance(day, (int, float)) else date.fromisoformat(str(day)[:10])
            lat, lon = float(a["lat"]), float(a["long"])
        except (KeyError, TypeError, ValueError):
            continue
        kind = HAZARD.get(a.get("eventtype"))
        if not kind or day < since or str(a.get("alertlevel", "")).upper() not in ("ORANGE", "RED"):
            continue
        name = clean(str(a.get("eventname") or ""))
        out.append({"id": f"gdacs-{a.get('eventid')}", "date": str(day), "type": "disruption", "title": name if kind.split()[-1].lower() in name.lower() else f"{kind} {name}".strip(),
                    "place": clean(str(a.get("country") or "At sea"))[:80], "at": [lon, lat], "region": region(lon, lat), "auto": True, "near": True,
                    "text": f"{str(a['alertlevel']).title()} alert for a hazard that may affect ports or shipping nearby. {clean(str(a.get('severitytext') or ''))}".strip(),
                    "sources": [{"name": "GDACS", "url": "https://www.gdacs.org/"}]})
    return out


# ---- GDELT: a free index of world news. Only outlets in config/outlets.json are kept ----

SEARCHES = ["(tanker OR \"cargo ship\" OR \"container ship\" OR \"bulk carrier\") (attack OR collision OR aground OR fire OR seized OR sank)",
            "(pirates OR piracy OR hijacked) (ship OR vessel OR tanker)", "(Hormuz OR \"Red Sea\" OR \"Suez Canal\" OR \"Panama Canal\" OR \"Singapore Strait\") shipping",
            "(Maersk OR \"Hapag-Lloyd\" OR MSC OR \"CMA CGM\" OR COSCO) shipping", "(port OR dockworkers) (strike OR congestion OR closure) shipping"]
MARITIME = R(r"ships?\b|shipping|vessel|tanker|port\b|ports\b|pirate|piracy|canal|strait|maritime|carrier|cargo|seafarer|freight|hormuz|red sea|maersk")


def world_news(raw, outlets):
    out = []
    for a in json.loads(raw, strict=False).get("articles", []):
        host, when = (a.get("domain") or "").lower(), a.get("seendate", "")
        name = next((n for d, n in outlets.items() if host == d or host.endswith("." + d)), None)
        title, url = src.headline(a.get("title")), re.sub(r"^http://", "https://", a.get("url", ""))
        t = tag(title) if MARITIME.search(title) and wanted(title) else None
        if name and t and url.startswith("https://") and re.match(r"\d{8}T", when):
            out.append({"date": f"{when[:4]}-{when[4:6]}-{when[6:8]}", "title": title, "url": url, "source": name, "tag": t})
    return out


def main():
    today = date.today()
    cfg = json.loads((ROOT / "config/shipping.json").read_text())
    path = DIR / "data.json"
    old = json.loads(path.read_text()) if path.exists() else {"news": [], "passages": None, "auto": []}
    reviewed = json.loads((DIR / "incidents.json").read_text())["incidents"]
    status, out = {}, dict(old)

    try:
        now = week()
        out["passages"] = passages(cfg["passages"], now, week(year_back(max(r[0] for r in now))))
        status["IMF PortWatch"] = True
    except Exception as e:
        print("PortWatch:", str(e)[:120])
        status["IMF PortWatch"] = False

    since, auto = today - timedelta(days=90), []
    try:
        got = asam(src.get(ASAM + urlencode({"output": "json", "minOccurDate": since, "maxOccurDate": today}), 2, 60), reviewed, since)
        auto += got
        status["US NGA"] = True
    except Exception as e:
        print("NGA:", str(e)[:120])
        status["US NGA"] = False
        auto += [x for x in old.get("auto", []) if x["date"] >= str(since) and x["id"].startswith("nga-")]
    try:
        auto += hazards(src.get(DISRUPTIONS + urlencode({"where": "1=1", "outFields": "*", "resultRecordCount": 300, "returnGeometry": "false", "f": "json", "orderByFields": "fromdate DESC"}), 2, 60), today - timedelta(days=30))
        status["GDACS hazards"] = True
    except Exception as e:
        print("Hazards:", str(e)[:120])
        status["GDACS hazards"] = False
        auto += [x for x in old.get("auto", []) if x["date"] >= str(today - timedelta(days=30)) and x["id"].startswith("gdacs-")]
    out["auto"] = sorted(auto, key=lambda x: x["date"], reverse=True)[:200]

    since, found, ok, feeds = today - timedelta(days=30), [], 0, {}
    for name, url in cfg["feeds"].items():
        feeds[name] = False
        try:
            if not allowed(url):
                print(f"{name}: robots.txt says no, skipped")
                continue
            got, seen = headlines(name, src.get(url, 1, 30), since)
            print(f"{name}: {seen} items, {len(got)} relevant")
            found += got
            feeds[name] = bool(seen)
            ok += bool(seen)
        except Exception as e:
            print(f"{name}: unavailable ({str(e)[:90]})")
    status["shipping news feeds"] = ok > 0
    print(f"{ok} of {len(feeds)} feeds answered")
    outlets, answered = {**json.loads((ROOT / "config/outlets.json").read_text()), **cfg["outlets"]}, 0
    for q in SEARCHES:
        time.sleep(20)
        try:
            found += world_news(src.get(src.GDELT + urlencode({"query": q + " sourcelang:english", "mode": "artlist", "format": "json", "timespan": "2d", "maxrecords": 100, "sort": "hybridrel"}), 1, 45), outlets)
            answered += 1
        except (OSError, ValueError) as e:
            print("GDELT:", str(e)[:80])
    status["GDELT world news"] = answered > 0
    out["feeds"] = feeds
    if not any(status.values()):
        sys.exit("No source answered, so the old data was kept")
    kept = [{**x, "tag": tag(x["title"]) or x["tag"]} for x in old["news"] if wanted(x["title"], x["source"])]
    out["news"] = merge(found, kept, since)[:240]
    out.update(updated=datetime.now(timezone.utc).isoformat(timespec="seconds"), status=status)
    out.pop("preview", None)
    out.pop("planned", None)
    path.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    print(f"Saved {len(out['news'])} headlines, {len(out['auto'])} unreviewed reports. {status}")


if __name__ == "__main__":
    main()
