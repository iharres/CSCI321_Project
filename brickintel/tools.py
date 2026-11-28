"""Allowlisted function registry for native Ollama tool calls."""
from analytics import portfolio, scenario
from contextvars import ContextVar
HISTORY_PROVIDER=ContextVar("history_provider",default=None)
from retrieval import search
from market_data import market_price
from investment_score import investment_score

def portfolio_history(period='6M'):
    provider=HISTORY_PROVIDER.get()
    if provider is None: return {'error':'Sign in to Brick Wallet to retrieve account history.'}
    return provider(period)

def condition_for(set_number,condition=None):
    if condition is not None:return condition
    num=str(set_number).removesuffix('-1')
    p=portfolio()
    if p.get('mode')!='account':return None
    matches=[s for s in p['sets'] if s['number'].removesuffix('-1')==num]
    if not matches:return None
    conditions={s.get('condition') for s in matches}
    if len(conditions)!=1 or None in conditions:raise ValueError('Specify NEW or USED explicitly; holding condition is mixed or unknown.')
    return conditions.pop()
def account_market(set_number,condition=None): return market_price(set_number,condition_for(set_number,condition))
def account_score(set_number,condition=None): return investment_score(set_number,condition_for(set_number,condition))

def spec(name,desc,props=None,required=None):
    return {'type':'function','function':{'name':name,'description':desc,'parameters':{'type':'object','properties':props or {},'required':required or []}}}
SCHEMAS=[spec('portfolio_analysis','Get holdings, returns and concentration risk from selected portfolio snapshot'),spec('selling_scenario','Calculate net profit after percentage selling fee and total shipping in portfolio currency',{'fee_pct':{'type':'number'},'shipping':{'type':'number'}},['fee_pct']),spec('search_catalog','Retrieve set metadata by names, numbers or themes',{'query':{'type':'string'}},['query']),spec('market_price','Read real market price statistics via the existing local Spring Boot backend',{'set_number':{'type':'string'},'condition':{'type':'string','enum':['NEW','USED']}},['set_number']),spec('investment_score','Compute experimental historical transaction research score for one LEGO set, not a forecast or recommendation',{'set_number':{'type':'string'},'condition':{'type':'string','enum':['NEW','USED']}},['set_number']),spec('portfolio_history','Reconstructed historical valuation of currently held sets; account mode only',{'period':{'type':'string','enum':['1M','3M','6M','12M']}})]
FUNCTIONS={'portfolio_analysis':portfolio,'selling_scenario':scenario,'search_catalog':search,'market_price':account_market,'investment_score':account_score,'portfolio_history':portfolio_history}
def execute(name,args):
    try:
        if name not in FUNCTIONS or not isinstance(args,dict): raise ValueError('Unknown tool or invalid arguments')
        return FUNCTIONS[name](**args)
    except (ValueError,TypeError,KeyError) as e: return {'error':str(e)}
