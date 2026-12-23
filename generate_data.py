#!/usr/bin/env python3
'''
Fetches data from ESPN and writes JSON/CSV files to
dashboard/src/data/ for the Observable Framework dashboard.

Usage:
  python generate_data.py --league-id 12345 --league-year 2026

For private ESPN leagues, also set ESPN_S2 and ESPN_SWID environment variables.
'''
import argparse
import json
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))
from data_generator import LeagueStats  # noqa: E402

OUT_DIR = os.path.join(os.path.dirname(__file__), 'dashboard', 'src', 'data')
PREDRAFT_CSV = os.path.join(os.path.dirname(__file__), 'src', 'predraft_rankings.csv')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--league-id', type=int,
                        default=int(os.environ.get('LEAGUE_ID', 0)))
    parser.add_argument('--league-year', type=int,
                        default=int(os.environ.get('LEAGUE_YEAR', 0)))
    args = parser.parse_args()

    if not args.league_id or not args.league_year:
        print('Error: --league-id and --league-year are required '
              '(or set LEAGUE_ID / LEAGUE_YEAR env vars)')
        sys.exit(1)

    espn_s2 = os.environ.get('ESPN_S2')
    swid = os.environ.get('ESPN_SWID')

    os.makedirs(OUT_DIR, exist_ok=True)

    print(f'Fetching league {args.league_id} ({args.league_year})...')
    league = LeagueStats(args.league_id, args.league_year,
                         espn_s2=espn_s2, swid=swid)

    print('Computing team stats...')
    team_stats = league.rate_teams()
    team_stats.to_csv(os.path.join(OUT_DIR, 'team_stats.csv'), index=False)

    print('Computing player 9CAT rankings...')
    player_stats = league.compute_9cat_rankings()
    keep_cols = [
        'PLAYER_NAME', 'GP',
        'PTS', 'REB', 'AST', 'STL', 'BLK', 'TOV',
        'FG_PCT', 'FT_PCT', 'FG3M',
        'TOTAL_Z', '9CAT_RANK',
    ]
    player_stats[keep_cols].sort_values('9CAT_RANK').to_csv(
        os.path.join(OUT_DIR, 'player_rankings.csv'), index=False
    )

    print('Computing categories won...')
    totals_df, weekly_rows = league.compute_categories_won()
    totals_df.to_json(
        os.path.join(OUT_DIR, 'categories_won.json'), orient='records'
    )
    pd.DataFrame(weekly_rows).to_csv(
        os.path.join(OUT_DIR, 'weekly_stats.csv'), index=False
    )

    print('Computing draft performance...')
    draft_df = league.compute_draft_performance(predraft_csv_path=PREDRAFT_CSV)
    draft_df.to_csv(os.path.join(OUT_DIR, 'draft_performance.csv'), index=False)

    print(f'Done. Data written to {OUT_DIR}')


if __name__ == '__main__':
    main()
