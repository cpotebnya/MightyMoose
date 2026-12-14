# Mighty Moose Hockey

Website for the Mighty Moose, a beer league hockey team in Seattle, WA, playing in the Kraken Hockey League.

It's a single static page with no build step:

- `index.html`: the whole site (styles and script included)
- `moose.png`: team logo
- `jerseys.jpg`: home and away jersey photo

## Schedule (automatic)

`schedule.json` is filled from our team page on the [Kraken Hockey League site](https://krakenhockeyleague.com/schedule/?team=19442) by `scripts/scrape_schedule.py`. The **Update schedule** GitHub Action runs it every morning and commits any changes; the site reads `schedule.json` for the next-game strip, the schedule and final scores.

Run it by hand from the Actions tab (Update schedule → Run workflow), or locally:

```
pip install beautifulsoup4
python scripts/scrape_schedule.py
```

If the league changes its page layout the script exits with an error and leaves the old `schedule.json` alone.

## Roster

The roster lives in the `players` array near the bottom of `index.html`.

## Hosting

Since it's plain static files, GitHub Pages works out of the box: Settings → Pages → Deploy from branch → `main` / root.
