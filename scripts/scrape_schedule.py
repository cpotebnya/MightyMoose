"""Pull the Mighty Moose schedule and results from krakenhockeyleague.com into schedule.json.

Usage: python scripts/scrape_schedule.py [--html saved_page.html]

Source: our team schedule page, which has a table per month (headed e.g.
"December 2026") with the columns:
  # | Date | Time | Arena | H/A | Opponent | Result | Score | Status
Dates look like "Sun, Dec 20" (no year), H/A is HOME or AWAY, Result is W/L/T,
and Score is written winner-first (a 2-1 loss means we scored 1).
"""
import argparse, json, re, sys, urllib.request
from datetime import date, datetime, timezone
from pathlib import Path
from bs4 import BeautifulSoup

TEAM_ID = "19442"
BASE = "https://krakenhockeyleague.com"
URL = f"{BASE}/team/{TEAM_ID}/schedule"
OUT = Path(__file__).resolve().parent.parent / "schedule.json"
UA = "MightyMooseScheduleBot/1.0 (+https://github.com/cpotebnya/MightyMoose)"

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
HEADING_RE = re.compile(r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{4})\b")
DAY_RE = re.compile(r"([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2})(?:,\s*(\d{4}))?")
SCORE_RE = re.compile(r"(\d+)\s*-\s*(\d+)")
GAME_RE = re.compile(r"/game/(\d+)/")


def fetch():
    req = urllib.request.Request(URL, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def clean(el):
    return el.get_text(" ", strip=True) if el else ""


def heading_year(table):
    """Year from the nearest "Month YYYY" heading above the table."""
    for s in table.find_all_previous(string=HEADING_RE, limit=1):
        return int(HEADING_RE.search(s).group(2))
    return None


def guess_year(month, today=None):
    """Fallback: the season runs Sep-Apr, so fall months belong to the season's first year."""
    today = today or date.today()
    start = today.year if today.month >= 8 else today.year - 1
    return start if month >= 8 else start + 1


def parse_date(text, year_hint):
    text = text.split(",", 1)[-1] if re.match(r"^[A-Za-z]{3,}\.?,", text) else text
    m = DAY_RE.search(text)
    if not m or m.group(1).lower()[:3] not in MONTHS:
        return None
    month, day = MONTHS[m.group(1).lower()[:3]], int(m.group(2))
    year = int(m.group(3)) if m.group(3) else (year_hint or guess_year(month))
    return date(year, month, day).isoformat()


def parse(html):
    soup = BeautifulSoup(html, "html.parser")
    games = []
    for table in soup.find_all("table"):
        head = table.find("tr")
        if not head:
            continue
        cols = [clean(c).lower() for c in head.find_all(["th", "td"])]
        if "opponent" not in cols or "date" not in cols:
            continue
        ix = {name: cols.index(name) for name in cols}
        year = heading_year(table)
        for tr in table.find_all("tr")[1:]:
            cells = tr.find_all(["td", "th"])
            if len(cells) < len(cols):
                continue
            cell = lambda name: cells[ix[name]] if name in ix else None
            d = parse_date(clean(cell("date")), year)
            opp = clean(cell("opponent"))
            if not d or not opp:
                continue
            ha = clean(cell("h/a")).upper()
            link = tr.find("a", href=GAME_RE)
            g = {
                "id": GAME_RE.search(link["href"]).group(1) if link else f"{d}-{opp}",
                "date": d,
                "time": clean(cell("time")).upper() or None,
                "home": ha.startswith("H"),
                "opponent": opp,
                "rink": clean(cell("arena")) or None,
                "url": BASE + link["href"] if link else URL,
            }
            result = clean(cell("result")).upper()[:1]
            score = SCORE_RE.search(clean(cell("score")))
            if result in ("W", "L", "T") and score:
                hi, lo = sorted(map(int, score.groups()), reverse=True)
                g["result"] = result
                g["us"], g["them"] = (lo, hi) if result == "L" else (hi, lo)
            status = clean(cell("status"))
            if status and status.lower() not in ("preview", "final"):
                g["status"] = status
            games.append(g)
    games.sort(key=lambda g: (g["date"], g["time"] or ""))
    return games


def record(games):
    r = {"W": 0, "L": 0, "T": 0}
    for g in games:
        if g.get("result") in r:
            r[g["result"]] += 1
    r["GF"] = sum(g.get("us", 0) for g in games)
    r["GA"] = sum(g.get("them", 0) for g in games)
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--html", help="parse a saved page instead of fetching")
    args = ap.parse_args()
    html = Path(args.html).read_text() if args.html else fetch()
    games = parse(html)
    if not games:
        sys.exit("No games found: the league page layout may have changed. Keeping the old schedule.json.")
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    if old.get("games") == games and old.get("source") == URL:
        print(f"No changes ({len(games)} games).")
        return
    OUT.write_text(json.dumps({
        "source": URL,
        "updated": datetime.now(timezone.utc).isoformat(timespec="minutes"),
        "record": record(games),
        "games": games,
    }, indent=2) + "\n")
    r = record(games)
    print(f"Wrote {len(games)} games ({r['W']}-{r['L']}-{r['T']}) to {OUT.name}.")


if __name__ == "__main__":
    main()
