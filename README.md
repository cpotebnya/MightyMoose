# Mighty Moose Hockey

Website for the Mighty Moose, a beer league hockey team in Seattle, WA, playing in the Kraken Hockey League.

It's a single static page with no build step:

- `index.html`: the whole site (styles and script included)
- `moose.png`: team logo
- `jerseys.jpg`: home and away jersey photo

## League data (automatic)

`scripts/scrape_league.py` reads three pages on the [Kraken Hockey League site](https://krakenhockeyleague.com/team/19442/schedule):

| Page | Saved to | Used for |
|---|---|---|
| `/team/19442/schedule` | `schedule.json` | Next game, schedule, results, record |
| `/team/19442/stats` | `team.json` | Roster cards, skater and goalie stats, team leaders |
| `/standings` | `team.json` | Our division's standings table (found by our team link, so it follows us if we change divisions) |

The **Update schedule and stats** GitHub Action runs it every morning and commits any changes. Run it by hand from the Actions tab, or locally:

```
pip install beautifulsoup4
python scripts/scrape_league.py
```

If one page can't be read (say the league changes its layout), the others still update, the old data for that part is kept, and the run is marked as failed so GitHub emails you.

## Making changes and deploying

- Work on a branch and open a pull request into `main`. The **CI** workflow runs the scraper tests (`tests/`, using saved copies of the league pages in `tests/fixtures/`) and checks the site files and JSON.
- Merging the PR deploys the site to GitHub Pages via the **Deploy site** workflow. It publishes only the site files (`index.html`, images, `schedule.json`, `team.json`).
- The daily data update commits straight to `main` and then deploys, so new scores and stats go live without a PR.

Run the tests locally with:

```
pip install beautifulsoup4
python -m unittest discover -s tests -v
```

One-time setup: in the repo's Settings → Pages, set **Source** to **GitHub Actions**.
