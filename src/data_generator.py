from espn_api.basketball import League
from pandas import DataFrame

import json
import pandas as pd


CATEGORIES = ['PTS', 'FGM', 'FGA', 'FTM', 'FTA', 'REB', 'AST', 'STL', 'BLK',
              'TOV', 'FG_PCT', 'FT_PCT', 'FG3M']
PERCENTAGE_CATEGORIES = ['FG', 'FT']
NINE_CAT_CATEGORIES = ['PTS', 'REB', 'AST', 'STL', 'BLK', 'TO', 'FG%', 'FT%',
                       '3PTM']
# ESPN matchup API uses different names for some categories
ESPN_CAT_RENAME = {'3PM': '3PTM'}


class LeagueStats:
    '''
    Fetches and computes stats for a given ESPN fantasy basketball league.
    Call compute_* methods to generate JSON output files for the Observable
    Framework dashboard.
    '''
    def __init__(self, league_id, league_year, espn_s2=None, swid=None):
        self.league_id = league_id
        self.league_year = league_year
        self.season = str(league_year - 1) + '-' + str(league_year)[-2:]
        self.league = self._init_fantasy_league(espn_s2, swid)
        self._player_stats = None  # cached on first call to compute_9cat_rankings

    def _init_fantasy_league(self, espn_s2=None, swid=None):
        '''
        Fetches league from ESPN API and caches current rosters to
        bubble_2_rosters.json.
        '''
        league = League(self.league_id, self.league_year,
                        espn_s2=espn_s2, swid=swid)
        rosters = {
            team.team_name: [player.name for player in team.roster]
            for team in league.teams
        }
        with open('bubble_2_rosters.json', 'w') as f:
            json.dump(rosters, f)
        return league

    def compute_9cat_rankings(self):
        '''
        Builds per-game 9CAT stats from ESPN player data already fetched during
        league initialisation — no external API calls needed.
        Computes z-scores and overall rank for each rostered player.
        '''
        if self._player_stats is not None:
            return self._player_stats

        stats_key = f'{self.league_year}_total'
        rows = []
        seen: set = set()

        for team in self.league.teams:
            for player in team.roster:
                stats_entry = player.stats.get(stats_key, {})
                if player.name in seen or 'avg' not in stats_entry:
                    continue
                seen.add(player.name)
                avg = stats_entry['avg']
                rows.append({
                    'PLAYER_NAME': player.name,
                    'GP':      avg.get('GP',  0) or 0,
                    'PTS':     avg.get('PTS', 0) or 0,
                    'REB':     avg.get('REB', 0) or 0,
                    'AST':     avg.get('AST', 0) or 0,
                    'STL':     avg.get('STL', 0) or 0,
                    'BLK':     avg.get('BLK', 0) or 0,
                    'TOV':     avg.get('TO',  0) or 0,  # ESPN key is 'TO'
                    'FGM':     avg.get('FGM', 0) or 0,
                    'FGA':     avg.get('FGA', 0) or 0,
                    'FTM':     avg.get('FTM', 0) or 0,
                    'FTA':     avg.get('FTA', 0) or 0,
                    'FG3M':    avg.get('3PM', 0) or 0,  # ESPN key is '3PM'
                    'FG_PCT':  avg.get('FG%', 0) or 0,
                    'FT_PCT':  avg.get('FT%', 0) or 0,
                })

        player_stats = pd.DataFrame(rows)
        self._compute_z_scores(player_stats)
        self._player_stats = player_stats
        return self._player_stats

    def _compute_z_scores(self, stats: DataFrame, min_games: int = 10):
        '''
        Adds TOTAL_Z and 9CAT_RANK columns to stats in-place.
        FG% and FT% are impact-adjusted by volume so high-volume shooters
        are weighted appropriately. Only players with >= min_games are used
        to compute the population mean/std.
        '''
        qualified = stats[stats['GP'] >= min_games]

        league_fg_pct = qualified['FGM'].sum() / qualified['FGA'].sum()
        league_ft_pct = qualified['FTM'].sum() / qualified['FTA'].sum()
        stats['FG_IMPACT'] = stats['FGM'] - stats['FGA'] * league_fg_pct
        stats['FT_IMPACT'] = stats['FTM'] - stats['FTA'] * league_ft_pct

        # Re-slice so qualified includes the impact columns just added
        qualified = stats[stats['GP'] >= min_games]

        # (column, invert) — TOV inverted because lower is better
        cat_configs = [
            ('PTS', False), ('REB', False), ('AST', False),
            ('STL', False), ('BLK', False), ('TOV', True),
            ('FG_IMPACT', False), ('FT_IMPACT', False), ('FG3M', False),
        ]

        total_z = pd.Series(0.0, index=stats.index)
        for col, invert in cat_configs:
            col_mean = qualified[col].mean()
            col_std = qualified[col].std()
            if col_std == 0:
                continue
            z = (stats[col] - col_mean) / col_std
            if invert:
                z = -z
            total_z = total_z + z

        stats['TOTAL_Z'] = total_z.round(3)
        stats['9CAT_RANK'] = stats['TOTAL_Z'].rank(
            ascending=False, method='min'
        ).astype(int)

    def rate_teams(self):
        '''
        Aggregates player per-game stats to team level (assuming 3 games/week).
        Returns a DataFrame with one row per team and columns for each 9CAT.
        '''
        player_stats = self.compute_9cat_rankings()
        with open('bubble_2_rosters.json') as f:
            rosters = json.load(f)

        all_teams = []
        for team_name, players in rosters.items():
            team_stats = {category: 0 for category in CATEGORIES}
            team_stats['TEAM_NAME'] = team_name
            for player in players:
                row = player_stats.loc[player_stats['PLAYER_NAME'] == player]
                for category in CATEGORIES:
                    if len(row[category].values) and row[category].values[0]:
                        team_stats[category] += row[category].values[0] * 3
            for category in PERCENTAGE_CATEGORIES:
                makes = team_stats[category + 'M']
                attempts = team_stats[category + 'A']
                team_stats[category + '_PCT'] = round(makes / attempts, 6)
            all_teams.append(team_stats)

        combined_df = pd.DataFrame(all_teams)
        combined_df.to_csv('computed_team_stats.csv', encoding='utf-8', index=True)
        for column in ['FGM', 'FGA', 'FTM', 'FTA']:
            del combined_df[column]
        combined_df.rename(columns={
            'TOV': 'TO', 'FG_PCT': 'FG%', 'FT_PCT': 'FT%', 'FG3M': '3PTM'
        }, inplace=True)
        return combined_df

    def compute_categories_won(self):
        '''
        Iterates weekly matchups and records which categories each team won.
        Writes categories_won.json and total_categories_won.json.
        '''
        inner = {week: {} for week in range(1, 24)}
        cats_by_week = {
            str(team.team_id): {'team_name': team.team_name, 'cats': inner.copy()}
            for team in self.league.teams
        }
        values_by_week = {
            str(team.team_id): {
                'team_name': team.team_name,
                'result': [],
            }
            for team in self.league.teams
        }

        for week in range(1, 18):
            for matchup in self.league.scoreboard(week):
                if not (matchup.home_team_cats and matchup.away_team_cats):
                    continue
                home_id = str(matchup.home_team.team_id)
                away_id = str(matchup.away_team.team_id)
                cats_by_week[home_id]['cats'][week] = [
                    ESPN_CAT_RENAME.get(cat, cat)
                    for cat, v in matchup.home_team_cats.items()
                    if cat is not None and v['result'] == 'WIN'
                ]
                cats_by_week[away_id]['cats'][week] = [
                    ESPN_CAT_RENAME.get(cat, cat)
                    for cat, v in matchup.away_team_cats.items()
                    if cat is not None and v['result'] == 'WIN'
                ]
                home_cat_wins = sum(
                    1 for v in matchup.home_team_cats.values() if v.get('result') == 'WIN'
                )
                away_cat_wins = sum(
                    1 for v in matchup.away_team_cats.values() if v.get('result') == 'WIN'
                )
                if home_cat_wins > away_cat_wins:
                    home_result, away_result = 'W', 'L'
                elif away_cat_wins > home_cat_wins:
                    home_result, away_result = 'L', 'W'
                else:
                    home_result = away_result = 'T'
                values_by_week[home_id]['result'].append(home_result)
                values_by_week[away_id]['result'].append(away_result)

                for espn_cat in matchup.home_team_cats:
                    if espn_cat is None:
                        continue
                    cat = ESPN_CAT_RENAME.get(espn_cat, espn_cat)
                    if cat not in values_by_week[away_id]:
                        values_by_week[away_id][cat] = []
                        values_by_week[home_id][cat] = []
                    values_by_week[away_id][cat].append(matchup.away_team_cats[espn_cat]['score'])  # noqa: E501
                    values_by_week[home_id][cat].append(matchup.home_team_cats[espn_cat]['score'])  # noqa: E501

        cleaned = {}
        totals = []
        for tid, data in cats_by_week.items():
            team_name = data['team_name']
            cleaned[team_name] = data['cats']
            cat_counts = {cat: 0 for cat in NINE_CAT_CATEGORIES}
            for week_cats in data['cats'].values():
                for cat in week_cats:
                    cat_counts[cat] += 1
            cat_counts['TEAM'] = team_name
            totals.append(cat_counts)

        with open('categories_won.json', 'w') as f:
            json.dump(cleaned, f)
        with open('total_categories_won.json', 'w') as f:
            json.dump(totals, f)

        return pd.DataFrame.from_dict(totals), self._format_weekly_values(values_by_week)

    def _format_weekly_values(self, weekly_data: dict):
        weeks_played = (
            self.league.teams[0].wins + self.league.teams[0].losses
        )
        rows = []
        for data in weekly_data.values():
            team_name = data['team_name']
            results = data.get('result', [])
            for i in range(weeks_played):
                row: dict = {'team': team_name, 'week': i + 1}
                for cat in NINE_CAT_CATEGORIES:
                    cat_values = data.get(cat, [])
                    row[cat] = cat_values[i] if i < len(cat_values) else None
                row['result'] = results[i] if i < len(results) else None
                rows.append(row)
        return rows

    def compute_draft_performance(self, predraft_csv_path='./src/predraft_rankings.csv'):
        '''
        For each drafted player, returns their draft pick position, pre-draft
        rank (from predraft_rankings.csv), and current in-season 9CAT rank
        and z-score. Writes draft_rosters.json.
        '''
        num_teams = len(self.league.teams)
        draft_rosters = {}
        for pick in self.league.draft:
            team_name = pick.team.team_name
            if team_name not in draft_rosters:
                draft_rosters[team_name] = []
            overall_pick = (pick.round_num - 1) * num_teams + pick.round_pick
            draft_rosters[team_name].append({
                'player': pick.playerName,
                'pick': overall_pick,
                'round': pick.round_num,
            })

        with open('draft_rosters.json', 'w') as f:
            json.dump(draft_rosters, f)

        player_stats = self.compute_9cat_rankings()
        predraft_df = pd.read_csv(predraft_csv_path)

        rows = []
        for team_name, picks in draft_rosters.items():
            for pick_info in sorted(picks, key=lambda x: x['pick']):
                player_name = pick_info['player']
                player_row = player_stats[player_stats['PLAYER_NAME'] == player_name]
                if len(player_row):
                    current_rank = int(player_row['9CAT_RANK'].values[0])
                    total_z = round(float(player_row['TOTAL_Z'].values[0]), 2)
                else:
                    current_rank = None
                    total_z = None

                predraft_row = predraft_df[predraft_df['PLAYER'] == player_name]
                predraft_rank = (
                    round(float(predraft_row['AVG'].values[0]), 1)
                    if len(predraft_row) else None
                )

                rows.append({
                    'TEAM': team_name,
                    'PLAYER': player_name,
                    'ROUND': pick_info['round'],
                    'PICK': pick_info['pick'],
                    'PREDRAFT_RANK': predraft_rank,
                    'CURRENT_RANK': current_rank,
                    'TOTAL_Z': total_z,
                })

        return pd.DataFrame(rows)
