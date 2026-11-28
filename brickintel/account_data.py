"""Normalize authenticated portfolio data from Spring Boot."""
import json, math, re
from pathlib import Path
from datetime import datetime, timezone
from analytics import summarize
ROOT=Path(__file__).resolve().parent

def amount(value):
    if isinstance(value,bool) or value is None: raise ValueError('Missing or invalid portfolio amount.')
    n=float(value)
    if not math.isfinite(n) or n<0: raise ValueError('Invalid portfolio amount.')
    return n

def normalize(raw,uid):
    if not isinstance(raw,dict) or not isinstance(raw.get('sets'),list): raise ValueError('Unexpected Java portfolio response; expected an object with sets.')
    if len(raw['sets'])>1000: raise ValueError('Portfolio exceeds local demo limit (1000 holdings).')
    totals=(amount(raw.get('totalCost')),amount(raw.get('currentValue')))
    data=json.loads((ROOT/'lego_database.json').read_text())
    if isinstance(data,dict): data=data.get('sets',[])
    catalog={str(x['number']):x for x in data}
    rows=[]
    for s in raw['sets']:
        if not isinstance(s,dict): raise ValueError('Unexpected holding record.')
        num=str(s.get('setNumber','')).strip()
        if not re.fullmatch(r'\d{4,7}(?:-\d{1,2})?',num): raise ValueError('Missing or invalid setNumber in account response.')
        q=amount(s.get('quantity',1))
        if q<1 or q!=int(q): raise ValueError('Holding quantity must be a positive integer.')
        meta=catalog.get(num.split('-')[0],{})
        theme=s.get('theme') or meta.get('theme') or 'Unknown'
        if not isinstance(theme,str): theme='Unknown'
        condition=s.get('condition')
        condition={'N':'NEW','U':'USED','NEW':'NEW','USED':'USED'}.get(str(condition).upper())
        rows.append(dict(number=num,condition=condition,name=str(s.get('name') or meta.get('name') or num)[:160],theme=theme[:100],quantity=int(q),unit_cost=amount(s.get('purchasePrice')),unit_value=amount(s.get('currentValue'))))
    # Existing site has one set per row; when quantities exist, accept only interpretations reconciling with Java totals.
    def matches(c,v): return abs(c-totals[0])<=0.02 and abs(v-totals[1])<=0.02
    if not matches(sum(s['quantity']*s['unit_cost'] for s in rows),sum(s['quantity']*s['unit_value'] for s in rows)):
        if not matches(sum(s['unit_cost'] for s in rows),sum(s['unit_value'] for s in rows)):
            raise ValueError('Holding values do not reconcile with Java totals. Check portfolio API schema.')
        for s in rows:
            s['unit_cost']/=s['quantity'];s['unit_value']/=s['quantity']
    currency=raw.get('currency') or raw.get('currencyCode')
    if not isinstance(currency,str) or not re.fullmatch(r'[A-Z]{3}',currency): currency=None
    p=summarize({'source':'Website account portfolio via Spring Boot; values returned by Java refresh service; daily cache or stored fallback may apply', 'mode':'account','account_id':uid,'currency':currency,'retrieved_at':datetime.now(timezone.utc).isoformat(),'sets':rows})
    p['note']='Unknown themes are grouped separately; theme concentration is incomplete if classifications are missing. Account holdings are scoped by the authenticated Spring Boot session.'
    return p
