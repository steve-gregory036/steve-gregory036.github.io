# Lines of Supply

A personal site with a landing page and a conflict tracker that refreshes itself every morning.

- `site/index.html` is the landing page.
- `site/conflict-tracker/` is the tracker. Its `data.json` holds the figures and is rewritten daily.
- `site/logistics-tracker/` is the logistics technology tracker. `brief.json` is the weekly summary, edited by hand. `news.json` is headlines collected daily by `scripts/logistics.py`.
- `site/cyber-tracker/` is the cyber attack tracker, built by `scripts/cyber.py` from EuRepoC (downloaded once a day at most) and CISA.
- `site/shipping-tracker/` is the shipping tracker. `incidents.json` holds reviewed incidents and the summary, edited by hand. `lanes.json` holds the history of each passage and `sources.json` the list of useful sites. `data.json` is rewritten every 12 hours by `scripts/shipping.py` with passage traffic (IMF PortWatch), US NGA reports, GDACS hazards and headlines. News feeds are listed in `config/shipping.json`.
- `config/cyber_countries.json` matches country names to the map and regions.
- `scripts/update.py` reads the conflict list and daily events from Wikipedia, checks the result and writes the data file.
- `scripts/sources.py` adds UCDP's independent death counts, UN News, ReliefWeb and news headlines through GDELT.
- `config/conflicts.json` sets each conflict's label, region, map position, UCDP countries and headline keywords.
- `config/outlets.json` lists the news outlets that may appear.
- `.github/workflows/daily.yml` runs the update at about 5:37 am Brisbane time and publishes the page. A second run at about 5:37 pm refreshes only the shipping tracker.

To refresh by hand: Actions, Daily update, Run workflow.

If the source page looks wrong, or if Wikipedia is the only source that answers, the update stops and the last good version stays online.

Text and data are adapted from Wikipedia under CC BY-SA 4.0. UCDP Candidate Events Dataset (Hegre et al. 2020) is CC BY 4.0. Headlines belong to their publishers. Boundaries are from Natural Earth. EuRepoC incident data in `site/cyber-tracker/data.json` is CC BY-NC 4.0: non-commercial use only, with credit. CISA data is public domain.
