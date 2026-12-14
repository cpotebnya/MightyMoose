# Mighty Moose Hockey

Website for the Mighty Moose, a beer league hockey team in Seattle, WA, playing in the Kraken Hockey League.

It's a single static page with no build step:

- `index.html`: the whole site (styles and script included)
- `moose.png`: team logo
- `jerseys.jpg`: home and away jersey photo

## Updating

The schedule and roster live as two arrays near the bottom of `index.html` (`games` and `players`). Edit those and the "Next game" strip, schedule and roster cards update automatically.

## Hosting

Since it's plain static files, GitHub Pages works out of the box: Settings → Pages → Deploy from branch → `main` / root.
