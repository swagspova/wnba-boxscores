#!/usr/bin/env python3
"""
Extract WNBA POSTSEASON (playoffs) box scores for every season, 2002-2026, from
ESPN's public API and consolidate them into Excel.

Default output: ONE workbook with all seasons combined (a Season column on every row):
  wnba_postseason_boxscores_2002_2026.xlsx
    - Games         : one row per game (season, date, round/series, teams, score, venue, attendance)
    - Player Stats  : one row per player per game
    - Team Stats    : one row per team per game

Use --per-season to write one workbook per year instead
(postseason_boxscores/wnba_<year>_postseason_boxscores.xlsx).

Install:  pip install requests pandas openpyxl
Run:      python Code/wnba_postseason_boxscores.py
          python Code/wnba_postseason_boxscores.py --start 2020 --end 2026
          python Code/wnba_postseason_boxscores.py --per-season
"""

import argparse
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, timedelta

import pandas as pd
import requests

BASE = "https://site.api.espn.com/apis/site/v2/sports/basketball/wnba"
POSTSEASON = 3  # ESPN season type: 1=preseason, 2=regular, 3=postseason

session = requests.Session()
session.headers.update({"User-Agent": "Mozilla/5.0 (wnba-boxscore-extractor)"})


def get_json(url, params=None, retries=4):
    """GET with simple exponential backoff."""
    for attempt in range(retries):
        try:
            r = session.get(url, params=params, timeout=30)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (400, 404):
                return None  # no data for this request (e.g. off-season date)
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(2 ** attempt)
                continue
            r.raise_for_status()
        except requests.RequestException:
            if attempt == retries - 1:
                raise
            time.sleep(2 ** attempt)
    return None


# --------------------------------------------------------------------------
# 1. Schedule: collect all completed postseason event IDs
# --------------------------------------------------------------------------
def fetch_day(d):
    data = get_json(f"{BASE}/scoreboard", params={"dates": d.strftime("%Y%m%d")})
    out = {}
    for ev in (data or {}).get("events", []):
        if ev.get("season", {}).get("type") != POSTSEASON:
            continue
        if not ev.get("status", {}).get("type", {}).get("completed"):
            continue
        out[ev["id"]] = ev
    return out


def fetch_schedule(year, workers=6):
    """One scoreboard request per day, Aug 1 - Nov 15 (covers the playoffs)."""
    d, end = date(year, 8, 1), date(year, 11, 15)
    days = []
    while d <= end:
        days.append(d)
        d += timedelta(days=1)

    games = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for i, res in enumerate(pool.map(fetch_day, days), 1):
            games.update(res)
    print(f"{year}: found {len(games)} completed postseason games")
    return games


# --------------------------------------------------------------------------
# 2. Box score parsing
# --------------------------------------------------------------------------
def split_made_att(col, val):
    """'5-12' -> {'FGM': 5, 'FGA': 12} using the column label like 'FG'."""
    m = re.match(r"^\s*(\d+)\s*-\s*(\d+)\s*$", str(val))
    if m:
        return {f"{col}M": int(m.group(1)), f"{col}A": int(m.group(2))}
    return {f"{col}M": None, f"{col}A": None}


def to_number(v):
    try:
        f = float(v)
        return int(f) if f.is_integer() else f
    except (TypeError, ValueError):
        return v


def parse_game(event_id, scoreboard_event):
    summary = get_json(f"{BASE}/summary", params={"event": event_id})
    if not summary:
        return None

    comp = scoreboard_event["competitions"][0]
    competitors = {c["homeAway"]: c for c in comp["competitors"]}
    home, away = competitors.get("home", {}), competitors.get("away", {})
    game_date = scoreboard_event["date"]

    game_row = {
        "GameID": event_id,
        "Date": game_date[:10],
        "Round": ((comp.get("notes") or [{}])[0].get("headline")),
        "Name": scoreboard_event.get("name"),
        "Away": away.get("team", {}).get("displayName"),
        "AwayScore": to_number(away.get("score")),
        "Home": home.get("team", {}).get("displayName"),
        "HomeScore": to_number(home.get("score")),
        "Venue": comp.get("venue", {}).get("fullName"),
        "Attendance": comp.get("attendance"),
        "Overtime": comp.get("status", {}).get("period", 4) > 4,
    }

    opp_lookup = {
        home.get("team", {}).get("id"): away.get("team", {}).get("displayName"),
        away.get("team", {}).get("id"): home.get("team", {}).get("displayName"),
    }
    homeaway_lookup = {
        home.get("team", {}).get("id"): "Home",
        away.get("team", {}).get("id"): "Away",
    }

    box = summary.get("boxscore", {})
    player_rows, team_rows = [], []

    # ---- player stats ----
    for team_block in box.get("players", []):
        team = team_block.get("team", {})
        tid = team.get("id")
        for stat_group in team_block.get("statistics", []):
            labels = stat_group.get("labels") or stat_group.get("names") or []
            for ath in stat_group.get("athletes", []):
                a = ath.get("athlete", {})
                row = {
                    "GameID": event_id,
                    "Date": game_date[:10],
                    "Team": team.get("displayName"),
                    "Opponent": opp_lookup.get(tid),
                    "Home/Away": homeaway_lookup.get(tid),
                    "PlayerID": a.get("id"),
                    "Player": a.get("displayName"),
                    "Position": a.get("position", {}).get("abbreviation"),
                    "Jersey": a.get("jersey"),
                    "Starter": ath.get("starter", False),
                    "DNP": ath.get("didNotPlay", False),
                    "DNPReason": ath.get("reason", ""),
                }
                stats = ath.get("stats", [])
                for label, val in zip(labels, stats):
                    if isinstance(val, str) and re.match(r"^\d+-\d+$", val.strip()):
                        row.update(split_made_att(label, val))
                    else:
                        row[label] = to_number(val)
                player_rows.append(row)

    # ---- team stats ----
    for t in box.get("teams", []):
        team = t.get("team", {})
        tid = team.get("id")
        row = {
            "GameID": event_id,
            "Date": game_date[:10],
            "Team": team.get("displayName"),
            "Opponent": opp_lookup.get(tid),
            "Home/Away": homeaway_lookup.get(tid),
        }
        for s in t.get("statistics", []):
            name = s.get("label") or s.get("name")
            val = s.get("displayValue")
            if isinstance(val, str) and re.match(r"^\d+-\d+$", val.strip()):
                row.update(split_made_att(name, val))
            else:
                row[name] = to_number(val)
        team_rows.append(row)

    return game_row, player_rows, team_rows


