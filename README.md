# WNBA Box Scores (2002–2026)

Python scripts that pull every completed **WNBA regular-season** game from ESPN's public API and save the box scores as CSV files. There is one script per season, covering **2002 through 2026**.

## Repository layout

```
Code/
    wnba_boxscores_2002.py
    wnba_boxscores_2003.py
    ...
    wnba_boxscores_2026.py
wnba_2002_csv/
    games.csv
    player_stats.csv
    team_stats.csv
wnba_2003_csv/
    ...
...
wnba_2026_csv/
    ...
README.md
```

Each `Code/wnba_boxscores_<year>.py` writes its output to `wnba_<year>_csv/`.

## What it produces

For each season, the script writes three CSV files:

| File | Contents |
|------|----------|
| `games.csv` | One row per game: date, teams, final score, venue, attendance, overtime flag |
| `player_stats.csv` | One row per player per game: starter/DNP flags and all box score stats (shooting splits are separated into made/attempted, e.g. `3PTM`, `3PTA`) |
| `team_stats.csv` | One row per team per game: team-level box score stats |

Files are saved as UTF-8 with BOM, so they open correctly in Excel.

## Setup

Requires Python 3.9+.

```bash
python -m venv WNBA
source WNBA/bin/activate
pip install requests pandas
```

## Usage

Run the script for a single season:

```bash
python Code/wnba_boxscores_2025.py --season 2025 --out-dir wnba_2025_csv
```

Run every season in one go:

```bash
for y in $(seq 2002 2026); do
  python Code/wnba_boxscores_$y.py --season $y --out-dir wnba_${y}_csv
done
```

Options:

| Flag | Description |
|------|-------------|
| `--season` | Season year to extract |
| `--out-dir` | Folder for the CSV files (use a different folder per season, or the next run overwrites the last) |
| `--workers` | Number of parallel requests (default `6`) |

## How it works

1. **Schedule:** requests ESPN's scoreboard endpoint one day at a time (Apr 15 – Oct 31 of the chosen season) and keeps only completed regular-season games. Preseason and playoff games are excluded.
2. **Box scores:** requests ESPN's summary endpoint for each game and parses game, player and team stats.
3. **Output:** writes the three CSV files. Games that fail to download are skipped and their IDs are printed at the end.

## Notes

- The 2020 season was shortened and played in a single location because of the pandemic, so it has far fewer games than other seasons.
- ESPN's box score detail for older seasons can be less complete. If ESPN has no player or team box scores for a season, the script prints a warning and skips that CSV, and some stat columns may be empty for early years.

## Data source

ESPN's unofficial public API:

- `https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/scoreboard`
- `https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/summary`

This API is undocumented and may change without notice. Please use the data responsibly and respect ESPN's terms of use.
