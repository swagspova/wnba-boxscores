#!/usr/bin/env python3
"""
Pull WNBA player season stats (2002-2026, regular season) straight from ESPN's
statistics API and save them to CSV.

Endpoint (the one behind espn.com/wnba/stats):
  https://site.web.api.espn.com/apis/common/v3/sports/basketball/wnba/statistics/byathlete

Writes  player_season_stats_api/player_season_stats_<year>.csv   (one per season)
        player_season_stats_api/player_season_stats_all.csv      (combined)

Install:  pip install requests pandas
Run:      python Code/wnba_player_season_stats_api.py
          python Code/wnba_player_season_stats_api.py --start 2015 --end 2026
          python Code/wnba_player_season_stats_api.py --start 2024 --end 2024 --debug

--debug saves the first raw JSON response per season to <out-dir>/debug_<year>.json.
If a season comes out empty or oddly shaped, send that file over.
"""

import argparse
import json
import os
import time

import pandas as pd
import requests

URL = "https://site.web.api.espn.com/apis/common/v3/sports/basketball/wnba/statistics/byathlete"
REGULAR_SEASON = 2  # ESPN season type: 1=preseason, 2=regular, 3=postseason

session = requests.Session()
session.headers.update({"User-Agent": "Mozilla/5.0 (wnba-season-stats-extractor)"})


def get_json(params, retries=4):
    for attempt in range(retries):
        try:
            r = session.get(URL, params=params, timeout=30)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (400, 404):
                return None  # no data for this season
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(2 ** attempt)
                continue
            r.raise_for_status()
        except requests.RequestException:
            if attempt == retries - 1:
                raise
            time.sleep(2 ** attempt)
    return None


def to_number(v):
    try:
        f = float(v)
        return int(f) if f.is_integer() else f
    except (TypeError, ValueError):
        return v


def column_layout(first_page):
    """Return {category_name: [column names]} from the response's category definitions."""
    layout = {}
    for cat in first_page.get("categories", []):
        names = cat.get("names") or cat.get("labels") or []
        layout[cat.get("name")] = list(names)
    return layout


def build_columns(layout):
    """Unique column name per (category, stat); prefix with the category on collisions."""
    counts = {}
    for names in layout.values():
        for n in names:
            counts[n] = counts.get(n, 0) + 1
    return {(cat, n): (n if counts[n] == 1 else f"{cat}.{n}")
            for cat, names in layout.items() for n in names}


def parse_athlete(entry, year, layout, colname):
    a = entry.get("athlete", {})
    row = {
        "Season": year,
        "PlayerID": a.get("id"),
        "Player": a.get("displayName"),
        "Position": (a.get("position") or {}).get("abbreviation") if isinstance(a.get("position"), dict)
                    else a.get("position"),
        "Team": a.get("teamName") or a.get("teamShortName"),
    }
    for cat in entry.get("categories", []):
        cname = cat.get("name")
        names = layout.get(cname, [])
        for n, v in zip(names, cat.get("values", [])):
            row[colname.get((cname, n), n)] = to_number(v)
    return row


def fetch_season(year, limit, debug_dir=None):
    rows, layout, colname, page, pages = [], None, None, 1, 1
    while page <= pages:
        data = get_json({
            "region": "us", "lang": "en", "contentorigin": "espn",
            "isqualified": "false",          # include every player, not just stat qualifiers
            "season": year, "seasontype": REGULAR_SEASON,
            "limit": limit, "page": page,
        })
        if not data:
            break
        if debug_dir and page == 1:
            with open(os.path.join(debug_dir, f"debug_{year}.json"), "w") as f:
                json.dump(data, f, indent=2)
        if layout is None:
            layout = column_layout(data)
            colname = build_columns(layout)
        pages = (data.get("pagination") or {}).get("pages", 1) or 1
        for entry in data.get("athletes", []):
            rows.append(parse_athlete(entry, year, layout, colname))
        page += 1
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=int, default=2002)
    ap.add_argument("--end", type=int, default=2026)
    ap.add_argument("--out-dir", default="player_season_stats_api")
    ap.add_argument("--limit", type=int, default=50, help="players per page")
    ap.add_argument("--debug", action="store_true", help="save raw first response per season")
    args = ap.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    all_rows, empty = [], []

    for year in range(args.start, args.end + 1):
        try:
            rows = fetch_season(year, args.limit, args.out_dir if args.debug else None)
        except Exception as e:
            print(f"{year}: failed ({e})")
            empty.append(year)
            continue
        if not rows:
            print(f"{year}: no data from ESPN")
            empty.append(year)
            continue
        df = pd.DataFrame(rows)
        df.to_csv(os.path.join(args.out_dir, f"player_season_stats_{year}.csv"),
                  index=False, encoding="utf-8-sig")
        all_rows.extend(rows)
        print(f"{year}: {len(df)} players, {len(df.columns)} columns")

    if all_rows:
        combined = pd.DataFrame(all_rows)
        combined.to_csv(os.path.join(args.out_dir, "player_season_stats_all.csv"),
                        index=False, encoding="utf-8-sig")
        print(f"\nSaved {len(combined)} player-seasons to {args.out_dir}/")
    else:
        print("\nNo data saved. Re-run one season with --debug and send me debug_<year>.json.")
    if empty:
        print(f"Seasons with no data: {empty}")


if __name__ == "__main__":
    main()
