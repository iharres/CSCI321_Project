"""Read-only Spring Boot bridge. Normalize Java and native BrickLink field names."""
import json,re,math,statistics
from datetime import datetime,timedelta,timezone
from urllib.request import urlopen
from urllib.error import URLError

ALIASES={
 'avg_price':('averagePrice','avgPrice','avg_price','price'),
 'qty_avg_price':('quantityAveragePrice','qty_avg_price'),
 'min_price':('minPrice','min_price'), 'max_price':('maxPrice','max_price'),
 'unit_quantity':('unitQuantity','unit_quantity'), 'total_quantity':('totalQuantity','total_quantity'),
 'currency_code':('currency','currencyCode','currency_code'),
 'new_or_used':('newOrUsed','new_or_used'),'guide_type':('guideType','guide_type')}

def number(v):
    if isinstance(v,bool): return None
    try: n=float(v)
    except (TypeError,ValueError,OverflowError): return None
    return n if math.isfinite(n) and n>=0 else None

def summarize_sales(rows, as_of=None):
    valid=[]
    for row in rows if isinstance(rows,list) else []:
        if not isinstance(row,dict): continue
        p=number(row.get('unitPrice',row.get('unit_price'))); q=number(row.get('quantity'))
        try:
            d=datetime.fromisoformat(str(row.get('dateOrdered',row.get('date_ordered'))).replace('Z','+00:00'))
            d=d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d.astimezone(timezone.utc)
        except (ValueError,TypeError): continue
        if p is not None and p>0 and q is not None and q>0: valid.append((d,p,q))
    if not valid: return None
    as_of=as_of or datetime.now(timezone.utc).date()
    valid=[r for r in valid if r[0].date()<=as_of]
    if not valid: return None
    valid.sort(); prices=[p for d,p,q in valid]; last=valid[-1][0]; qty=sum(q for d,p,q in valid)
    current=[r for r in valid if as_of-timedelta(days=89)<=r[0].date()<=as_of]
    last5=statistics.median(prices[-5:]) if len(prices)>=10 else None
    prior5=statistics.median(prices[-10:-5]) if len(prices)>=10 else None
    recent=[(d,p,q) for d,p,q in valid if last-timedelta(days=90)<=d<=last]
    return {'transaction_count':len(valid),'recorded_units':qty,
            'first_sale_date':valid[0][0].date().isoformat(),'latest_sale_date':last.date().isoformat(),
            'latest_sale_unit_price':valid[-1][1], 'median_transaction_price':round(statistics.median(prices),2),
            'transaction_mean_price':round(statistics.mean(prices),2),
            'unit_weighted_mean_price':round(sum(p*q for d,p,q in valid)/qty,2),
            'sample_price_stddev':round(statistics.stdev(prices),2) if len(prices)>1 else None,
            'scoring_inputs':{'as_of_utc':as_of.isoformat(),'last_five_median':last5,'preceding_five_median':prior5,'mean_price':statistics.mean(prices),'sample_stddev':statistics.stdev(prices) if len(prices)>1 else None,'transactions_past_90_calendar_days':len(current)},
            'last_90_days_ending_at_latest_sale':{'transaction_count':len(recent),'unit_quantity':sum(q for d,p,q in recent),'median_transaction_price':round(statistics.median(p for d,p,q in recent),2)},
            'methodology':'One unit price per returned transaction for median and sample standard deviation; not time-series return volatility. The 90-day window ends on the latest returned sale, not today. Returned records may be incomplete; no inference of inventory or market-wide liquidity.'}

def market_price(set_number,condition=None):
    if not isinstance(set_number,str) or not re.fullmatch(r'\d{4,7}(?:-\d{1,2})?',set_number): raise ValueError('Use a numeric LEGO set number.')
    # Java appends '-1' itself. Reject unsupported set variants rather than duplicate suffixes.
    if '-' in set_number:
        if not set_number.endswith('-1'): raise ValueError('Only the standard -1 set variant is supported by Java.')
        set_number=set_number[:-2]
    if condition is not None:
        condition=str(condition).upper()
        if condition not in ('NEW','USED'): raise ValueError('Condition must be NEW or USED.')
    url='http://127.0.0.1:8080/api/bricklink/price/'+set_number+('?condition='+condition if condition else '')
    try:
        with urlopen(url,timeout=8) as response: raw=json.loads(response.read(4000000))
        data=raw.get('data',raw) if isinstance(raw,dict) else {}
        if not isinstance(data,dict): data={}
        summary={}
        for k,aliases in ALIASES.items():
            for a in aliases:
                v=data.get(a)
                if k in ('currency_code','new_or_used','guide_type'):
                    if isinstance(v,str) and v.strip(): summary[k]=v; break
                elif number(v) is not None: summary[k]=v; break
        history=summarize_sales(data.get('sales',data.get('price_detail',[])))
        if not summary and not history: return {'source':url,'status':'unrecognized response','message':'Backend returned no recognized price or sales fields.'}
        return {'source':url,'status':'backend response','set_number':set_number,'statistics':summary,'historical_sales':history,'requested_condition':condition or 'NEW',
                'note':'Retrieved from local Spring Boot BrickLink endpoint. Upstream freshness, currency, condition and completeness are unverified unless explicitly reported. Historical sales are not available inventory. Not a guaranteed sale price.'}
    except (URLError,OSError,ValueError):
        return {'source':url,'status':'unavailable','message':'Spring Boot or BrickLink pricing unavailable; no quote retrieved.'}

def format_market(result):
    """Render verified facts without giving an LLM control over numbers or source labels."""
    if result.get('status')!='backend response': return result.get('message','No market data retrieved.')
    s=result['statistics']; h=result.get('historical_sales') or {}; currency=s.get('currency_code')
    def price(v):
        n=number(v)
        return 'Not reported' if n is None else f'{n:,.2f}'+(f' {currency}' if currency else '')
    def qty(v):
        n=number(v); return 'Not reported' if n is None else f'{n:g}'
    lines=[f"BrickLink pricing via Spring Boot — set {result['set_number']}",
           f"Average price: {price(s.get('avg_price'))}",f"Quantity-weighted average: {price(s.get('qty_avg_price'))}",
           f"Minimum price: {price(s.get('min_price'))}",f"Maximum price: {price(s.get('max_price'))}",
           f"Reported total quantity: {qty(s.get('total_quantity'))}",f"Reported unit quantity: {qty(s.get('unit_quantity'))}"]
    if h:
        lines.extend(['',f"Historical transactions: {h['transaction_count']}",f"Recorded units sold: {qty(h['recorded_units'])}",
                      f"Sale date range: {h['first_sale_date']} to {h['latest_sale_date']}",f"Latest sale: {price(h['latest_sale_unit_price'])}",
                      f"Median transaction price: {price(h['median_transaction_price'])}",f"Sample price standard deviation: {price(h['sample_price_stddev'])}",
                      f"Transactions within 90 days of latest recorded sale: {h['last_90_days_ending_at_latest_sale']['transaction_count']}"])
    lines.extend(['', 'Currency: '+(currency or 'Not reported by backend'), 'Condition: '+s.get('new_or_used','Not reported by backend')+' (requested '+result.get('requested_condition','NEW')+')',
                  'Source: '+result['source'],result['note']])
    return '\n'.join(lines)
