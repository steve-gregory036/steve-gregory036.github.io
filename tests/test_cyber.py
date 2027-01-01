import json, sys, unittest
from datetime import date
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import cyber as c

CC = json.loads((ROOT / "config/cyber_countries.json").read_text("utf-8"))
TODAY = date(2027, 1, 1)


def row(**k):
    return {"ID": 1, "name": "X breached Y", "start_date": "2026-12-07", "incident_type": "Data theft; Hijacking with Misuse", "receiver_country": "Australia",
            "receiver_category": "Critical infrastructure; Critical infrastructure", "initiator_country": "Not available", "sources_url": "https://www.abc.net.au/a; https://t.me/gang; http://x.org", **k}


class T(unittest.TestCase):
    def test_incident(self):
        d, missed = c.build([row(), row(start_date="2025-06-01"), row(start_date="2020-01-01"), row(start_date="2027-05-01"), row(start_date=None)], CC, TODAY)
        self.assertEqual((len(d["incidents"]), d["prev_all"], d["prev"]), (1, 1, {"036": 1}))
        i = d["incidents"][0]
        self.assertEqual(i["type"], ["Data stolen", "Systems broken into and misused"])
        self.assertEqual((i["sector"], i["by"], i["in"]), (["Critical infrastructure"], [], ["036"]))
        self.assertEqual(i["links"], [{"name": "abc.net.au", "url": "https://www.abc.net.au/a"}])

    def test_country_names(self):
        d, missed = c.build([row(receiver_country="United States; Korea, Republic of; Narnia", initiator_country="Russia; Iran, Islamic Republic of")], CC, TODAY)
        self.assertEqual(d["incidents"][0]["in"], ["840", "410"])
        self.assertEqual(d["incidents"][0]["by"], ["643", "364"])
        self.assertEqual(dict(missed), {"Narnia": 1})

    def test_joined_labels_and_social_links(self):
        d, _ = c.build([row(receiver_category="Not available - State institutions / political system - Corporate Targets", sources_url="https://x.com/a; https://www.facebook.com/b; https://netflix.com/c")], CC, TODAY)
        self.assertEqual(d["incidents"][0]["sector"], ["Government", "Business"])
        self.assertEqual([l["name"] for l in d["incidents"][0]["links"]], ["netflix.com"])

    def test_bad_files_refused(self):
        with self.assertRaises(RuntimeError):
            c.build([{"a": 1}], CC, TODAY)
        with self.assertRaises(RuntimeError):
            c.check({"total": 100, "incidents": []}, {})

    def test_flaws(self):
        v = [{"cveID": f"CVE-2020-{i:04}", "vendorProject": "A", "product": "B", "vulnerabilityName": "N", "dateAdded": "2022-01-01"} for i in range(1000)]
        v.append({**v[0], "cveID": "CVE-2026-12345", "dateAdded": "2026-12-30", "knownRansomwareCampaignUse": "Known"})
        f = c.flaws(json.dumps({"vulnerabilities": v}), TODAY)
        self.assertEqual((f["count"], f["items"][0]["id"], f["items"][0]["ransom"]), (1, "CVE-2026-12345", True))
