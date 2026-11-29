# WNBA Data (2002–2026)

Python scripts that pull WNBA regular-season data from ESPN's public API and save it as CSV files, for the **2002 through 2026** seasons.

- **Part 1: Game box scores.** One script per season, saving game, player and team box scores.
- **Part 2: Player season stats.** One script that saves every player's season stats for each season.

## Repository layout

```
Code/
    wnba_boxscores_2002.py          # Part 1: one script per season
    wnba_boxscores_2003.py
    ...
    wnba_boxscores_2026.py
    wnba_player_season_stats_api.py # Part 2
wnba_2002_csv/                      # Part 1 output: one folder per season
    games.csv
    player_stats.csv
    team_stats.csv
wnba_2003_csv/
    ...
...
wnba_2026_csv/
    ...
player_season_stats_api/            # Part 2 output
    player_season_stats_2002.csv
    ...
    player_season_stats_2026.csv
    player_season_stats_all.csv
README.md
```

## Setup

Requires Python 3.9+.

```bash
python -m venv WNBA
source WNBA/bin/activate
pip install requests pandas
```

---

## Part 1: Game box scores

Each `Code/wnba_boxscores_<year>.py` writes its output to `wnba_<year>_csv/`.

### What it produces

| File | Contents |
|------|----------|
| `games.csv` | One row per game: date, teams, final score, venue, attendance, overtime flag |
| `player_stats.csv` | One row per player per game: starter/DNP flags and all box score stats (shooting splits are separated into made/attempted, e.g. `3PTM`, `3PTA`) |
| `team_stats.csv` | One row per team per game: team-level box score stats |

### Usage

Run a single season:

```bash
python Code/wnba_boxscores_2025.py --season 2025 --out-dir wnba_2025_csv
```

Run every season in one go:

```bash
for y in $(seq 2002 2026); do
  python Code/wnba_boxscores_$y.py --season $y --out-dir wnba_${y}_csv
done
```

| Flag | Description |
|------|-------------|
| `--season` | Season year to extract |
| `--out-dir` | Folder for the CSV files (use a different folder per season, or the next run overwrites the last) |
| `--workers` | Number of parallel requests (default `6`) |

### How it works

1. **Schedule:** requests ESPN's scoreboard endpoint one day at a time (Apr 15 – Oct 31 of the chosen season) and keeps only completed regular-season games. Preseason and playoff games are excluded.
2. **Box scores:** requests ESPN's summary endpoint for each game and parses game, player and team stats.
3. **Output:** writes the three CSV files. Games that fail to download are skipped and their IDs are printed at the end.

---

## Part 2: Player season stats

`Code/wnba_player_season_stats_api.py` pulls season stats for every player straight from ESPN's statistics API, so it does not depend on the box score files.

### What it produces

| File | Contents |
|------|----------|
| `player_season_stats_<year>.csv` | One row per player for that season: player, team, position and the stat columns ESPN provides (games played, minutes, points, rebounds, assists, shooting percentages and so on) |
| `player_season_stats_all.csv` | All seasons combined, with a `Season` column |

Column names come straight from ESPN's response. Where the same stat name appears in more than one category, the column is prefixed with the category (for example `offensive.gamesPlayed`).

### Usage

Run every season (2002–2026):

```bash
python Code/wnba_player_season_stats_api.py
```

Run a range or a single season:

```bash
python Code/wnba_player_season_stats_api.py --start 2015 --end 2026
python Code/wnba_player_season_stats_api.py --start 2024 --end 2024 --debug
```

| Flag | Default | Description |
|------|---------|-------------|
| `--start` / `--end` | `2002` / `2026` | First and last season to pull |
| `--out-dir` | `player_season_stats_api` | Output folder |
| `--limit` | `50` | Players per page |
| `--debug` | off | Saves ESPN's raw first response to `debug_<year>.json` in the output folder |

### How it works

1. Requests ESPN's `statistics/byathlete` endpoint for each season (regular season only, all players, not just stat qualifiers) and pages through the results.
2. Reads the stat column definitions from the response and maps each player's values onto them.
3. Writes one CSV per season plus a combined file. Seasons where ESPN returns no data are listed at the end of the run.

---

## Notes

- The 2020 season was shortened and played in a single location because of the pandemic, so it has far fewer games than other seasons.
- ESPN's coverage of older seasons is less complete. If ESPN has no player or team box scores for a season, the Part 1 script prints a warning and skips that CSV, and some stat columns may be empty for early years. Part 2 may likewise return fewer columns or players for early seasons.
- `debug_<year>.json` files are only for troubleshooting and don't need to be committed.

## Data source

ESPN's unofficial public API:

- `https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/scoreboard`
- `https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/summary`
- `https://site.web.api.espn.com/apis/common/v3/sports/basketball/wnba/statistics/byathlete`

This API is undocumented and may change without notice. Please use the data responsibly and respect ESPN's terms of use.
