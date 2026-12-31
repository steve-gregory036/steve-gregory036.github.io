"""Rebuild site/conflict-tracker/data.json from Wikipedia. Runs daily in GitHub Actions; no passwords or keys needed."""
import json, re, sys, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from bs4 import BeautifulSoup
import sources as src

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site" / "conflict-tracker" / "data.json"
LIST_PAGE = "List of ongoing armed conflicts"
UA = "conflict-tracker/1.0 (https://github.com/steve-gregory036/steve-gregory036.github.io)"
REGION = {"Africa": "Africa", "Europe": "Europe", "Asia": "Asia-Pacific", "Oceania": "Asia-Pacific",
          "North America": "Americas", "South America": "Americas", "Americas": "Americas"}


def fetch(page):
    """Return a page's HTML, or None if the page does not exist."""
    q = urllib.parse.urlencode({"action": "parse", "page": page, "prop": "text", "redirects": 1,
                                "format": "json", "formatversion": 2})
    req = urllib.request.Request("https://en.wikipedia.org/w/api.php?" + q, headers={"User-Agent": UA})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                d = json.load(r)
            break
        except OSError:
            if attempt == 3:
                raise
            time.sleep(5 * 2 ** attempt)
    if "error" in d:
        if d["error"].get("code") == "missingtitle":
            return None
        raise RuntimeError(d["error"])
    return d["parse"]["text"]


def clean(s):
    s = re.sub(r"\s+", " ", s.replace("\xa0", " ").replace("\u200b", "")).strip()
    return re.sub(r"\s+([,.;:)])", r"\1", s)


def number(s):
    """Lowest figure in a cell such as '7,060+' or '26-38'."""
    m = re.search(r"\d[\d,]*", s)
    return int(m.group().replace(",", "")) if m else None


def own_text(li):
    """A list item's text without its nested lists."""
    c = BeautifulSoup(str(li), "html.parser").li
    for n in c.find_all(["ul", "ol"]):
        n.decompose()
    return clean(c.get_text())


def tier_of(table):
    h = table.find_previous(["h2", "h3", "h4"])
    t = h.get_text().lower() if h else ""
    for word, tier in (("major", 3), ("minor", 2), ("skirmish", 0), ("conflicts (", 1)):
        if word in t:
            return tier
    return None


def parse_conflicts(html, cfg, countries):
    soup = BeautifulSoup(html, "html.parser")
    refs = {}
    for li in soup.select("li[id^=cite_note]"):
        a = next((a for a in li.find_all("a", class_="external") if a.get("href", "").startswith("https://")), None)
        if a:
            refs[li["id"]] = {"name": clean(a.get_text()).strip('"“” ')[:90], "url": a["href"]}
    for td in soup.find_all("td"):
        td["data-refs"] = json.dumps([a["href"][1:] for a in td.select("sup a[href^='#cite_note']")])
    for n in soup.select("sup, style, script, [style*='display:none'], [style*='display: none']"):
        n.decompose()
    rows, years, used, skipped = [], None, set(), 0
    for table in soup.find_all("table"):
        trs = [r for r in table.find_all("tr") if r.find_parent("table") is table]
        if not trs:
            continue
        head = [clean(c.get_text(" ")) for c in trs[0].find_all(["th", "td"], recursive=False)]
        ycols = [(int(m.group(1)), i) for i, h in enumerate(head) if (m := re.match(r"(20\d\d) fatalities", h))]
        tier = tier_of(table)
        if len(ycols) < 2 or "Conflict" not in head or tier is None:
            continue
        ycols = sorted(ycols)[-2:]
        if years and years != [y for y, _ in ycols]:
            raise RuntimeError("Tables disagree about which years they cover")
        years = [y for y, _ in ycols]
        col = {h: i for i, h in enumerate(head)}
        for tr in trs[1:]:
            cells = tr.find_all(["td", "th"], recursive=False)
            if len(cells) != len(head):
                skipped += 1
                continue
            cell = cells[col["Conflict"]]
            whole = clean(cell.get_text(" "))
            top = next((t for t in map(own_text, cell.find_all("li")) if t), whole)
            name = re.sub(r"\s*\((since|tribal|crisis)[^)]*\)", "", top)
            place = [clean(a.get_text()) for a in cells[col["Location"]].find_all("a") if clean(a.get_text())]
            hit = next((c for c in cfg if c["id"] not in used and re.search(c["match"], name, re.I)), None)
            if not name:
                name = ", ".join(place[:2]) or "Unnamed conflict"
            if hit:
                used.add(hit["id"])
                base = {k: hit[k] for k in ("id", "label", "region", "points", "ucdp")}
            else:
                cont = clean(cells[col["Continent"]].get_text(" ")) if "Continent" in col else ""
                pt = next((countries[p] for p in place if p in countries), None)
                base = {"id": re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-"), "label": name,
                        "region": next((v for k, v in REGION.items() if k in cont), "Other"),
                        "points": [pt] if pt else [], "auto": True}
            texts = [clean(cells[i].get_text()) for _, i in ycols]
            rows.append({**base, "tier": tier, "since": clean(cells[0].get_text())[:4], "countries": place,
                         "prev": texts[0], "cur": texts[1], "value": number(texts[1]),
                         "refs": [refs[i] for i in dict.fromkeys(json.loads(cells[ycols[1][1]].get("data-refs", "[]"))) if i in refs][:4]})
    return rows, years, skipped


