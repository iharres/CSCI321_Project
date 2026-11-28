"""Deterministic portfolio and scenario analytics; all holdings are illustrative."""
import json
from contextvars import ContextVar
from pathlib import Path
from collections import defaultdict
ROOT = Path(__file__).resolve().parent

SNAPSHOT=ContextVar("portfolio_snapshot", default=None)

def portfolio():
    p=SNAPSHOT.get()
    if p is not None: return p
    return summarize(json.loads((ROOT/'portfolio.json').read_text()))

def summarize(p):
    themes = defaultdict(float)
    for s in p['sets']:
        c = s['quantity'] * s['unit_cost']; v = s['quantity'] * s['unit_value']
        s.update(cost=c, value=v, gain=v-c, return_pct=round(100*(v-c)/c,2) if c else None)
        themes[s['theme']] += v
    c = sum(s['cost'] for s in p['sets']); v = sum(s['value'] for s in p['sets'])
    weights = {k:round(100*x/v,2) for k,x in themes.items()} if v else {}
    ranked = sorted((s for s in p['sets'] if s['return_pct'] is not None), key=lambda s:s['return_pct'],reverse=True)
    p.update(total_cost=c,total_value=v,gain=v-c,return_pct=round(100*(v-c)/c,2) if c else None,
             theme_weight_pct=weights,largest_theme=max((k for k in weights if k!='Unknown'),key=weights.get,default=None),
             largest_holding=max(p['sets'],key=lambda s:s['value'])['name'] if p['sets'] else None,
             best_performing=ranked[0]['name'] if ranked else None,
             worst_performing=ranked[-1]['name'] if ranked else None,
             concentration_note='Concentration is observable; negative returns alone do not measure future risk. Volatility and liquidity need market history.')
    return p

def scenario(fee_pct=10,shipping=0):
    fee_pct=float(fee_pct); shipping=float(shipping)
    if not 0<=fee_pct<=100 or not 0<=shipping<=100000: raise ValueError('Fee must be 0–100%; shipping must be 0–100000 in the portfolio currency.')
    p=portfolio(); net=p['total_value']*(1-fee_pct/100)-shipping
    return dict(source=p['source'],currency=p.get('currency'),fee_pct=fee_pct,shipping=shipping,net_proceeds=round(net,2),net_profit_before_tax=round(net-p['total_cost'],2),break_even_fee_pct=round(100*(1-(p['total_cost']+shipping)/p['total_value']),2) if p['total_value'] else None)
