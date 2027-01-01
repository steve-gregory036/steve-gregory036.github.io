"""Collect headlines about technology in defence logistics, and sort them into land, air, sea and sustainment."""
import json, re, sys, urllib.robotparser
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit
import sources as src

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site/logistics-tracker/news.json"
R = lambda s: re.compile(r"(?<![\w])(" + s + r")", re.I)
LOGISTICS = R(r"logistic|haul(s|ing)?\b|re-?suppl|sustainment|cargo|suppl(y|ies) (run|route|mission|drone|boat|ship|vessel|chain|line|robot|convoy)|convoy|last (tactical )?mile"
              r"|casualty evac|casevac|medevac|medical evac|warehous|refuel|tanker (drone|aircraft)|airdrop|replenish|fuel deliver|deliver(s|ed|y|ing)? (supplies|ammunition|blood|parts)|ammunition (handling|resupply)"
              r"|heavy.lift|3D.print|additive manufactur|predictive maintenance|lighterage|freight|spare parts|repair|overhaul|microgrid|hybrid power|water purif")
ROBOT = R(r"autonom|robot|unmanned|uncrewed|crewless|driverless|drone|UGVs?\b|UAVs?\b|UAS\b|USVs?\b|UUVs?\b|AI\b|self-driving|automat|3D.print|additive manufactur|predictive maintenance|microgrid|hybrid power|water purif|digital twin|exoskeleton")
DEFENCE = R(r"army|armies|navy|naval|marine corps|marines\b|air force|military|defen[cs]e|soldier|troop|battlefield|front.?line|NATO\b|pentagon|brigade|warfighter|war\b|combat")
SEA = R(r"ship|vessel|boat|maritime|naval|navy|sea\b|submersible|submarine|underwater|USVs?\b|UUVs?\b|port\b|marauder")
LAND = R(r"ground (robot|vehicle|drone|system)|UGVs?\b|truck|convoy|rover|robot dog|quadruped|tracked|wheeled|driverless|warehous|self-driving|robotic (vehicle|mule)")
AIR = R(r"drone|aircraft|aerial|UAVs?\b|UAS\b|helicopter|airdrop|flight|flies|VTOL|air force|refuel|tanker")
SUSTAIN = R(r"3D.print|additive manufactur|predictive maintenance|spare parts|repair|maintenance|overhaul|microgrid|hybrid power|generator|water purif|depot|(mobile )?production unit|sustainment (tech|hub)")
SKIP = R(r"deal of|discount|% off|coupon|podcast|webinar|sponsored|stocks?\b")


def clean(s):
    return src.tidy(re.sub(r"<[^>]+>", " ", s or ""))


def domain(title, body=""):
    for text in (title, body):
        if SUSTAIN.search(text):
            return "sustain"
        if re.search(r"ground (drone|robot|vehicle)|\bUGV", text, re.I):
            return "land"
        for name, pat in (("sea", SEA), ("land", LAND), ("air", AIR)):
            if pat.search(text):
                return name
    return None


def wanted(title, body):
    t = f"{title} {body}"
    return not SKIP.search(title) and bool(ROBOT.search(title) or LOGISTICS.search(title)) \
        and all(p.search(t) for p in (LOGISTICS, ROBOT, DEFENCE))


def items(name, xml, since):
    out, seen = [], 0
    for it in ET.fromstring(xml).iter("item"):
        seen += 1
        title, link = clean(it.findtext("title")), (it.findtext("link") or "").strip()
        body = clean(it.findtext("description"))[:600]
        try:
            day = parsedate_to_datetime(it.findtext("pubDate")).date()
        except (TypeError, ValueError):
            continue
        d = domain(title, body)
        if day >= since and link.startswith("https://") and d and wanted(title, body):
            out.append({"date": str(day), "title": title, "url": link.split("?utm")[0], "source": name, "domain": d})
    return out, seen


def allowed(url):
    """Obey the site's robots.txt. If it has none, or won't say, the feed itself decides."""
    p = urlsplit(url)
    try:
        text = src.get(f"{p.scheme}://{p.netloc}/robots.txt", 1, 20).decode("utf-8", "replace")
    except OSError:
        return True
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(text.splitlines())
    return rp.can_fetch(src.UA, url)


def key(t):
    return frozenset(w for w in re.findall(r"[a-z0-9]{4,}", t.lower()))


def merge(new, old, since):
    out = []
    for x in sorted(new + old, key=lambda x: x["date"], reverse=True):
        k = key(x["title"])
        if x["date"] < str(since) or any(y["url"] == x["url"] or (len(k & key(y["title"])) >= .6 * max(1, min(len(k), len(key(y["title"]))))) for y in out):
            continue
        out.append(x)
    return out


def main():
    today = date.today()
    since = today - timedelta(days=45)
    feeds = json.loads((ROOT / "config/logistics.json").read_text())["feeds"]
    found, ok = [], []
    for name, url in feeds.items():
        try:
            if not allowed(url):
                print(f"{name}: robots.txt says no, skipped")
                continue
            got, seen = items(name, src.get(url, 1, 30), since)
            print(f"{name}: {seen} items, {len(got)} relevant")
            found += got
            if seen:
                ok.append(name)
        except Exception as e:
            print(f"{name}: unavailable ({str(e)[:90]})")
    if not ok:
        sys.exit("No feed answered, so the old headlines were kept")
    old = json.loads(OUT.read_text())["items"] if OUT.exists() else []
    out = {"fetched": datetime.now(timezone.utc).isoformat(timespec="seconds"), "feeds": ok, "items": merge(found, old, since)}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    print(f"Saved {len(out['items'])} headlines")
    return out


if __name__ == "__main__":
    for x in main()["items"]:
        print(x["date"], x["domain"], x["source"], "|", x["title"], x["url"])
