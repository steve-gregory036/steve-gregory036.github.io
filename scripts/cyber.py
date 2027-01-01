"""Rebuild site/cyber-tracker/data.json from EuRepoC (once a day) and CISA's list of exploited flaws."""
import io, json, re, sys, tempfile
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse
import sources as src

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site" / "cyber-tracker" / "data.json"
TABLE = "https://eurepoc.eu/table-view/"
KEV = "https://raw.githubusercontent.com/cisagov/kev-data/main/known_exploited_vulnerabilities.json"
NEED = {"ID", "name", "start_date", "incident_type", "receiver_country", "receiver_category", "initiator_country", "sources_url"}
BLANK = {"", "none", "nan", "nat", "not available", "unknown", "not applicable"}
TYPES = [("data theft & doxing", "Data stolen and leaked"), ("data theft", "Data stolen"), ("disruption", "Systems disrupted"),
         ("hijacking without", "Unauthorised access"), ("hijacking with", "Systems broken into and misused"), ("ransomware", "Ransomware")]
SECTORS = [("state institutions", "Government"), ("critical infra", "Critical infrastructure"), ("corporate", "Business"), ("social groups", "Community groups"),
           ("education", "Education"), ("media", "Media"), ("science", "Research"), ("end user", "Individuals"), ("international", "International bodies")]
# Never link to places that host stolen data or the attackers' own channels, or to social media posts.
NO_LINK = re.compile(r"(\.onion|//(www\.|m\.)?(x|twitter|facebook|instagram|vk|reddit)\.com|t\.me|telegram|breachforums|breached\.|leakbase|doxbin|pastebin|mega\.nz|gofile|anonfiles|ransomware\.live|ransomlook)", re.I)


def split(v):
    out = []
    for x in str(v if v is not None else "").replace(" - ", ";").split(";"):
        x = src.tidy(x)
        if x.lower() not in BLANK and x not in out:
            out.append(x)
    return out


def label(v, table):
    low = v.lower()
    return next((b for a, b in table if low.startswith(a)), src.tidy(re.sub(r"\(.*", "", v)))


def uniq(xs):
    return list(dict.fromkeys(x for x in xs if x))


def links(v):
    out = []
    for u in re.split(r"[;\s]+", str(v or "")):
        host = (urlparse(u).hostname or "").removeprefix("www.")
        if u.startswith("https://") and host and not NO_LINK.search(u) and host not in [h for h, _ in out]:
            out.append((host, u))
    return [{"name": h, "url": u} for h, u in out[:3]]


def build(rows, countries, today):
    """Keep the last 12 months of incidents, and count the 12 before that."""
    if not rows or not NEED <= set(rows[0]):
        raise RuntimeError("EuRepoC's file layout changed")
    look = {n.casefold(): c["id"] for c in countries for n in [c["name"], *c["alt"]]}
    start, before = today - timedelta(days=365), today - timedelta(days=730)
    keep, prev, prev_all, missed = [], Counter(), 0, Counter()
    for r in rows:
        try:
            d = date.fromisoformat(str(r["start_date"])[:10])
        except ValueError:
            continue
        if not before <= d <= today:
            continue
        hit = []
        for c in split(r["receiver_country"]):
            i = look.get(c.casefold())
            hit.append(i)
            if not i:
                missed[c] += 1
        hit = uniq(hit)
        if d < start:
            prev.update(hit)
            prev_all += 1
            continue
        keep.append({"id": r["ID"], "date": str(d), "name": src.tidy(str(r["name"])), "in": hit,
                     "type": uniq(label(t, TYPES) for t in split(r["incident_type"])),
                     "sector": uniq(label(s, SECTORS) for s in split(r["receiver_category"])),
                     "by": uniq(look.get(c.casefold()) for c in split(r["initiator_country"])), "links": links(r["sources_url"])})
    keep.sort(key=lambda x: (x["date"], str(x["id"])), reverse=True)
    return {"incidents": keep, "prev": dict(prev), "prev_all": prev_all, "total": len(rows), "from": str(start)}, missed


