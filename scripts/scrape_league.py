"""Pull the Mighty Moose schedule, results, player stats and division standings
from krakenhockeyleague.com.

Usage: python scripts/scrape_league.py

Writes schedule.json (games + record) and team.json (skater and goalie stats,
division standings). Each part is kept as-is if its page can't be read.

Schedule page notes:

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
STATS_URL = f"{BASE}/team/{TEAM_ID}/stats"
STANDINGS_URL = f"{BASE}/standings"
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "schedule.json"
TEAM_OUT = ROOT / "team.json"
UA = "MightyMooseScheduleBot/1.0 (+https://github.com/cpotebnya/MightyMoose)"

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
HEADING_RE = re.compile(r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{4})\b")
DAY_RE = re.compile(r"([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2})(?:,\s*(\d{4}))?")
SCORE_RE = re.compile(r"(\d+)\s*-\s*(\d+)")
GAME_RE = re.compile(r"/game/(\d+)/")
TEAM_RE = re.compile(r"/team/(\d+)/")


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def clean(el):
    """Text of an element. For a table cell, only the cell's own text: some league
    pages leave <td> unclosed, so the parser nests each following cell inside it."""
    if not el:
        return ""
    if el.name not in ("td", "th"):
        return el.get_text(" ", strip=True)
    parts = [t for t in el.find_all(string=True) if t.find_parent(["td", "th"]) is el]
    return " ".join(" ".join(parts).split())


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


PLAYER_RE = re.compile(r"/player/(\d+)/")
HEAD_TAGS = ["h1", "h2", "h3", "h4", "h5", "h6", "caption"]
KEYS = {"#": "num", "player": "name", "team": "team", "sv%": "svp", "pts%": "ptsp"}


def num(text):
    t = text.strip()
    if re.fullmatch(r"-?\d+", t):
        return int(t)
    if re.fullmatch(r"-?\d*\.\d+", t):
        return float(t)
    return t


def read_tables(soup):
    """Yield (heading, keys, rows) for each table; rows are (dict, <tr>)."""
    for table in soup.find_all("table"):
        head = table.find("tr")
        if not head:
            continue
        keys = [KEYS.get(clean(c).lower(), clean(c).lower()) for c in head.find_all(["th", "td"])]
        cap = table.find("caption") or table.find_previous(HEAD_TAGS)
        heading = clean(cap)
        rows = []
        for tr in table.find_all("tr")[1:]:
            cells = tr.find_all(["td", "th"])
            if len(cells) < len(keys):
                continue
            rows.append(({k: num(clean(c)) for k, c in zip(keys, cells) if k}, tr))
        yield heading, keys, rows


def parse_stats(html):
    soup = BeautifulSoup(html, "html.parser")
    skaters, goalies = [], []
    for heading, keys, rows in read_tables(soup):
        if "name" not in keys:
            continue
        target = goalies if ("svp" in keys or "gaa" in keys) else skaters if "pts" in keys else None
        if target is None:
            continue
        for row, tr in rows:
            link = tr.find("a", href=PLAYER_RE)
            if not row.get("name"):
                continue
            row["id"] = PLAYER_RE.search(link["href"]).group(1) if link else f"{row.get('num')}-{row['name']}"
            target.append(row)
    if not skaters and not goalies:
        raise ValueError("no stats tables found")
    return skaters, goalies


def parse_division(html):
    """The standings table that lists our team, with its division heading."""
    soup = BeautifulSoup(html, "html.parser")
    for heading, keys, rows in read_tables(soup):
        if "team" not in keys:
            continue
        ids = [(tr.find("a", href=TEAM_RE) or {}).get("href", "") for _, tr in rows]
        if not any(f"/team/{TEAM_ID}/" in h for h in ids):
            continue
        teams = []
        for (row, tr), href in zip(rows, ids):
            m = TEAM_RE.search(href)
            row["id"] = m.group(1) if m else None
            row["us"] = row["id"] == TEAM_ID
            teams.append(row)
        name = heading
        if not re.search(r"division", name, re.I):
            prev = tr.find_parent("table").find_previous(string=re.compile(r"Division\s+\S+"))
            name = clean_str(prev) if prev else heading
        return {"name": name, "teams": teams}
    raise ValueError("our team wasn't found in any standings table")


def clean_str(s):
    m = re.search(r"Division\s+\S+", s)
    return m.group(0) if m else s.strip()


def write_json(path, data, keys):
    """Write only when the data (ignoring the timestamp) changed."""
    old = json.loads(path.read_text()) if path.exists() else {}
    if all(old.get(k) == data.get(k) for k in keys):
        return False
    data["updated"] = datetime.now(timezone.utc).isoformat(timespec="minutes")
    path.write_text(json.dumps(data, indent=2) + "\n")
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--schedule-html", help="parse saved pages instead of fetching (for testing)")
    ap.add_argument("--stats-html")
    ap.add_argument("--standings-html")
    args = ap.parse_args()
    get = lambda saved, url: Path(saved).read_text() if saved else fetch(url)
    failed = []

    try:
        games = parse(get(args.schedule_html, URL))
        if not games:
            raise ValueError("no games found")
        changed = write_json(OUT, {"source": URL, "record": record(games), "games": games}, ["source", "games"])
        r = record(games)
        print(f"Schedule: {len(games)} games ({r['W']}-{r['L']}-{r['T']}){'' if changed else ', no changes'}.")
    except Exception as e:
        failed.append(f"schedule ({e})")

    team = json.loads(TEAM_OUT.read_text()) if TEAM_OUT.exists() else {}
    team.pop("updated", None)
    before = json.dumps(team, sort_keys=True)
    try:
        team["skaters"], team["goalies"] = parse_stats(get(args.stats_html, STATS_URL))
        print(f"Stats: {len(team['skaters'])} skaters, {len(team['goalies'])} goalies.")
    except Exception as e:
        failed.append(f"stats ({e})")
    try:
        team["division"] = parse_division(get(args.standings_html, STANDINGS_URL))
        print(f"Division: {team['division']['name']}, {len(team['division']['teams'])} teams.")
    except Exception as e:
        failed.append(f"standings ({e})")
    if json.dumps(team, sort_keys=True) != before:
        team["updated"] = datetime.now(timezone.utc).isoformat(timespec="minutes")
        TEAM_OUT.write_text(json.dumps(team, indent=2) + "\n")
        print("team.json updated.")

    if failed:
        sys.exit("Couldn't read: " + "; ".join(failed) + ". The league page layout may have changed; old data kept.")


if __name__ == "__main__":
    main()
