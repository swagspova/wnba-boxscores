#!/usr/bin/env python3
"""
Pull WNBA player CAREER stats from ESPN's athlete statistics API.

Player IDs come from the Part 2 output (player_season_stats_all.csv), so run the
season stats script first. First/last season and seasons played are taken from
that file too.

Endpoint:
  https://site.web.api.espn.com/apis/common/v3/sports/basketball/wnba/athletes/<id>/stats

Writes  player_career_stats/player_career_stats.csv   (one row per player)

Install:  pip install requests pandas
Run:      python Code/wnba_player_career_stats_api.py
          python Code/wnba_player_career_stats_api.py --ids 4433403,2998928
          python Code/wnba_player_career_stats_api.py --limit 5 --debug

--debug saves the first raw JSON responses to <out-dir>/debug_<id>.json.
If the output looks wrong, send me one of those files.
"""

import argparse
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import pandas as pd
import requests

URL = "https://site.web.api.espn.com/apis/common/v3/sports/basketball/wnba/athletes/{id}/stats"

session = requests.Session()
session.headers.update({"User-Agent": "Mozilla/5.0 (wnba-career-stats-extractor)"})


def get_json(url, params=None, retries=4):
    for attempt in range(retries):
        try:
            r = session.get(url, params=params, timeout=30)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (400, 404):
                return None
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
        f = float(str(v).replace(",", ""))
        return int(f) if f.is_integer() else f
    except (TypeError, ValueError):
        return v


def career_row(data):
    """
    Extract the career line from each stat category in the response.
    Each category has `names` (stat keys) and a `totals` list (the career line);
    `statistics` holds the per-season lines, which we ignore here.
    """
    cats = []
    for cat in data.get("categories", []):
        names = cat.get("names") or cat.get("labels") or []
        totals = cat.get("totals")
        if not names or not totals:
            continue
        cats.append((cat.get("name") or cat.get("displayName") or "stats", names, totals))

    counts = {}
    for _, names, _ in cats:
        for n in names:
            counts[n] = counts.get(n, 0) + 1

    row = {}
    for cname, names, totals in cats:
        for n, v in zip(names, totals):
            col = n if counts[n] == 1 else f"{cname}.{n}"
            row[col] = to_number(v)
    return row


def fetch_player(pid, debug_dir=None, save_debug=False):
    data = get_json(URL.format(id=pid), params={"region": "us", "lang": "en", "contentorigin": "espn"})
    if not data:
        return pid, None
    if save_debug and debug_dir:
        with open(os.path.join(debug_dir, f"debug_{pid}.json"), "w") as f:
            json.dump(data, f, indent=2)
    return pid, career_row(data)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--season-file", default="player_season_stats_api/player_season_stats_all.csv",
                    help="Part 2 combined file, used for player IDs and seasons played")
    ap.add_argument("--ids", help="comma-separated ESPN player IDs (overrides --season-file)")
    ap.add_argument("--out-dir", default="player_career_stats")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--limit", type=int, help="only fetch the first N players (testing)")
    ap.add_argument("--debug", action="store_true", help="save raw responses for the first 3 players")
    args = ap.parse_args()

    info = pd.DataFrame()
    if args.ids:
        ids = [i.strip() for i in args.ids.split(",") if i.strip()]
    else:
        seasons = pd.read_csv(args.season_file, dtype={"PlayerID": str})
        grp = seasons.groupby("PlayerID")
        info = pd.DataFrame({
            "Player": grp["Player"].agg(lambda s: s.dropna().iloc[-1] if s.notna().any() else None),
            "Position": grp["Position"].agg(lambda s: s.dropna().iloc[-1] if s.notna().any() else None)
                        if "Position" in seasons.columns else None,
            "FirstSeason": grp["Season"].min(),
            "LastSeason": grp["Season"].max(),
            "SeasonsPlayed": grp["Season"].nunique(),
        }).reset_index()
        ids = info["PlayerID"].tolist()
    if args.limit:
        ids = ids[: args.limit]

    os.makedirs(args.out_dir, exist_ok=True)
    print(f"Fetching career stats for {len(ids)} players")

    rows, missing = {}, []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(fetch_player, pid, args.out_dir, args.debug and i < 3): pid
                   for i, pid in enumerate(ids)}
        for n, fut in enumerate(as_completed(futures), 1):
            pid = futures[fut]
            try:
                _, row = fut.result()
            except Exception as e:
                print(f"  ! {pid} failed: {e}")
                missing.append(pid)
                continue
            if row:
                rows[pid] = row
            else:
                missing.append(pid)
            if n % 100 == 0 or n == len(ids):
                print(f"  processed {n}/{len(ids)}")

    if not rows:
        raise SystemExit("No career data returned. Re-run with --limit 3 --debug and send me the debug files.")

    df = pd.DataFrame.from_dict(rows, orient="index")
    df.index.name = "PlayerID"
    df = df.reset_index()
    if not info.empty:
        df = info.merge(df, on="PlayerID", how="inner")
        df = df.sort_values("LastSeason", ascending=False, kind="stable")

    out = os.path.join(args.out_dir, "player_career_stats.csv")
    df.to_csv(out, index=False, encoding="utf-8-sig")
    print(f"\nSaved {len(df)} players, {len(df.columns)} columns to {out}")
    if missing:
        print(f"No career data for {len(missing)} players: {missing[:20]}{' ...' if len(missing) > 20 else ''}")


if __name__ == "__main__":
    main()
