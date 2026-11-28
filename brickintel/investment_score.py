"""Transparent, experimental transaction-based research score. Not a forecast."""
from market_data import market_price, number

WEIGHTS={'momentum':0.4,'consistency':0.3,'activity':0.3}

def clamp(v): return max(0.0,min(100.0,v))

def score_market(market):
    h=market.get('historical_sales') or {}; s=market.get('statistics') or {}; i=h.get('scoring_inputs') or {}
    result={'set_number':market.get('set_number'),'source':market.get('source'),'as_of_utc':i.get('as_of_utc'),
            'transaction_count':h.get('transaction_count',0),'currency':s.get('currency_code'),'condition':s.get('new_or_used'),
            'status':'unscored','weights':WEIGHTS,'methodology':'Experimental descriptive rubric; thresholds and weights are design choices, not fitted or backtested. No expected-return prediction or recommendation.'}
    if market.get('status')!='backend response':
        result['reason']=market.get('message','Market endpoint unavailable.'); return result
    if (number(h.get('transaction_count')) or 0)<10:
        result['reason']='At least 10 valid dated transactions are required.'; return result
    last,prior,mean,sd,activity=[number(i.get(k)) for k in ('last_five_median','preceding_five_median','mean_price','sample_stddev','transactions_past_90_calendar_days')]
    if None in (last,prior,mean,sd,activity) or not prior or not mean:
        result['reason']='Required valid historical statistics are missing.'; return result
    momentum=100*(last/prior-1); cv=100*sd/mean
    components={'momentum':clamp(50+2*momentum),'consistency':clamp(100-2*cv),'activity':clamp(10*activity)}
    result.update(status='provisional' if not result['currency'] or not result['condition'] else 'experimental',
                  score=round(sum(WEIGHTS[k]*v for k,v in components.items()),2),
                  component_scores={k:round(v,2) for k,v in components.items()},
                  weighted_contributions={k:round(WEIGHTS[k]*v,2) for k,v in components.items()},
                  metrics={'last_five_median':round(last,2),'preceding_five_median':round(prior,2),'median_change_pct':round(momentum,2),'price_dispersion_cv_pct':round(cv,2),'transactions_past_90_calendar_days':int(activity)},
                  limitations=['Transaction prices assumed comparable; missing currency or condition prevents reliable cross-set comparison.','Five-sale windows are not equal-length time periods; this is not an annualized return.','Transaction dispersion is not time-series volatility; activity counts are not complete market liquidity.','No scarcity, retirement, retail valuation, selling costs or predictive validation included.'])
    return result

def investment_score(set_number,condition=None): return score_market(market_price(set_number,condition))

def format_score(r):
    if r.get('error'): return 'BrickIntel Investment Score — unscored\n'+str(r['error'])
    if r.get('status') not in ('provisional','experimental'): return 'BrickIntel Investment Score — unscored\n'+r.get('reason','Insufficient data.')+'\nSource: '+str(r.get('source') or 'Not available')
    c=r['component_scores']; w=r['weighted_contributions']; m=r['metrics']
    return '\n'.join([f"BrickIntel Investment Score — set {r['set_number']}",f"{r['score']:.2f} / 100 ({r['status']})",'',
        f"Price momentum (40%): {c['momentum']:.2f}/100 → {w['momentum']:.2f} points",
        f"Recent five-sale median: {m['last_five_median']:.2f}; preceding five-sale median: {m['preceding_five_median']:.2f}; change: {m['median_change_pct']:+.2f}%",
        f"Price consistency (30%): {c['consistency']:.2f}/100 → {w['consistency']:.2f} points",
        f"Transaction price dispersion (CV): {m['price_dispersion_cv_pct']:.2f}%",
        f"Recorded activity (30%): {c['activity']:.2f}/100 → {w['activity']:.2f} points",
        f"Transactions in past 90 calendar days ending {r['as_of_utc']}: {m['transactions_past_90_calendar_days']}",
        'Total is computed before rounding individual contributions.',f"Total valid transactions: {r['transaction_count']}",f"Currency: {r['currency'] or 'Not reported'}; condition: {r['condition'] or 'Not reported'}",'',r['methodology'],*r['limitations'],'Source: '+str(r['source'])])
