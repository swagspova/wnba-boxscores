# WNBA Data (2002–2026)

Python scripts that pull WNBA data from ESPN's public API for the **2002 through 2026** seasons. Parts 1 to 3 cover the regular season and save CSV files. Part 4 covers the postseason and saves an Excel workbook.

- **Part 1: Game box scores.** One script per season, saving game, player and team box scores.
- **Part 2: Player season stats.** One script that saves every player's season stats for each season.
- **Part 3: Player career stats.** One script that saves every player's career stats.
- **Part 4: Postseason box scores.** One script that saves every playoff game's box scores, 2002-2026, to a single Excel workbook.

## Repository layout

```
Code/
    wnba_boxscores_2002.py          # Part 1: one script per season
    wnba_boxscores_2003.py
    ...
    wnba_boxscores_2026.py
    wnba_player_season_stats_api.py # Part 2
    wnba_player_career_stats_api.py # Part 3
    wnba_postseason_boxscores.py    # Part 4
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
player_career_stats/                # Part 3 output
    player_career_stats.csv
post_season/                        # Part 4 output
    wnba_postseason_boxscores_2002_2026.xlsx
README.md
```

## Setup

Requires Python 3.9+.

```bash
python -m venv WNBA
source WNBA/bin/activate
pip install requests pandas openpyxl
```

`openpyxl` is only needed for Part 4 (Excel output).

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

## Part 3: Player career stats

`Code/wnba_player_career_stats_api.py` pulls career stats for every player from ESPN's athlete statistics API. It takes the list of player IDs from the Part 2 output, so **run Part 2 first**.

### What it produces

`player_career_stats/player_career_stats.csv` has one row per player:

| Columns | Contents |
|---------|----------|
| `PlayerID`, `Player`, `Position` | Player identity, taken from the Part 2 file |
| `FirstSeason`, `LastSeason`, `SeasonsPlayed` | Seasons the player appears in, taken from the Part 2 file |
| Stat columns | Career averages and career totals as returned by ESPN. Where the same stat name appears in more than one category, the column is prefixed with the category (for example `averages.gamesPlayed`) |

### Usage

```bash
python Code/wnba_player_career_stats_api.py
```

Try a few players first, or pull specific ones:

```bash
python Code/wnba_player_career_stats_api.py --limit 3 --debug
python Code/wnba_player_career_stats_api.py --ids 4433403,2998928
```

| Flag | Default | Description |
|------|---------|-------------|
| `--season-file` | `player_season_stats_api/player_season_stats_all.csv` | Part 2 combined file, used for player IDs and seasons played |
| `--ids` | none | Comma-separated ESPN player IDs (overrides `--season-file`) |
| `--out-dir` | `player_career_stats` | Output folder |
| `--workers` | `6` | Number of parallel requests |
| `--limit` | none | Only fetch the first N players (for testing) |
| `--debug` | off | Saves ESPN's raw responses for the first 3 players to `debug_<id>.json` |

### How it works

1. Reads the player IDs and seasons played from the Part 2 combined file.
2. Requests ESPN's `athletes/<id>/stats` endpoint for each player and takes the career line from each stat category.
3. Writes one CSV. Players ESPN has no career data for are listed at the end of the run and left out of the file.

---

## Part 4: Postseason box scores

`Code/wnba_postseason_boxscores.py` pulls box scores for every completed **playoff** game from 2002 to 2026 and consolidates them into one Excel workbook. It works the same way as Part 1, but keeps postseason games instead of regular-season ones.

### What it produces

`post_season/wnba_postseason_boxscores_2002_2026.xlsx` has three sheets, and every row carries a `Season` column so you can filter by year:

| Sheet | Contents |
|-------|----------|
| `Games` | One row per game: season, date, round/series (for example "WNBA Semifinals - Game 1"), teams, final score, venue, attendance, overtime flag |
| `Player Stats` | One row per player per game: starter/DNP flags and all box score stats (shooting splits are separated into made/attempted, e.g. `3PTM`, `3PTA`) |
| `Team Stats` | One row per team per game: team-level box score stats |

Headers are frozen and filtered, and column widths are set for readability.

### Usage

```bash
python Code/wnba_postseason_boxscores.py --out post_season/wnba_postseason_boxscores_2002_2026.xlsx
```

Other options:

```bash
python Code/wnba_postseason_boxscores.py --start 2020 --end 2026 --out post_season/wnba_postseason_2020_2026.xlsx
python Code/wnba_postseason_boxscores.py --per-season --out-dir post_season
```

| Flag | Default | Description |
|------|---------|-------------|
| `--start` / `--end` | `2002` / `2026` | First and last season to pull |
| `--out` | `wnba_postseason_boxscores_2002_2026.xlsx` | Combined workbook filename |
| `--per-season` | off | Write one workbook per season (`wnba_<year>_postseason_boxscores.xlsx`) instead of one combined file |
| `--out-dir` | `postseason_boxscores` | Folder used with `--per-season` |
| `--workers` | `6` | Number of parallel requests |

### How it works

1. **Schedule:** requests ESPN's scoreboard endpoint one day at a time (Aug 1 – Nov 15 of each season) and keeps only completed postseason games (ESPN season type 3).
2. **Box scores:** requests ESPN's summary endpoint for each game and parses game, player and team stats.
3. **Output:** writes the workbook, then prints games per season and lists any seasons ESPN has no postseason data for. Games that fail to download are skipped and their IDs are printed at the end.

---

## Notes

- The 2020 season was shortened and played in a single location because of the pandemic, so it has far fewer games than other seasons.
- ESPN's coverage of older seasons is less complete. If ESPN has no player or team box scores for a season, the Part 1 script prints a warning and skips that CSV, and some stat columns may be empty for early years. Part 2 may likewise return fewer columns or players for early seasons.
- `debug_*.json` files are only for troubleshooting and don't need to be committed.
- A handful of players, typically from the earliest seasons, may have no career data on ESPN and are skipped in Part 3.
- Postseason coverage for the earliest seasons may be sparse or missing on ESPN. Part 4 reports which seasons returned no games.

## Data source

ESPN's unofficial public API:

- `https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/scoreboard`
- `https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/summary`
- `https://site.web.api.espn.com/apis/common/v3/sports/basketball/wnba/statistics/byathlete`
- `https://site.web.api.espn.com/apis/common/v3/sports/basketball/wnba/athletes/<id>/stats`

This API is undocumented and may change without notice. Please use the data responsibly and respect ESPN's terms of use.
