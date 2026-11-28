"""Loopback-only per-browser Spring Boot session bridge. No passwords persisted."""
import json, secrets, time, threading
from datetime import date
from analytics import SNAPSHOT
from account_data import amount
from http.cookiejar import CookieJar
from urllib.request import Request, build_opener, HTTPCookieProcessor, HTTPRedirectHandler, ProxyHandler
from urllib.error import HTTPError, URLError
from account_data import normalize
BASE='http://localhost:8080'
TTL=3600
sessions={}
lock=threading.Lock()
class AuthError(ValueError): pass
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
class Session:
    def __init__(self):
        self.jar=CookieJar(); self.opener=build_opener(ProxyHandler({}),HTTPCookieProcessor(self.jar),NoRedirect());self.lock=threading.RLock();self.touched=time.monotonic();self.username='';self.context_id=secrets.token_urlsafe(16)
    def request(self,path,body=None,csrf=None):
        headers={'Accept':'application/json'}
        if body is not None: headers['Content-Type']='application/json'
        if csrf: headers[csrf[0]]=csrf[1]
        req=Request(BASE+path,data=None if body is None else json.dumps(body).encode(),headers=headers)
        try:
            with self.opener.open(req,timeout=60) as r:
                raw=r.read(2_000_001)
                if len(raw)>2_000_000: raise ValueError('Backend response too large.')
                return json.loads(raw) if raw else None
        except HTTPError as e:
            if e.code in (401,403): raise AuthError(f'Spring Boot rejected {path} (HTTP {e.code}). Check login or CSRF configuration.') from None
            raise ValueError(f'Spring Boot {path} returned HTTP {e.code}.') from None
        except (URLError,OSError): raise ValueError('Spring Boot unavailable on localhost:8080.') from None
        except json.JSONDecodeError: raise ValueError(f'Unexpected JSON from {path}.') from None
    def csrf(self):
        d=self.request('/api/csrf')
        if not isinstance(d,dict) or not isinstance(d.get('token'),str) or not d['token'] or not isinstance(d.get('headerName'),str) or d['headerName'].lower() not in ('x-csrf-token','x-xsrf-token','x-csrftoken'):
            raise ValueError('Unexpected CSRF response; expected token and headerName from /api/csrf.')
        return d['headerName'],d['token']
    def login(self,username,password):
        self.request('/api/session/login',{'username':username,'password':password},self.csrf())
        me=self.request('/api/session/me')
        if not isinstance(me,dict) or me.get('username')!=username: raise AuthError('Session could not be verified.')
        self.username=str(me.get('username') or username)[:100]
        return self.portfolio()
    def portfolio(self):
        with self.lock:
            p=normalize(self.request('/api/portfolio'),self.username)
            p['context_id']=self.context_id
            return p
    def history(self,period='6M'):
        if period not in ('1M','3M','6M','12M'): raise ValueError('Unsupported history period.')
        with self.lock:
            rows=self.request('/api/portfolio/history?period='+period)
        if not isinstance(rows,list) or len(rows)>5000: raise ValueError('Unexpected portfolio history response.')
        points=[]
        for row in rows:
            if not isinstance(row,dict): raise ValueError('Invalid history point.')
            points.append((date.fromisoformat(row['date']).isoformat(),amount(row['value'])))
        points.sort()
        first=points[0] if points else None; last=points[-1] if points else None
        return {'source':'Authenticated Spring Boot portfolio history endpoint','period':period,'point_count':len(points),'first':first,'last':last,'value_change_pct':round(100*(last[1]/first[1]-1),2) if first and first[1] else None,'note':'Reconstructed historical values of currently held sets, not actual historical account balances or realized investment returns. Only dates with prices for all holdings are included.'}
    def logout(self):
        with self.lock:
            try: self.request('/api/session/logout',{},self.csrf())
            finally: self.jar.clear()
def create(username,password):
    s=Session()
    try: p=s.login(username,password)
    except Exception:
        try: s.logout()
        except Exception: pass
        raise
    token=secrets.token_urlsafe(32)
    with lock:
        for k,v in list(sessions.items()):
            if time.monotonic()-v.touched>TTL: sessions.pop(k,None)
        if len(sessions)>=100: raise ValueError('Too many local sessions; restart BrickIntel.')
        sessions[token]=s
    return token,p
def get(token):
    with lock:
        s=sessions.get(token)
        if not s or time.monotonic()-s.touched>TTL:
            sessions.pop(token,None);raise AuthError('Session expired; sign in again or select demo mode.')
        s.touched=time.monotonic();return s
def remove(token):
    with lock: s=sessions.pop(token,None)
    if s: s.logout()
