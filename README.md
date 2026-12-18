# Mighty Moose Hockey

Website for the Mighty Moose, a beer league hockey team in Seattle, WA, playing in the Kraken Hockey League.

It's a single static page with no build step:

- `index.html`: the whole site (styles and script included)
- `moose.png`: team logo
- `jerseys.jpg`: home and away jersey photo
- `favicon.ico`, `favicon-32.png`, `favicon-192.png`, `apple-touch-icon.png`: browser tab and home screen icons, made from the logo

## Analytics

Google Analytics (GA4, Measurement ID `G-532XEB7PF6`) is loaded from the top of `index.html`. It's skipped on `localhost`, so local testing doesn't count as visits. To change the property, edit `GA_ID` there.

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
- Merging the PR deploys the site to our DigitalOcean droplet via the **Deploy site** workflow, which copies only the site files (`index.html`, images, `schedule.json`, `team.json`) into the web folder over SSH with rsync.
- The daily data update commits straight to `main` and then deploys, so new scores and stats go live without a PR.

Run the tests locally with:

```
pip install beautifulsoup4
python -m unittest discover -s tests -v
```

### One-time droplet setup

1. On the droplet, the site lives in `/var/www/html/MightyMoose`. Make sure the deploy user can write to that folder, and that your web server serves it.
2. Make an SSH key just for deploys (`ssh-keygen -t ed25519 -f mightymoose_deploy -N ""`) and add the `.pub` half to the deploy user's `~/.ssh/authorized_keys`.
3. In GitHub, Settings → Secrets and variables → Actions, add:
   - `DEPLOY_HOST`: droplet IP or hostname
   - `DEPLOY_USER`: the deploy user
   - `DEPLOY_SSH_KEY`: the private key (`mightymoose_deploy`)
   - `DEPLOY_PATH`: only if the site folder moves (defaults to `/var/www/html/MightyMoose`)
   - `DEPLOY_KNOWN_HOSTS`: output of `ssh-keyscan <droplet IP>` (recommended)
   - `DEPLOY_PORT`: only if SSH isn't on port 22

The deploy mirrors the site into `DEPLOY_PATH` and removes anything else in that folder, so use a folder dedicated to this site.