def check(rows):
    """Refuse to publish if the page was vandalised or its layout changed."""
    known = sum(not r.get("auto") for r in rows)
    if not 30 <= len(rows) <= 90 or known < 30 or {r["tier"] for r in rows} != {0, 1, 2, 3}:
        raise RuntimeError(f"Source page looks wrong: {len(rows)} conflicts, {known} recognised. Nothing changed.")


def merge(rows, years, old, today):
    """Hold back sudden jumps for a day, and log what moved."""
    same_year = old.get("years") == years
    before = {r["id"]: r for r in old.get("conflicts", [])} if same_year else {}
    log = [c for c in old.get("changes", []) if same_year and c["date"] >= str(today - timedelta(days=14))]
    for r in rows:
        b = before.get(r["id"])
        if not b or b["value"] is None:
            continue
        o, n = b["value"], r["value"]
        jump = n is None or (max(o, n) >= 500 and (n > 2 * o or n < o / 2))
        if jump and b.get("pending") != r["cur"]:
            r.update(cur=b["cur"], value=o, pending=r["cur"])
        elif n is not None and n != o:
            log.insert(0, {"date": str(today), "id": r["id"], "label": r["label"], "from": b["cur"], "to": r["cur"]})
    return log[:40]


def parse_news(html, day):
    soup = BeautifulSoup(html, "html.parser")
    head = next((t for t in soup.find_all(["p", "b", "dt", "div"]) if clean(t.get_text()) == "Armed conflicts and attacks"), None)
    ul = head.find_next("ul") if head else None
    items = []
    for li in ul.find_all("li") if ul else []:
        if li.find("ul"):
            continue
        parent = li.find_parent("li")
        links = [a for a in li.find_all("a", class_="external") if a.get("href", "").startswith("https://")]
        srcs = [{"name": clean(a.get_text()).strip("()"), "url": a["href"]} for a in links]
        for a in li.find_all("a", class_="external"):
            a.decompose()
        text = re.sub(r"[\s()]+$", "", clean(li.get_text()))
        if srcs and text:
            items.append({"date": str(day), "topic": own_text(parent) if parent else "", "text": text, "sources": srcs[:3], "via": "Wikipedia"})
    return items


def gather(cfg, old, today, wiki):
    """Ask every other source. A source that fails keeps its last good items and is shown as unavailable."""
    ids = src.matcher(cfg)
    outlets = json.loads((ROOT / "config/outlets.json").read_text("utf-8"))
    status, news, ucdp = {"Wikipedia": True}, list(wiki), old.get("ucdp", {})
    jobs = {"UN News": lambda: src.un_feed("UN News", ids, today), "ReliefWeb": lambda: src.un_feed("ReliefWeb", ids, today),
            "GDELT": lambda: src.gdelt(cfg, ids, outlets)}
    try:
        ucdp = src.ucdp(cfg, ucdp)
        status["UCDP"] = True
    except Exception as e:
        print("UCDP unavailable:", e)
        status["UCDP"] = False
    for name, job in jobs.items():
        try:
            got = job()
            status[name] = True
        except Exception as e:
            print(name, "unavailable:", e)
            got = [n for n in old.get("news", []) if n.get("via") == name and n["date"] >= str(today - timedelta(days=7))]
            status[name] = False
        if name == "GDELT" and status[name]:  # it often answers only some searches, so keep the last few days
            got += [n for n in old.get("news", []) if n.get("via") == name and n["date"] >= str(today - timedelta(days=3)) and not src.NOISE.search(n["text"])]
        print(f"{name}: {len(got)} reports")
        news += got
    if not any(v for k, v in status.items() if k != "Wikipedia"):
        raise RuntimeError("Only Wikipedia answered. Nothing changed, because one source is not enough.")
    for n in news:
        n.setdefault("ids", ids(n["topic"] + " " + n["text"]))
    seen, out = set(), []
    order = {"Wikipedia": 0, "UN News": 1, "ReliefWeb": 2, "GDELT": 3}
    for n in sorted(sorted(news, key=lambda n: order[n["via"]]), key=lambda n: n["date"], reverse=True):
        key = re.sub(r"\W+", "", n["text"].lower())[:60]
        if n["sources"][0]["url"] not in seen and key not in seen:
            seen |= {n["sources"][0]["url"], key}
            out.append(n)
    return status, ucdp, out


def main():
    now = datetime.now(timezone.utc).replace(microsecond=0)
    today = now.date()
    cfg = json.loads((ROOT / "config/conflicts.json").read_text("utf-8"))
    countries = json.loads((ROOT / "config/countries.json").read_text("utf-8"))
    old = json.loads(OUT.read_text("utf-8")) if OUT.exists() else {}
    rows, years, skipped = parse_conflicts(fetch(LIST_PAGE) or "", cfg, countries)
    check(rows)
    wiki = []
    for back in range(4):
        d = today - timedelta(days=back)
        html = fetch(f"Portal:Current events/{d.year} {d:%B} {d.day}")
        if html:
            wiki += parse_news(html, d)
    status, ucdp, news = gather(cfg, old, today, wiki)
    changes = merge(rows, years, old, today)
    data = {"updated": now.isoformat().replace("+00:00", "Z"), "years": years, "status": status, "conflicts": rows,
            "ucdp": ucdp, "changes": changes, "news": news[:250]}
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), "utf-8")
    print(f"{len(rows)} conflicts, {len(changes)} logged changes, {len(news)} reports, {skipped} rows skipped")
    for r in rows:
        if r.get("auto"):
            print("NEW, placed automatically:", r["label"])


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as e:
        sys.exit(str(e))
