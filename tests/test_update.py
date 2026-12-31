import json, sys, unittest
from collections import defaultdict
from datetime import date
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
import fixture, sources as src, update as u

CFG = json.loads((ROOT / "config/conflicts.json").read_text("utf-8"))
CC = json.loads((ROOT / "config/countries.json").read_text("utf-8"))
TODAY = date(2026, 12, 31)


def rows(**k):
    return u.parse_conflicts(fixture.page(**k), CFG, CC)


class T(unittest.TestCase):
    def test_all_conflicts_read(self):
        r, years, skipped = rows()
        self.assertEqual((len(r), years, skipped), (49, [2025, 2026], 0))
        self.assertEqual({x["id"] for x in r}, {c["id"] for c in CFG})
        by = {x["id"]: x for x in r}
        self.assertEqual((by["ukraine"]["cur"], by["ukraine"]["value"], by["ukraine"]["tier"]), ("57,817", 57817, 3))
        self.assertEqual(by["sri-lanka"]["value"], 26)
        self.assertEqual(by["png"]["label"], "Papua New Guinea")
        self.assertEqual(by["iran-internal"]["cur"], "7,060+")
        u.check(r)

    def test_name_after_an_empty_bullet(self):
        html = fixture.page().replace('<li><a href="#">Ethnic conflict in Ghana</a>', '<li></li><li><a href="#">Ethnic conflict in Ghana</a>')
        r, *_ = u.parse_conflicts(html, CFG, CC)
        self.assertEqual([x["label"] for x in r if x["since"] == "1957"], ["Ghana"])

    def test_new_year_columns(self):
        r, years, _ = rows(years=(2026, 2027))
        self.assertEqual(years, [2026, 2027])
        self.assertEqual(u.merge(r, years, {"years": [2025, 2026], "conflicts": [{"id": "ukraine", "value": 1, "cur": "1"}]}, TODAY), [])

    def test_new_conflict_is_placed(self):
        r, *_ = rows(extra="\n1|2027|Cuban conflict|0|120|Cuba")
        new = [x for x in r if x.get("auto")]
        self.assertEqual(len(new), 1)
        self.assertTrue(new[0]["points"])

    def test_vandalism_stops_update(self):
        for html in ("", "<p>gone</p>", fixture.page(rows="\n".join(fixture.R.split("\n")[:12]))):
            with self.assertRaises(RuntimeError):
                u.check(u.parse_conflicts(html, CFG, CC)[0])

    def test_jump_held_one_day_then_shown(self):
        old = {"years": [2025, 2026], "conflicts": rows()[0]}
        bad = fixture.R.replace("57,817", "578,170").replace("10,594", "10,650")
        r, y, _ = rows(rows=bad)
        log = u.merge(r, y, old, TODAY)
        k = next(x for x in r if x["id"] == "ukraine")
        self.assertEqual((k["cur"], k["pending"]), ("57,817", "578,170"))
        self.assertEqual([c["id"] for c in log], ["myanmar"])
        r2, y, _ = rows(rows=bad)
        u.merge(r2, y, {"years": y, "conflicts": r}, TODAY)
        self.assertEqual(next(x for x in r2 if x["id"] == "ukraine")["cur"], "578,170")

    def test_news(self):
        n = u.parse_news(fixture.NEWS, TODAY)
        self.assertEqual(len(n), 5)
        self.assertEqual(n[1]["topic"], "Houthi–Saudi conflict")
        self.assertTrue(n[1]["text"].endswith("to 37 people killed."))
        self.assertEqual([s["name"] for s in n[1]["sources"]], ["Al Jazeera", "Reuters"])

    def test_figure_keeps_its_citation(self):
        self.assertEqual(rows()[0][0]["refs"], [{"name": "ACLED Explorer", "url": "https://acleddata.com/explorer/"}])

    def test_ucdp_file_choice(self):
        p = " ".join(f"/downloads/candidateged/GEDEvent_v{x}.csv" for x in ("25_01_25_12", "26_0_11", "26_0_10", "26_01_26_09", "26_01_26_06", "26_0_8"))
        self.assertEqual(src.ucdp_files(p), (2026, ["GEDEvent_v26_01_26_09.csv", "GEDEvent_v26_0_10.csv", "GEDEvent_v26_0_11.csv"], 11))

    def test_ucdp_totals(self):
        head = "id,code_status,country,best,low,high,date_start,source_office,where_coordinates\n"
        body = "".join(f"{i},Clear,Sudan,2,1,3,2026-0{1 + i % 9}-01 00:00:00.000,Reuters;AP,El Fasher\n" for i in range(60))
        body += "900,Check deaths,Sudan,500,1,900,2026-01-01,AP,X\n901,Clear,Myanmar (Burma),7,7,7,2026-02-01,AFP,Y\n902,Clear,Kenya,40,4,4,2026-02-01,AFP,Y\n"
        by, extra = src.ucdp_totals([head + body, head + "1,Clear,Sudan,2,1,3,2026-01-01,AP,dup\n"], 2026, CFG)
        self.assertEqual((by["sudan"]["best"], by["sudan"]["low"], by["sudan"]["high"]), (120, 60, 180))
        self.assertEqual(by["myanmar"]["best"], 7)
        self.assertEqual(by["sudan"]["recent"][0]["by"], "Reuters")
        self.assertEqual(extra, [{"country": "Kenya", "deaths": 40}])
        with self.assertRaises(RuntimeError):
            src.ucdp_totals(["a,b\n1,2\n"], 2026, CFG)

    def test_feeds(self):
        ids = src.matcher(CFG)
        item = "<item><title>{}</title><link>https://x.org/v</link><guid>https://x.org/{}</guid><pubDate>{}</pubDate></item>"
        now, ago = "Tue, 29 Dec 2026 12:00:00 +0000", "Tue, 01 Dec 2026 12:00:00 +0000"
        xml = "<rss><channel>" + item.format("Escalating violence forces thousands to flee in Sudan", 1, now) + item.format("Sudan: Livelihoods snapshot", 2, now) + item.format("Fighting in Yemen", 3, ago) + "</channel></rss>"
        self.assertEqual([n["sources"][0]["url"] for n in src.feed("ReliefWeb", xml, ids, date(2026, 12, 24))], ["https://x.org/1"])
        self.assertEqual(len(src.feed("UN News", xml, ids, date(2026, 12, 24))), 2)

    def test_headline_matching(self):
        ids = src.matcher(CFG)
        self.assertEqual(ids("Troops killed in Nigeria"), ["nigeria"])
        self.assertEqual(ids("Niger army says 12 killed"), ["sahel"])
        self.assertEqual(ids("Clashes in Papua New Guinea"), ["png"])
        self.assertEqual(ids("Famine projected in South Sudan"), ["sudan"])

    def test_gdelt_keeps_named_outlets_only(self):
        arts = [{"url": "https://www.reuters.com/a", "title": "Reuters | Drone strike kills 10 in Sudan , army says", "domain": "reuters.com", "seendate": "20261230T010000Z"},
                {"url": "https://spam.example/a", "title": "Sudan attack", "domain": "spam.example", "seendate": "20261230T010000Z"},
                {"url": "https://www.bbc.com/b", "title": "Sudan wins football cup", "domain": "bbc.com", "seendate": "20261230T010000Z"},
                {"url": "https://www.bbc.com/c", "title": "Nigerian pilot dies after plane crash", "domain": "bbc.com", "seendate": "20261230T010000Z"},
                {"url": "javascript:x", "title": "Sudan attack", "domain": "apnews.com", "seendate": "20261230T010000Z"}]
        got = src.gdelt_items(json.dumps({"articles": arts}), src.matcher(CFG), {"reuters.com": "Reuters", "bbc.com": "BBC", "apnews.com": "AP"}, defaultdict(set))
        self.assertEqual([(g["date"], g["text"]) for g in got], [("2026-12-30", "Drone strike kills 10 in Sudan, army says")])

    def test_wikipedia_alone_is_refused(self):
        def down(*a, **k):
            raise OSError("down")
        keep, src.get = src.get, down
        sleep, src.time.sleep = src.time.sleep, lambda s: None
        try:
            with self.assertRaises(RuntimeError):
                u.gather(CFG, {}, TODAY, [])
        finally:
            src.get, src.time.sleep = keep, sleep


if __name__ == "__main__":
    unittest.main()
