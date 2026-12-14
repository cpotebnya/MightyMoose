"""Pull the Mighty Moose schedule from krakenhockeyleague.com into schedule.json.

Usage: python scripts/scrape_schedule.py [--html saved_page.html]

The league site lists each game as a row holding two team links (/team/{id}/home),
a time or "N - N FINAL" score with an arena link (/arena/{id}), and a game link
(/game/{id}/preview or /summary). The home team is the one listed on the right.
"""
import argparse, json, re, sys, urllib.request
from datetime import datetime, timezone
from pathlib import Path
from bs4 import BeautifulSoup

TEAM_ID = "19442"
BASE = "https://krakenhockeyleague.com"
URL = f"{BASE}/schedule/?team={TEAM_ID}"
OUT = Path(__file__).resolve().parent.parent / "schedule.json"
UA = "MightyMooseScheduleBot/1.0 (+https://github.com/cpotebnya/MightyMoose)"

GAME_RE = re.compile(r"/game/(\d+)/(preview|summary)")
TEAM_RE = re.compile(r"/team/(\d+)/")
DATE_RES = [
    (re.compile(r"\b(\d{1,2}/\d{1,2}/\d{4})\b"), "%m/%d/%Y"),
    (re.compile(r"\b([A-Z][a-z]{2} \d{1,2}, \d{4})\b"), "%b %d, %Y"),
]
TIME_RE = re.compile(r"\b(\d{1,2}:\d{2}\s*[AP]M)\b", re.I)
SCORE_RE = re.compile(r"\b(\d+)\s*-\s*(\d+)\s*(FINAL\S*)", re.I)


def fetch():
    req = urllib.request.Request(URL, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def find_date(text):
    for rx, fmt in DATE_RES:
        m = rx.search(text)
        if m:
            return datetime.strptime(m.group(1), fmt).date().isoformat()
    return None


def row_for(link):
    """Smallest ancestor holding two distinct team links."""
    el = link
    while el is not None and el.name not in ("body", "html"):
        ids = {TEAM_RE.search(a["href"]).group(1) for a in el.find_all("a", href=TEAM_RE)}
        if len(ids) >= 2:
            return el
        el = el.parent
    return None


def date_before(row):
    """Date header that precedes a row when the row itself carries none."""
    for prev in row.find_all_previous(string=True, limit=400):
        d = find_date(prev.strip())
        if d:
            return d
    return None


def parse(html):
    soup = BeautifulSoup(html, "html.parser")
    games = {}
    for link in soup.find_all("a", href=GAME_RE):
        gid = GAME_RE.search(link["href"]).group(1)
        if gid in games:
            continue
        row = row_for(link)
        if row is None:
            continue
        teams, seen = [], set()
        for a in row.find_all("a", href=TEAM_RE):
            tid = TEAM_RE.search(a["href"]).group(1)
            name = a.get_text(" ", strip=True)
            if tid in seen or not name:
                continue
            seen.add(tid)
            teams.append((tid, name))
        if len(teams) < 2 or TEAM_ID not in {t for t, _ in teams}:
            continue
        (away_id, away), (home_id, home) = teams[0], teams[1]
        text = row.get_text(" ", strip=True)
        arena = row.find("a", href=re.compile(r"/arena/\d+"))
        score = SCORE_RE.search(text)
        time = TIME_RE.search(text)
        is_home = home_id == TEAM_ID
        g = {
            "id": gid,
            "date": find_date(text) or date_before(row),
            "time": time.group(1).upper().replace("  ", " ") if time else None,
            "home": is_home,
            "opponent": away if is_home else home,
            "rink": arena.get_text(" ", strip=True) if arena else None,
            "url": BASE + link["href"],
        }
        if score:
            a, h = int(score.group(1)), int(score.group(2))
            us, them = (h, a) if is_home else (a, h)
            g.update(us=us, them=them, final=score.group(3).upper())
        games[gid] = g
    out = [g for g in games.values() if g["date"]]
    out.sort(key=lambda g: (g["date"], g["time"] or ""))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--html", help="parse a saved page instead of fetching")
    args = ap.parse_args()
    html = Path(args.html).read_text() if args.html else fetch()
    games = parse(html)
    if not games:
        sys.exit("No games found: the league page layout may have changed. Keeping the old schedule.json.")
    old = json.loads(OUT.read_text()).get("games") if OUT.exists() else None
    if old == games:
        print(f"No changes ({len(games)} games).")
        return
    OUT.write_text(json.dumps({
        "source": URL,
        "updated": datetime.now(timezone.utc).isoformat(timespec="minutes"),
        "games": games,
    }, indent=2) + "\n")
    print(f"Wrote {len(games)} games to {OUT.name}.")


if __name__ == "__main__":
    main()
