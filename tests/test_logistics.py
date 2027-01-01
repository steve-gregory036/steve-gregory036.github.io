import sys, unittest
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import logistics as g

REAL = [("land", "Rheinmetall's Mission Master SP UGV Clears Safety Test for U.S. Army Contested Resupply Program"),
        ("air", "Army eyeing new autonomous, runway-independent drones for tactical resupply missions"),
        ("sea", "U.S. Army Deploys Saronic Marauder USV for Maritime Logistics Test"),
        ("sea", "US Marines Train on Semi-Submersible Supply Drone in Okinawa"),
        ("land", "Ukrainian army ground drones now run most front-line supply missions")]
REAL += [("sustain", "US Army's Giant Metal 3D Printer Team Turns to Helicopter Parts"), ("sustain", "Hybrid Microgrid Cuts Generator Runtime in Army Exercise")]
NOT = ["Brazilian platform flagged tankers over the Caribbean before the Cuba strike by drone aircraft of the navy",
       "UK selects Anduril to build combat drones for army Apache helicopters", "Navy awards contract for ship repair at Norfolk", "Amazon opens robotic warehouse in Ohio"]


class Test(unittest.TestCase):
    def test_sorting(self):
        for d, t in REAL:
            self.assertTrue(g.wanted(t, ""), t)
            self.assertEqual(g.domain(t), d, t)
        for t in NOT:
            self.assertFalse(g.wanted(t, ""), t)

    def test_merge_and_feed(self):
        xml = "<rss><channel><item><title>%s</title><link>https://a.com/1</link><pubDate>Fri, 18 Dec 2026 10:00:00 GMT</pubDate></item></channel></rss>" % REAL[2][1]
        got, seen = g.items("A", xml, date(2026, 12, 1))
        self.assertEqual((len(got), seen), (1, 1))
        self.assertEqual(len(g.merge(got, [dict(got[0], url="https://b.com/2")], date(2026, 12, 1))), 1)
        self.assertEqual(g.merge(got, [], date(2026, 12, 20)), [])


if __name__ == "__main__":
    unittest.main()
