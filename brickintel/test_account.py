import unittest,json,threading
from unittest.mock import patch
from urllib.request import urlopen,Request
from account_data import normalize
from analytics import SNAPSHOT,portfolio,scenario
import app
RAW={'totalCost':500,'currentValue':700,'sets':[{'setNumber':'10294','name':'Titanic','purchasePrice':500,'currentValue':700}]}
class AccountTests(unittest.TestCase):
    def test_normalize(self):
        p=normalize(RAW,'3');self.assertEqual(p['total_value'],700);self.assertEqual(p['sets'][0]['theme'],'Icons');self.assertIsNone(p['currency'])
    def test_aggregate_quantity(self):
        raw={'totalCost':300,'currentValue':280,'sets':[{'setNumber':'10302','quantity':2,'purchasePrice':300,'currentValue':280}]};p=normalize(raw,'3');self.assertEqual(p['sets'][0]['unit_cost'],150);self.assertEqual(p['total_value'],280)
    def test_unit_quantity(self):
        raw={'totalCost':300,'currentValue':280,'sets':[{'setNumber':'10302','quantity':2,'purchasePrice':150,'currentValue':140}]};self.assertEqual(normalize(raw,'3')['total_value'],280)
    def test_bad_totals(self):
        with self.assertRaises(ValueError):normalize({**RAW,'totalCost':1},'3')
    def test_empty(self):
        self.assertIsNone(normalize({'totalCost':0,'currentValue':0,'sets':[]},'3')['return_pct'])
    @patch('app.llm')
    def test_snapshot_tools(self,m):
        m.side_effect=[{'content':'','tool_calls':[{'function':{'name':'selling_scenario','arguments':{'fee_pct':10,'shipping':0}}}]},{'content':'130'}];token=SNAPSHOT.set(normalize(RAW,'3'))
        try:
            r=app.chat('10% fee',[]);self.assertEqual(r['trace'][-1]['result']['net_profit_before_tax'],130)
        finally: SNAPSHOT.reset(token)
        self.assertEqual(portfolio()['total_cost'],1750)
