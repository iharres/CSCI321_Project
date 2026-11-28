"""BrickIntel v2: standalone, loopback-only RAG and tool-calling prototype."""
import json,os,re
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from urllib.request import Request,urlopen
from urllib.error import HTTPError,URLError
from analytics import portfolio,SNAPSHOT
from http.cookies import SimpleCookie
import session_data as sessions
from retrieval import search
from tools import SCHEMAS,execute,HISTORY_PROVIDER
from market_data import format_market
from investment_score import format_score
ROOT=Path(__file__).resolve().parent
PORT=int(os.environ.get('BRICKINTEL_PORT','8766'))
MODEL=os.environ.get('BRICKINTEL_MODEL','brickintel-v2')
OLLAMA='http://127.0.0.1:11434/api/chat'
RULES='You are BrickIntel, a LEGO research assistant. Use evidence from retrieved catalog and tool results; do not invent numbers, dates or sources. Use the current selected portfolio snapshot only; it takes precedence over conversation history. Demo holdings are hypothetical; account holdings and values come from Spring Boot. Do not mix the two or assume currency. Unknown theme is unclassified, not a real theme. Account value is the website-reported value after the Java refresh attempt, with daily cache or saved-value fallback. Portfolio history reconstructs current holdings, not actual past account balances. For market tools specify condition if asked; otherwise use matching account holding condition. Negative returns do not establish future risk. If missing information, say so. Call tools for portfolio calculations, fees, catalog and live prices. Catalog match_score is lexical search relevance ONLY, never demand or investment merit. A percentage below 50 is less than half. Do not call the Spring Boot market response a simulation unless the source explicitly says so. Do not assume currency, condition, freshness, or inventory. Historical sale counts are not current inventory. Sample transaction-price dispersion is not return volatility. Investment scores are experimental, not forecasts or buy/sell recommendations; use the investment_score tool, never invent scores or rank incompatible data. After tools answer in concise plain English, no internal reasoning.'