def check(new, old):
    n = len(new["incidents"])
    if new["total"] < 4000 or n < 150 or new["total"] < 0.9 * old.get("total", 0):
        raise RuntimeError(f"EuRepoC's file looks incomplete: {new['total']} rows, {n} recent. Nothing changed.")


def download():
    """Press the download button that EuRepoC offers for its latest data."""
    import openpyxl
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p, tempfile.TemporaryDirectory() as tmp:
        b = p.chromium.launch(channel="chrome")
        page = b.new_context(accept_downloads=True).new_page()
        page.goto(TABLE, timeout=90000)
        for _ in range(12):
            page.wait_for_timeout(5000)
            f = next((f for f in page.frames if f.get_by_text("Download filtered data").count()), None)
            if f:
                break
        else:
            raise RuntimeError("EuRepoC's download button did not appear")
        with page.expect_download(timeout=90000) as d:
            f.get_by_text("Download filtered data").click()
        d.value.save_as(tmp + "/f.xlsx")
        raw = Path(tmp, "f.xlsx").read_bytes()
        b.close()
    it = openpyxl.load_workbook(io.BytesIO(raw), read_only=True).worksheets[0].iter_rows(values_only=True)
    head = [str(h) for h in next(it)]
    return [dict(zip(head, r)) for r in it]


def flaws(raw, today):
    v = json.loads(raw)["vulnerabilities"]
    if len(v) < 1000:
        raise RuntimeError("CISA's list looks incomplete")
    since = str(today - timedelta(days=30))
    v = sorted((x for x in v if x["dateAdded"] >= since and re.fullmatch(r"CVE-\d{4}-\d{4,}", x["cveID"])), key=lambda x: x["dateAdded"], reverse=True)
    return {"count": len(v), "items": [{"id": x["cveID"], "date": x["dateAdded"], "who": src.tidy(x["vendorProject"]), "what": src.tidy(x["product"]),
            "name": src.tidy(x["vulnerabilityName"]), "ransom": x.get("knownRansomwareCampaignUse") == "Known"} for x in v[:60]]}


def main():
    now = datetime.now(timezone.utc).replace(microsecond=0)
    today = now.date()
    stamp = now.isoformat().replace("+00:00", "Z")
    countries = json.loads((ROOT / "config/cyber_countries.json").read_text("utf-8"))
    old = json.loads(OUT.read_text("utf-8")) if OUT.exists() else {}
    data = dict(old)
    data["countries"] = {c["id"]: [c["name"], c["region"]] for c in countries}
    errors = []
    try:
        data["flaws"] = {**flaws(src.get(KEV), today), "updated": stamp}
    except Exception as e:
        errors.append(f"CISA unavailable: {e}")
    last = old.get("fetched")
    if last and now - datetime.fromisoformat(last.replace("Z", "+00:00")) < timedelta(hours=18):
        print("EuRepoC was already downloaded in the last 18 hours, so it was left alone")
    else:
        try:
            new, missed = build(download(), countries, today)
            check(new, old)
            data.update(new, fetched=stamp)
            print(f"{len(new['incidents'])} incidents in 12 months, {new['prev_all']} in the 12 before")
            for k, field in (("types", "type"), ("sectors", "sector")):
                print(k, Counter(x for i in new["incidents"] for x in i[field]).most_common(20))
            print("Not matched to a country:", missed.most_common(40))
        except Exception as e:
            errors.append(f"EuRepoC unavailable: {str(e)[:300]}")
    if data.get("incidents"):
        OUT.parent.mkdir(exist_ok=True)
        OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), "utf-8")
        print("Saved", OUT.stat().st_size, "bytes")
    if errors:
        sys.exit("\n".join(errors))


if __name__ == "__main__":
    main()
