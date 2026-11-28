import unittest
from datetime import date
from unittest.mock import patch
from market_data import summarize_sales
from investment_score import score_market,format_score
import app

DATES='2022-06-12 2024-02-26 2024-10-29 2025-01-13 2025-01-14 2025-03-13 2025-06-11 2025-06-13 2025-06-13 2026-01-29 2026-05-30 2026-06-05 2026-06-12 2026-07-03 2026-07-07 2026-08-08 2026-08-09 2026-08-17 2026-08-23 2026-08-26 2026-09-20 2026-11-26'.split()
PRICES=[739.99,316.1182,323.3556,460,460,490,420,430,430,443.591,527.5034,948.8029,590,699.99,720.1896,545.2375,579.98,700,775,643.491,701.342,546.7528]
ROWS=[{'dateOrdered':d+'T12:00:00Z','unitPrice':p,'quantity':1} for d,p in zip(DATES,PRICES)]
def fixture(rows=ROWS,stats=None):
    return {'status':'backend response','set_number':'10294','statistics':stats or {},'source':'local endpoint','historical_sales':summarize_sales(rows,date(2026,11,28))}
class ScoreTests(unittest.TestCase):
    def test_titanic(self):
        r=score_market(fixture()); self.assertEqual(r['status'],'provisional'); self.assertEqual(r['metrics']['last_five_median'],700); self.assertEqual(r['metrics']['preceding_five_median'],590); self.assertEqual(r['metrics']['transactions_past_90_calendar_days'],2); self.assertAlmostEqual(r['score'],54.12,places=1); self.assertIn('provisional',format_score(r))
    def test_short_history(self): self.assertEqual(score_market(fixture(ROWS[:9]))['status'],'unscored')
    def test_no_backend(self): self.assertEqual(score_market({'status':'unavailable'})['status'],'unscored')
    def test_known_metadata(self): self.assertEqual(score_market(fixture(stats={'currency_code':'USD','new_or_used':'N'}))['status'],'experimental')
    def test_future_excluded(self): self.assertEqual(fixture(ROWS+[{'dateOrdered':'2027-01-01','unitPrice':1000000,'quantity':1}])['historical_sales']['transaction_count'],22)
    @patch('app.execute')
    @patch('app.llm')
    def test_explicit_route(self,llm,execute):
        execute.return_value=score_market(fixture()); r=app.chat('Calculate the BrickIntel investment score for Titanic 10294.',[]); self.assertEqual(r['trace'][-1]['mode'],'explicit backend routing'); self.assertEqual(r['answer_source'],'deterministic research score'); llm.assert_not_called()
    @patch('app.execute')
    @patch('app.llm')
    def test_model_tool(self,llm,execute):
        llm.return_value={'tool_calls':[{'function':{'name':'investment_score','arguments':{'set_number':'10294'}}}]}; execute.return_value=score_market(fixture()); r=app.chat('Evaluate Titanic historical transactions',[]); self.assertEqual(r['trace'][-1]['mode'],'model-selected tool'); self.assertIn('provisional',r['answer'])
if __name__=='__main__': unittest.main()
