import json, sys, unittest
from datetime import date
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import shipping as s


class Shipping(unittest.TestCase):
    def test_tags(self):
        for title, want in {"Somali pirates hijack a fishing vessel": "piracy", "Tanker struck by projectile off Oman": "attack",
                            "Container ship runs aground near Antwerp": "accident", "Panama Canal to auction 66 transit slots": "lanes",
                            "Maersk raises profit outlook": "company", "Which one should you read": None,
                            "ONE orders ten ships": "company", "Sponsored: Maersk podcast": None}.items():
            self.assertEqual(s.tag(title), want, title)

    def test_headlines_keep_recent_secure_links(self):
        item = lambda d, u: f"<item><title>Maersk returns to Suez</title><link>{u}</link><pubDate>{d}</pubDate></item>"
        xml = "<rss><channel>" + item("Fri, 01 Jan 2027 10:00:00 +0000", "https://a.test/1?utm_source=x") \
            + item("Fri, 01 Jan 2021 10:00:00 +0000", "https://a.test/2") + item("Fri, 01 Jan 2027 10:00:00 +0000", "javascript:x") + "</channel></rss>"
        got, seen = s.headlines("A", xml, date(2026, 12, 1))
        self.assertEqual((seen, [x["url"] for x in got]), (3, ["https://a.test/1"]))

    def test_traffic(self):
        raw = lambda y, n, k: json.dumps({"features": [{"attributes": {"date": f"{y}-12-{d}", "portname": "P", "n_total": n}} for d in range(21, 21 + k)]})
        got = s.passages({"P": [1, 2]}, s.rows(raw(2026, 5, 7)), s.rows(raw(2025, 10, 7)))
        self.assertEqual(got, {"to": "2026-12-27", "yearTo": "2025-12-27", "list": [{"name": "P", "at": [1, 2], "now": 5, "year": 10}]})
        with self.assertRaises(RuntimeError):
            s.passages({"P": [1, 2]}, s.rows(raw(2026, 5, 3)), s.rows(raw(2025, 10, 7)))
        self.assertEqual(s.year_back("2028-02-29"), "2027-02-28")

    def test_reports_skip_known_and_bad_ones(self):
        rec = lambda **k: {"reference": "2027-1", "date": "2027-01-01", "latitude": 1.0, "longitude": 104.0, "description": "Robbers boarded", "victim": "Tanker", **k}
        raw = json.dumps({"asam": [rec(), rec(reference="2", latitude=None), rec(reference="3", latitude=24.67, longitude=56.73), rec(reference="4", date="2020-01-01")]})
        got = s.asam(raw, [{"at": [56.7, 24.6], "date": "2026-12-31"}], date(2026, 12, 1))
        self.assertEqual([(x["id"], x["type"], x["region"]) for x in got], [("nga-20271", "piracy", "Asia-Pacific")])

    def test_off_topic_headlines_are_dropped(self):
        for title, source in [("China Studying 6th Generation Carrier Fighter", "USNI News"), ("Carriers Are Pulling Trucks Away From Los Angeles", "FreightWaves"),
                              ("US, Israel Resume Major Strikes in Joint Operation ‘True Alliance’", "The Defense Post"), ("Authorities Seize Cocaine at Port", "gCaptain")]:
            self.assertFalse(s.wanted(title, source), title)
        self.assertTrue(s.wanted("SSA Panama terminal handles record containers", "FreightWaves"))
        self.assertEqual(s.tag("Four vessels struck off Iraq and in Strait of Hormuz"), "attack")

    def test_atom_feed(self):
        xml = '<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Collision of two ships</title><link href="https://a.test/1"/><updated>2027-01-01T09:00:00Z</updated></entry></feed>'
        self.assertEqual(s.headlines("A", xml, date(2026, 12, 1))[0][0]["date"], "2027-01-01")

    def test_hazards_keep_serious_recent_ones(self):
        a = {"eventid": 1, "eventtype": "TC", "eventname": "ANA-27", "alertlevel": "RED", "fromdate": 1798761600000, "lat": -18, "long": 150, "country": "Australia"}
        got = s.hazards(json.dumps({"features": [{"attributes": a}, {"attributes": {**a, "alertlevel": "GREEN"}}, {"attributes": {**a, "lat": None}}]}), date(2026, 12, 1))
        self.assertEqual([(x["title"], x["region"]) for x in got], [("Tropical cyclone ANA-27", "Asia-Pacific")])

    def test_world_news_keeps_named_outlets(self):
        art = lambda d, t: {"domain": d, "title": t, "url": f"https://{d}/x", "seendate": "20270101T090000Z"}
        got = s.world_news(json.dumps({"articles": [art("www.reuters.com", "Tanker attacked near Hormuz"), art("blog.test", "Tanker attacked"), art("reuters.com", "Shark attack at beach")]}), {"reuters.com": "Reuters"})
        self.assertEqual([x["source"] for x in got], ["Reuters"])

    def test_lanes(self):
        lanes = json.loads((ROOT / "site/shipping-tracker/lanes.json").read_text())["lanes"]
        self.assertEqual({x["name"] for x in lanes}, set(json.loads((ROOT / "config/shipping.json").read_text())["passages"]))
        for x in lanes:
            self.assertRegex(x["id"], r"^[a-z-]+$")
            self.assertTrue(x["control"] and x["why"] and x["risks"] and x["time"] and x["sources"])

    def test_page_lists_every_feed(self):
        shown = json.loads((ROOT / "site/shipping-tracker/sources.json").read_text())["feeds"]
        self.assertEqual({x["name"]: x["url"] for x in shown}, json.loads((ROOT / "config/shipping.json").read_text())["feeds"])

    def test_reviewed_list(self):
        d = json.loads((ROOT / "site/shipping-tracker/incidents.json").read_text())
        ids = [x["id"] for x in d["incidents"]]
        self.assertEqual(len(ids), len(set(ids)))
        for x in d["incidents"] + d["brief"]:
            self.assertTrue(x["sources"] and all(u["url"].startswith("https://") for u in x["sources"]))
        for x in d["incidents"]:
            self.assertIn(x["type"], ("attack", "piracy", "accident", "disruption"))
            self.assertTrue(-180 <= x["at"][0] <= 180 and -90 <= x["at"][1] <= 90)
            date.fromisoformat(x["date"])
            self.assertEqual(x["region"], s.region(*x["at"]), x["title"])


if __name__ == "__main__":
    unittest.main()
