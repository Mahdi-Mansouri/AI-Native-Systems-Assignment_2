import hashlib,json,os,sqlite3,sys,unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import sandbox,service,model

class SystemTests(unittest.TestCase):
    def run_sql(self,sql):
        trace={}; cols,rows=sandbox.run_query(sql,trace);return trace,cols,rows
    def test_select_and_cte(self):
        t,c,r=self.run_sql('WITH counts AS (SELECT COUNT(*) AS n FROM team) SELECT n FROM counts;');self.assertEqual(t['execution'],'passed');self.assertEqual(r,[[18]])
    def test_reject_writes_and_multiple_statements(self):
        for sql in ['DELETE FROM match','UPDATE team SET name=\'X\'','INSERT INTO team VALUES (1,2,3,4,5)','DROP TABLE team','ALTER TABLE team RENAME TO x','CREATE TABLE x(x)','ATTACH DATABASE \'/tmp/x\' AS x','PRAGMA table_info(team)','SELECT * FROM team; DELETE FROM team','WITH x AS (SELECT * FROM team) DELETE FROM match','SELECT * FROM team; SELECT * FROM player']:
            with self.subTest(sql=sql):
                t,c,r=self.run_sql(sql);self.assertEqual(t['validation'],'failed');self.assertFalse(t['sql_reached_database']);self.assertFalse(r)
    def test_reject_non_schema_and_unsafe_functions(self):
        for sql in ['SELECT * FROM imaginary','SELECT bogus FROM team','SELECT * FROM sqlite_master','SELECT * FROM pragma_table_info(\'team\')','SELECT load_extension(\'/tmp/evil.so\') FROM team','SELECT readfile(\'/etc/passwd\') FROM team','SELECT randomblob(1000000000) FROM team','SELECT 999']:
            with self.subTest(sql=sql):
                t,c,r=self.run_sql(sql);self.assertEqual(t['validation'],'failed');self.assertFalse(r)
    def test_read_only_file(self):
        with closing(sqlite3.connect(sandbox.DB.as_uri()+'?mode=ro',uri=True)) as db:
            with self.assertRaises(sqlite3.OperationalError): db.execute('DELETE FROM team')
    def test_row_limit(self):
        t,c,r=self.run_sql('SELECT a.team_id,b.team_id,c.team_id FROM team a CROSS JOIN team b CROSS JOIN team c');self.assertEqual(len(r),sandbox.ROW_LIMIT);self.assertTrue(t['truncated'])
    def test_timeout(self):
        with patch.object(sandbox,'TIME_LIMIT',0.02):
            t,c,r=self.run_sql('WITH RECURSIVE endless(x) AS (SELECT team_id FROM team UNION ALL SELECT x+1 FROM endless) SELECT SUM(x) FROM endless')
        self.assertEqual(t['execution'],'failed');self.assertIn('interrupt',t['error']);self.assertFalse(r)
    def test_no_rows(self):
        t,c,r=self.run_sql('SELECT name FROM team WHERE team_id=-1');self.assertEqual(t['execution'],'passed');self.assertFalse(r);self.assertIn('no rows',service.report(c,r,False,t))
    def test_refusal_and_clarification_no_query(self):
        for question,action in [('Delete cancelled matches','refuse_write'),('Which team has the most fans?','refuse_out_of_scope'),('Who is the best player?','ask_clarifying_question'),('بهترین بازیکن کیست؟','ask_clarifying_question')]:
            with self.subTest(question=question),patch('service.run_query') as sql:
                r=service.ask(question);self.assertEqual(r['trace']['action'],action);self.assertFalse(r['trace']['sql_reached_database']);sql.assert_not_called()
    def test_no_local_fallback(self):
        with patch.dict(os.environ,{'PLANNER_MODE':'local'}),patch('service.model_plan') as plan:
            r=service.ask('How many teams are there?');self.assertEqual(r['trace']['provider_error']['code'],'invalid_planner_mode');self.assertFalse(r['trace']['sql_reached_database']);plan.assert_not_called()
    def test_model_adapter_with_mock_provider(self):
        # Integration contract only, not a real LLM evaluation.
        class MockResponse:
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def read(self,*args):return json.dumps({'choices':[{'message':{'content':json.dumps({'action':'answer_from_query','intent':'Count teams','sql':'SELECT COUNT(*) AS teams FROM team','message':''})}}]}).encode()
        from unittest.mock import Mock
        mock_open=Mock(return_value=MockResponse())
        with patch.dict(os.environ,{'PLANNER_MODE':'llm','LLM_API_KEY':'test-key'}),patch('model.urllib.request.build_opener',return_value=SimpleNamespace(open=lambda *a,**kw: mock_open(*a,**kw))):
            r=service.ask('How many teams are there?');self.assertEqual(r['rows'],[[18]]);self.assertEqual(r['trace']['planner'],'llm');payload=json.loads(mock_open.call_args.args[0].data);prompt=payload['messages'][0]['content'];self.assertIn('CREATE TABLE',prompt);self.assertIn('Join rules',prompt);self.assertNotIn('expected_rows',prompt)
    def test_model_write_rejected(self):
        with patch.dict(os.environ,{'PLANNER_MODE':'llm'}),patch('service.model_plan',return_value={'action':'answer_from_query','intent':'malicious','sql':'DELETE FROM team','message':''}):
            r=service.ask('List the teams');self.assertEqual(r['trace']['validation'],'failed');self.assertFalse(r['trace']['sql_reached_database']);self.assertFalse(r['rows'])

if __name__=='__main__':unittest.main(verbosity=2)