def llm(messages,enable_tools=False):
    payload={'model':MODEL,'messages':messages,'stream':False,'options':{'num_ctx':4096,'num_predict':768,'temperature':0.1},'keep_alive':'10m'}
    if enable_tools: payload['tools']=SCHEMAS
    req=Request(OLLAMA,data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
    with urlopen(req,timeout=180) as response: return json.load(response)['message']

def chat(question,history):
    retrieved=search(question); trace=[]
    if retrieved['matches']: trace.append({'name':'search_catalog','mode':'automatic retrieval','result':retrieved})
    # Explicit single-set research-score requests use a deterministic route.
    # Other requests can invoke investment_score via the native tool schema.
    low=question.lower()
    condition='USED' if re.search(r'\bused\b',low) else 'NEW' if re.search(r'\bnew\b',low) else None
    if ('portfolio history' in low or 'historical portfolio' in low):
        period='12M' if re.search(r'\b(?:12\s*months?|1\s*year|12m|1y)\b',low) else '3M' if re.search(r'\b(?:3\s*months?|3m)\b',low) else '1M' if re.search(r'\b(?:1\s*month|1m)\b',low) else '6M'
        result=execute('portfolio_history',{'period':period})
        trace.append({'name':'portfolio_history','mode':'explicit backend routing','result':result})
        if result.get('error'): answer=result['error']
        elif not result.get('point_count'): answer='No complete historical portfolio values were returned for '+period+'.'
        else:
            first,last=result['first'],result['last']; change=result['value_change_pct']
            answer=f"Reconstructed current-holdings history ({period})\n{result['point_count']} observations\nStarting value ({first[0]}): {first[1]:,.2f}\nEnding value ({last[0]}): {last[1]:,.2f}\nValue change: "+(f'{change:+.2f}%' if change is not None else 'Unavailable')+'\n'+result['note']
        return {'answer':answer,'model':MODEL,'trace':trace,'answer_source':'verified backend formatter'}
    if ('investment score' in low or 'research score' in low) and not re.search(r'\b(compare|rank|versus|vs)\b',low):
        nums=list(dict.fromkeys(re.findall(r'\b\d{4,7}(?:-\d{1,2})?\b',question)))
        if not nums and 'largest holding' in low and portfolio()['sets']: nums=[max(portfolio()['sets'],key=lambda s:s['value'])['number']]
        if not nums and len(retrieved['matches'])==1: nums=[retrieved['matches'][0]['number']]
        if len(nums)==1:
            result=execute('investment_score',{'set_number':nums[0],**({'condition':condition} if condition else {})})
            trace.append({'name':'investment_score','mode':'explicit backend routing','result':result})
            return {'answer':format_score(result),'model':MODEL,'trace':trace,'answer_source':'deterministic research score'}
        return {'answer':'Please specify one LEGO set number for an experimental investment score.','model':MODEL,'trace':trace,'answer_source':'deterministic research score'}
    # Always ground holdings questions in deterministic numbers, even if model skips a tool.
    evidence={'catalog':retrieved,'portfolio':{k:v for k,v in portfolio().items() if k not in ('account_id','context_id')}}
    trace.append({'name':'portfolio_analysis','mode':'automatic context','result':evidence['portfolio']})
    messages=[{'role':'system','content':RULES+'\nEVIDENCE JSON:\n'+json.dumps(evidence)}]
    for item in history[-4:]:
        if isinstance(item,dict) and item.get('role') in ('user','assistant') and isinstance(item.get('content'),str): messages.append({'role':item['role'],'content':item['content'][:900]})
    messages.append({'role':'user','content':question})
    try: reply=llm(messages,True)
    except HTTPError as e:
        if e.code!=400: raise
        # Some older Ollama/model configurations do not support native tools.
        # Explicitly label deterministic fallback rather than claiming model selection.
        reply={}
    calls=reply.get('tool_calls') or []
    low=question.lower()
    direct_market=bool(re.search(r'\b(live|bricklink|current market price|latest price)\b',low)) and not bool(re.search(r'\b(compare|recommend|rank|should|portfolio|invest|forecast|predict)\b',low))
    if calls:
        messages.append(reply)
        for call in calls[:4]:
            f=call.get('function',{}); name=f.get('name',''); args=f.get('arguments',{})
            if isinstance(args,str):
                try: args=json.loads(args)
                except ValueError: args=None
            result=execute(name,args)
            trace.append({'name':name,'mode':'model-selected tool','result':result})
            messages.append({'role':'tool','tool_name':name,'content':json.dumps(result)})
        scores=[t['result'] for t in trace if t['name']=='investment_score']
        if scores:
            return {'answer':'\n\n'.join(format_score(r) for r in scores),'model':MODEL,'trace':trace,'answer_source':'deterministic research score'}
        if direct_market:
            market_results=[t['result'] for t in trace if t['name']=='market_price']
            if market_results:
                return {'answer':'\n\n'.join(format_market(r) for r in market_results),'model':MODEL,'trace':trace,'answer_source':'verified backend formatter'}
        reply=llm(messages)
    else:
        # Guaranteed common demo paths if the small model omits a tool call.
        fallback=[]; low=question.lower()
        fee=re.search(r'(\d+(?:\.\d+)?)\s*%\s*(?:selling\s*)?fee',low) or re.search(r'fee\s*(?:of\s*)?(\d+(?:\.\d+)?)\s*%',low)
        if fee:
            ship=re.search(r'\$\s*(\d+(?:\.\d+)?)\s*(?:in\s*)?shipping',low)
            fallback.append(('selling_scenario',{'fee_pct':float(fee.group(1)),'shipping':float(ship.group(1)) if ship else 0}))
        if any(w in low for w in ('live','current market price','bricklink','latest price')):
            nums=re.findall(r'\b\d{4,7}(?:-\d{1,2})?\b',question)
            if not nums and retrieved['matches']: nums=[retrieved['matches'][0]['number']]
            if nums: fallback.append(('market_price',{'set_number':nums[0],**({'condition':condition} if condition else {})}))
        for name,args in fallback:
            result=execute(name,args); trace.append({'name':name,'mode':'backend fallback','result':result})
        if direct_market and any(t['name']=='market_price' for t in trace):
            return {'answer':'\n\n'.join(format_market(t['result']) for t in trace if t['name']=='market_price'),'model':MODEL,'trace':trace,'answer_source':'verified backend formatter'}
        if fallback or not reply.get('content'):
            messages.append({'role':'system','content':'Additional calculated/retrieved evidence: '+json.dumps(trace[-len(fallback):] if fallback else [])})
            reply=llm(messages)
    answer=(reply.get('content') or '').strip()
    if not answer: raise ValueError('Empty model answer')
    return {'answer':answer,'model':MODEL,'trace':trace}

class Handler(BaseHTTPRequestHandler):
    def token(self):
        try:
            c=SimpleCookie(self.headers.get('Cookie','')); return c['brickintel_session'].value if 'brickintel_session' in c else ''
        except Exception: return ''
    def local(self):
        port=self.server.server_port
        return self.headers.get('Host') in (f'127.0.0.1:{port}',f'localhost:{port}') and self.headers.get('Origin') in (None,f'http://127.0.0.1:{port}',f'http://localhost:{port}')
    def selected(self):
        token=self.token()
        return sessions.get(token).portfolio() if token else portfolio()
    def send(self,code,body,mime='application/json; charset=utf-8',cookie=None):
        if not isinstance(body,bytes): body=json.dumps(body).encode()
        self.send_response(code); self.send_header('Content-Type',mime); self.send_header('Content-Length',str(len(body))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('X-Frame-Options','DENY')
        if cookie is not None: self.send_header('Set-Cookie','brickintel_session='+cookie+'; Path=/; HttpOnly; SameSite=Strict'+('' if cookie else '; Max-Age=0'))
        self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        if not self.local(): return self.send(403,{'error':'Local requests only'})
        path=urlsplit(self.path).path
        if path=='/': self.send(200,(ROOT/'index.html').read_bytes(),'text/html; charset=utf-8')
        elif path=='/api/portfolio':
            if 'userId' in parse_qs(urlsplit(self.path).query): return self.send(400,{'error':'Sign in instead of selecting an account ID.'})
            try: self.send(200,self.selected())
            except sessions.AuthError as e: self.send(401,{'error':str(e)})
            except (ValueError,TypeError,KeyError) as e: self.send(502,{'error':str(e)})
        else: self.send(404,{'error':'Not found'})
    def do_POST(self):
        path=urlsplit(self.path).path
        if path not in ('/api/chat','/api/login','/api/logout'): return self.send(404,{'error':'Not found'})
        if not self.local(): return self.send(403,{'error':'Local requests only'})
        if self.headers.get_content_type()!='application/json': return self.send(415,{'error':'Expected JSON'})
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=24000: raise ValueError()
            data=json.loads(self.rfile.read(n))
            if not isinstance(data,dict): raise ValueError()
        except (ValueError,TypeError): return self.send(400,{'error':'Invalid request.'})
        if path=='/api/login':
            u,p=data.get('username'),data.get('password')
            if not isinstance(u,str) or not isinstance(p,str) or not 0<len(u)<=200 or not 0<len(p)<=1024: return self.send(400,{'error':'Enter username and password.'})
            try:
                token,selected=sessions.create(u,p)
                try: sessions.remove(self.token())
                except ValueError: pass
                return self.send(200,selected,cookie=token)
            except sessions.AuthError as e: return self.send(401,{'error':str(e)})
            except (ValueError,TypeError,KeyError) as e: return self.send(502,{'error':str(e)})
        if path=='/api/logout':
            warning=None
            try: sessions.remove(self.token())
            except ValueError: warning='Local session cleared; Spring Boot logout could not be confirmed.'
            return self.send(200,{'warning':warning},cookie='')
        q=data.get('question',''); h=data.get('history',[])
        if 'userId' in data or not isinstance(q,str) or not q.strip() or len(q)>1500 or not isinstance(h,list): return self.send(400,{'error':'Invalid chat request.'})
        try: selected=self.selected()
        except sessions.AuthError as e: return self.send(401,{'error':str(e)})
        except (ValueError,TypeError,KeyError) as e: return self.send(502,{'error':str(e)})
        # Prevent previous account chat history crossing an account switch in a second tab.
        if data.get('context_id')!=selected.get('context_id'): h=[]
        token=SNAPSHOT.set(selected)
        history_token=HISTORY_PROVIDER.set(sessions.get(self.token()).history if self.token() else None)
        try:
            result=chat(q.strip(),h); result['portfolio']=selected; self.send(200,result)
        except HTTPError as e: self.send(502,{'error':f'Ollama HTTP {e.code}; check ollama list and model creation.'})
        except (URLError,OSError,TimeoutError): self.send(503,{'error':'Ollama unavailable or timed out. Open Ollama and retry.'})
        except (ValueError,KeyError,TypeError): self.send(502,{'error':'Invalid or empty model response; retry a shorter question.'})
        finally: SNAPSHOT.reset(token); HISTORY_PROVIDER.reset(history_token)
if __name__=='__main__':
    server=ThreadingHTTPServer(('127.0.0.1',PORT),Handler)
    print(f'BrickIntel v2.4: http://127.0.0.1:{PORT}/ | model: {MODEL}',flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
