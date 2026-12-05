"""Validate the eight-poster template and calculate its supported claims."""
import argparse
import json
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
def validate(c):
    def require(condition, message):
        if not condition:
            raise ValueError(message)
    require(len(c['annual_artists']) == 3, 'Annual poster needs three artists')
    require(len(c['personal_ranking']['artists']) == 5, 'Personal poster needs five artists')
    require(len(c['side_b']) == 3, 'SIDE B needs three selections')
    require(len(c['november_songs']) == 4, 'November poster needs four songs')
    require(len(c['monthly_artists']) == 11, 'This template expects January–November; edit the layout for other coverage')
    periods = [m['period'] for m in c['monthly_artists']]
    require(periods == [f"{c['year']}-{i:02}" for i in range(1,12)], 'Months must be ordered January–November')
    for m in c['monthly_artists']:
        require(0 <= m['top_five_minutes'] <= m['total_minutes'] and m['total_minutes'] > 0, 'Invalid monthly minutes')
    require(c['annual_minutes'] > 0, 'Annual minutes must be positive')
    p = c['spotlight']
    require(0 <= p['top_ten_months'] <= p['available_months'] <= 11, 'Invalid spotlight month count')
    require(len(p['covers']) == len(c['new_obsession']['covers']) == 2, 'Profiles need two covers each')
    require(c['personal_ranking']['artists'][p['personal_rank']-1]['name'] == p['name'], 'Spotlight personal rank differs from the personal ranking')
    return {
        'as_of':c['as_of'],
        'annual_reported_minutes':c['annual_minutes'],
        'monthly_sum_minutes':sum(m['total_minutes'] for m in c['monthly_artists']),
        'annual_minus_monthly_minutes':c['annual_minutes']-sum(m['total_minutes'] for m in c['monthly_artists']),
        'monthly_top_five_share_percent':[round(m['top_five_minutes']/m['total_minutes']*100,1) for m in c['monthly_artists']],
        'new_obsession_chart_minutes':sum(m['minutes'] for m in c['new_obsession']['chart_months']),
        'spotlight_official_rank':p['official_annual_rank'],
        'spotlight_personal_rank':p['personal_rank'],
        'note':'Arithmetic checks do not authenticate user-supplied input; verify original Replay screenshots separately.'
    }
if __name__ == '__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--data',type=Path,default=PROJECT/'data/example.json')
    args=ap.parse_args()
    print(json.dumps(validate(json.loads(args.data.read_text())),ensure_ascii=False,indent=2))
