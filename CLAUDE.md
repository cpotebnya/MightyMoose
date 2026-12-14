# Working in this repo

- Never push to `main`. Make changes on a new branch, push it, and open a pull request into `main`.
- Merging a PR into `main` deploys the site to our DigitalOcean droplet over SSH/rsync (`.github/workflows/deploy.yml`).
- The only direct commits to `main` are the daily data updates (`schedule.json`, `team.json`) made by the **Update schedule and stats** Action, which then deploys.
- Run the scraper tests before opening a PR: `python -m unittest discover -s tests -v` (needs `beautifulsoup4`).
