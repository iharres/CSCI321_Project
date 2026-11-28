import json, threading, unittest
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from http.cookiejar import CookieJar
from urllib.request import build_opener, HTTPCookieProcessor, Request
from urllib.error import HTTPError
from unittest.mock import patch
import app,session_data
class Java(BaseHTTPRequestHandler):
    def out(self,code,obj,cookie=None):
        b=json.dumps(obj).encode();self.send_response(code);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(b)))
        if cookie:self.send_header('Set-Cookie',cookie)
        self.end_headers();self.wfile.write(b)
    def do_GET(self):
        auth=self.headers.get('Cookie','')
        if self.path=='/api/csrf':return self.out(200,{'token':'mock-csrf','headerName':'X-CSRF-TOKEN'},'PRE=1; Path=/')
        if 'JSESSIONID=' not in auth:return self.out(401,{})
        user='alice' if 'JSESSIONID=alice' in auth else 'bob'
        if self.path=='/api/session/me':return self.out(200,{'username':user})
        if self.path=='/api/portfolio/history?period=6M':return self.out(200,[{'date':'2026-06-01','value':500},{'date':'2026-11-01','value':700}])
        if self.path=='/api/portfolio':
            v=700 if user=='alice' else 800
            return self.out(200,{'totalCost':500,'currentValue':v,'sets':[{'setNumber':'10294','purchasePrice':500,'currentValue':v,'condition':'USED','user':{'username':user,'password':'mock-hash'}}]})
        self.out(404,{})
    def do_POST(self):
        d=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if self.headers.get('X-CSRF-TOKEN')!='mock-csrf' or 'PRE=1' not in self.headers.get('Cookie',''):return self.out(403,{})
        if self.path=='/api/session/login':
            if d.get('password')!='mock-password':return self.out(401,{})
            return self.out(200,{},'JSESSIONID='+d['username']+'; Path=/')
        if self.path=='/api/session/logout':return self.out(200,{},'JSESSIONID=; Max-Age=0; Path=/')
        self.out(404,{})
class SessionTests(unittest.TestCase):
    def setUp(self):
        self.java=ThreadingHTTPServer(('127.0.0.1',0),Java);self.app=ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
        self.threads=[]
        for s in (self.java,self.app):
            t=threading.Thread(target=s.serve_forever,daemon=True);t.start();self.threads.append(t)
        self.patch=patch.object(session_data,'BASE',f'http://127.0.0.1:{self.java.server_port}');self.patch.start();self.base=f'http://127.0.0.1:{self.app.server_port}'
    def tearDown(self):
        self.patch.stop();session_data.sessions.clear()
        for s in (self.java,self.app):s.shutdown();s.server_close()
    def client(self):return build_opener(HTTPCookieProcessor(CookieJar()))
    def req(self,c,path,body=None):
        r=Request(self.base+path,data=json.dumps(body).encode() if body is not None else None,headers={'Content-Type':'application/json'})
        with c.open(r) as f:return json.load(f)
    def login(self,c,user):return self.req(c,'/api/login',{'username':user,'password':'mock-password'})
    def test_login_isolation_logout(self):
        a,b=self.client(),self.client();self.assertEqual(self.login(a,'alice')['total_value'],700);self.assertEqual(self.login(b,'bob')['total_value'],800)
        self.assertEqual(self.req(a,'/api/portfolio')['total_value'],700);self.assertEqual(self.req(b,'/api/portfolio')['total_value'],800)
        self.req(a,'/api/logout',{});self.assertEqual(self.req(a,'/api/portfolio')['total_value'],2100);self.assertEqual(self.req(b,'/api/portfolio')['total_value'],800)
    def test_invalid_password(self):
        with self.assertRaises(HTTPError) as e:self.req(self.client(),'/api/login',{'username':'alice','password':'wrong'})
        self.assertEqual(e.exception.code,401)
    def test_id_override_rejected(self):
        with self.assertRaises(HTTPError) as e:self.req(self.client(),'/api/portfolio?userId=2')
        self.assertEqual(e.exception.code,400)
    @patch('app.llm',return_value={'content':'Test response'})
    def test_chat_snapshot(self,m):
        a=self.client();self.login(a,'alice');p=self.req(a,'/api/chat',{'question':'Analyze my portfolio'})
        self.assertEqual(p['portfolio']['total_value'],700);self.assertEqual(p['trace'][-1]['result']['total_value'],700)

    def test_history(self):
        a=self.client();self.login(a,'alice');r=self.req(a,'/api/chat',{'question':'Show my portfolio history over 6 months'})
        self.assertEqual(r['trace'][-1]['result']['value_change_pct'],40);self.assertIn('not actual historical account balances',r['answer'])
    def test_history_demo(self):
        r=self.req(self.client(),'/api/chat',{'question':'Show my portfolio history'});self.assertIn('Sign in',r['answer'])
    def test_no_password_hash(self):
        p=self.login(self.client(),'alice');self.assertNotIn('mock-hash',json.dumps(p));self.assertEqual(p['sets'][0]['condition'],'USED')
    @patch('tools.market_price')
    def test_condition_routing(self,m):
        from analytics import SNAPSHOT
        from tools import execute
        a=self.client();p=self.login(a,'alice');t=SNAPSHOT.set(p)
        try:
            execute('market_price',{'set_number':'10294'});m.assert_called_once_with('10294','USED')
        finally: SNAPSHOT.reset(t)
    @patch('app.llm',return_value={'content':'Test answer'})
    def test_cross_account_history(self,m):
        a=self.client();p=self.login(a,'alice');self.login(a,'bob');self.req(a,'/api/chat',{'question':'Analyze my portfolio','context_id':p['context_id'],'history':[{'role':'user','content':'old account private chat'}]});self.assertNotIn('old account private chat',str(m.call_args))