# --------------------------------------------------------------------------
# 3. Main
# --------------------------------------------------------------------------
def build(rows, sort_cols):
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    cols = ["Season"] + [c for c in df.columns if c != "Season"]
    return df[cols].sort_values(sort_cols, kind="stable")


def write_workbook(path, games_df, players_df, teams_df):
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        for sheet, df in [("Games", games_df), ("Player Stats", players_df), ("Team Stats", teams_df)]:
            if df.empty:
                continue
            df.to_excel(xw, sheet_name=sheet, index=False)
            ws = xw.sheets[sheet]
            ws.freeze_panes = "A2"
            ws.auto_filter.ref = ws.dimensions
            for col in ws.columns:
                width = max(len(str(c.value)) if c.value is not None else 0 for c in col[:200])
                ws.column_dimensions[col[0].column_letter].width = min(max(width + 2, 8), 32)


def process_season(year, workers):
    schedule = fetch_schedule(year, workers)
    games, players, teams, failed = [], [], [], []
    if not schedule:
        return games, players, teams, failed
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(parse_game, gid, ev): gid for gid, ev in schedule.items()}
        for fut in as_completed(futures):
            gid = futures[fut]
            try:
                res = fut.result()
            except Exception as e:  # keep going on individual failures
                print(f"  ! game {gid} failed: {e}")
                failed.append(gid)
                continue
            if not res:
                failed.append(gid)
                continue
            g, p, t = res
            for row in [g] + p + t:
                row["Season"] = year
            games.append(g)
            players.extend(p)
            teams.extend(t)
    return games, players, teams, failed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=int, default=2002)
    ap.add_argument("--end", type=int, default=2026)
    ap.add_argument("--out", default="wnba_postseason_boxscores_2002_2026.xlsx",
                    help="combined workbook filename")
    ap.add_argument("--per-season", action="store_true", help="one workbook per season instead")
    ap.add_argument("--out-dir", default="postseason_boxscores", help="folder for --per-season files")
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()

    all_games, all_players, all_teams = [], [], []
    no_data, all_failed = [], {}

    for year in range(args.start, args.end + 1):
        games, players, teams, failed = process_season(year, args.workers)
        if not games:
            no_data.append(year)
            continue
        if failed:
            all_failed[year] = failed
        if args.per_season:
            os.makedirs(args.out_dir, exist_ok=True)
            path = os.path.join(args.out_dir, f"wnba_{year}_postseason_boxscores.xlsx")
            write_workbook(path, build(games, ["Date", "GameID"]),
                           build(players, ["Date", "GameID", "Team"]),
                           build(teams, ["Date", "GameID"]))
            print(f"  saved {path}: {len(games)} games, {len(players)} player rows")
        else:
            all_games += games
            all_players += players
            all_teams += teams

    if not args.per_season:
        if not all_games:
            sys.exit("No postseason games found - check the season range.")
        games_df = build(all_games, ["Season", "Date", "GameID"])
        players_df = build(all_players, ["Season", "Date", "GameID", "Team"])
        teams_df = build(all_teams, ["Season", "Date", "GameID"])
        write_workbook(args.out, games_df, players_df, teams_df)
        print(f"\nSaved {args.out}: {len(games_df)} games, "
              f"{len(players_df)} player rows, {len(teams_df)} team rows")
        print("Games per season:")
        print(games_df["Season"].value_counts().sort_index().to_string())

    if no_data:
        print(f"\nSeasons with no postseason data from ESPN: {no_data}")
    if all_failed:
        print(f"Failed games by season: {all_failed}")


if __name__ == "__main__":
    main()
