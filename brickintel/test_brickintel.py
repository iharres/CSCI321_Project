import unittest,json,threading
from unittest.mock import patch,MagicMock
from urllib.request import urlopen
from analytics import portfolio,scenario
from retrieval import search
from market_data import market_price,format_market
import app
class Tests(unittest.TestCase):
    def test_portfolio(self):
        p=portfolio(); self.assertEqual((p['total_cost'],p['total_value'],p['gain'],p['return_pct']),(1750,2100,350,20)); self.assertEqual(p['largest_theme'],'Icons'); self.assertEqual(p['theme_weight_pct']['Icons'],46.67)
    def test_scenario(self): self.assertEqual(scenario(12,40)['net_profit_before_tax'],58)
    def test_invalid_fee(self):
        with self.assertRaises(ValueError): scenario(101)
    def test_retrieval(self):
        self.assertEqual({r['number'] for r in search('compare Titanic and Millennium Falcon')['matches']},{'10294','75192'}); self.assertEqual(search('zzzzzz')['matches'],[])
    @patch('app.llm')
    def test_native(self,m):
        m.side_effect=[{'role':'assistant','content':'','tool_calls':[{'function':{'name':'selling_scenario','arguments':{'fee_pct':12,'shipping':40}}}]},{'content':'$58'}]
        r=app.chat('12% fee',[]); self.assertEqual(r['trace'][-1]['mode'],'model-selected tool'); self.assertEqual(r['trace'][-1]['result']['net_profit_before_tax'],58)
    @patch('app.llm')
    def test_fallback(self,m):
        m.side_effect=[{'content':'guess'},{'content':'$58'}]; r=app.chat('12% fee and $40 shipping',[]); self.assertEqual(r['trace'][-1]['mode'],'backend fallback'); self.assertEqual(r['trace'][-1]['result']['net_profit_before_tax'],58)
    @patch('market_data.urlopen')
    def test_market(self,m):
        m.return_value.__enter__.return_value.read.return_value=json.dumps({'data':{'avg_price':'562.4283','currency_code':'USD'}}).encode(); self.assertEqual(market_price('10294')['statistics']['avg_price'],'562.4283')
    @patch('market_data.urlopen')
    def test_java_camelcase(self,m):
        m.return_value.__enter__.return_value.read.return_value=json.dumps({'averagePrice':567.7884,'maxPrice':948.8029,'minPrice':316.1182,'quantityAveragePrice':567.7884,'totalQuantity':22,'unitQuantity':22,'sales':[{'unitPrice':316.1182,'quantity':1,'dateOrdered':'2024-02-26T08:46:19.710Z'},{'unitPrice':546.7528,'quantity':1,'dateOrdered':'2026-11-26T15:47:08.453Z'}]}).encode()
        r=market_price('10294'); self.assertEqual(r['statistics']['max_price'],948.8029); self.assertEqual(r['statistics']['min_price'],316.1182); self.assertEqual(r['statistics']['total_quantity'],22); self.assertEqual(r['historical_sales']['transaction_count'],2); self.assertEqual(r['historical_sales']['latest_sale_date'],'2026-11-26'); self.assertIn('567.79',format_market(r)); self.assertIn('Currency: Not reported',format_market(r))
    @patch('app.execute')
    @patch('app.llm')
    def test_direct_quote(self,m,e):
        m.return_value={'content':'guess','tool_calls':[{'function':{'name':'market_price','arguments':{'set_number':'10294'}}}]}
        e.return_value={'status':'backend response','set_number':'10294','source':'local endpoint','statistics':{'avg_price':567.7884,'min_price':316.1182,'max_price':948.8029},'note':'Backend response'}
        r=app.chat('Get live BrickLink price for 10294',[]); self.assertEqual(r['answer_source'],'verified backend formatter'); self.assertIn('948.80',r['answer']); self.assertEqual(m.call_count,1)
    def test_http(self):
        server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler); t=threading.Thread(target=server.serve_forever,daemon=True); t.start()
        try:
            with urlopen(f'http://127.0.0.1:{server.server_port}/?utm_source=chatgpt.com') as r: self.assertEqual(r.status,200)
        finally: server.shutdown();server.server_close();t.join()
if __name__=='__main__': unittest.main()
