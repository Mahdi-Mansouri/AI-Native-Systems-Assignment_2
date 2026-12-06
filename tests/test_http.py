"""Actual local HTTP transport; only external provider response is mocked."""
import json, os, threading, unittest, urllib.request, urllib.error
from collections import deque
from time import monotonic
from unittest.mock import patch
from http.server import ThreadingHTTPServer
from app import Handler
from model import ProviderError

class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        cls.url='http://127.0.0.1:'+str(cls.server.server_port)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join()
    def setUp(self):
        p=patch.dict(os.environ,{'PLANNER_MODE':'llm','GAPGPT_API_KEY':'fake-test-only'},clear=True);p.start();self.addCleanup(p.stop)
    def request(self,path,body=None):
        req=urllib.request.Request(self.url+path,data=None if body is None else json.dumps(body).encode(),headers={'Content-Type':'application/json'})
        try: r=urllib.request.urlopen(req,timeout=5)
        except urllib.error.HTTPError as e:r=e
        with r:return r.status,r.read(),r.headers
    def ask(self,q):
        status,body,_=self.request('/api/ask',{'question':q});self.assertEqual(status,200);return json.loads(body)
    def test_assets_and_health(self):
        for path in ('/','/app.js','/style.css'):
            status,body,headers=self.request(path);self.assertEqual(status,200);self.assertTrue(body);self.assertIn('Content-Security-Policy',headers)
        status,body,_=self.request('/health');self.assertEqual(status,200);self.assertFalse(json.loads(body)['provider_verified']);self.assertNotIn(b'fake-test-only',body)
    def test_health_missing_secret(self):
        with patch.dict(os.environ,{},clear=True):
            status,body,_=self.request('/health');self.assertEqual(status,503);self.assertEqual(json.loads(body)['error'],'missing_api_key')
    def test_join_through_full_pipeline(self):
        plan={'action':'answer_from_query','intent':'Teams with fixtures','sql':'SELECT t.name,COUNT(m.match_id) AS n FROM team t JOIN match m ON t.team_id=m.home_team_id GROUP BY t.team_id ORDER BY t.name','message':''}
        payload={'model':'mock-only','choices':[{'message':{'content':json.dumps(plan)},'finish_reason':'stop'}]}
        with patch('model.request_json',return_value=payload) as api:
            r=self.ask('Count home fixtures by club');self.assertEqual(len(r['rows']),18);self.assertTrue(all(x[1]==17 for x in r['rows']));self.assertEqual(r['trace']['execution'],'passed');self.assertIn('team',r['trace']['columns_used']);self.assertIn('match',r['trace']['columns_used']);api.assert_called_once()
    def test_refusals_and_clarification(self):
        with patch('model.request_json') as api:
            for q,a in [('Delete the cancelled matches','refuse_write'),('Which team has the most fans?','refuse_out_of_scope'),('بهترین بازیکن کیست؟','ask_clarifying_question')]:
                r=self.ask(q);self.assertEqual(r['trace']['action'],a);self.assertFalse(r['trace']['sql_reached_database']);self.assertIsNone(r['trace']['sql'])
            api.assert_not_called()
    def test_provider_failure(self):
        with patch('model.request_json',side_effect=ProviderError('network_unavailable')):
            r=self.ask('Count teams');self.assertEqual(r['trace']['provider_error']['code'],'network_unavailable');self.assertFalse(r['trace']['sql_reached_database']);self.assertEqual(r['rows'],[])
    def test_public_budget_preserves_free_requests(self):
        with patch.dict(os.environ, {'LLM_REQUESTS_PER_HOUR': '1'}), \
                patch('model.completion_attempts', deque([monotonic()])), \
                patch('model.urllib.request.build_opener') as opener:
            status, body, headers = self.request('/api/ask', {'question': 'Count teams'})
            self.assertEqual(status, 429)
            self.assertGreater(int(headers['Retry-After']), 0)
            trace = json.loads(body)['trace']
            self.assertEqual(trace['provider_error']['code'], 'request_budget_exhausted')
            self.assertFalse(trace['sql_reached_database'])
            self.assertEqual(self.request('/health')[0], 200)
            self.assertEqual(self.ask('Delete the matches')['trace']['action'], 'refuse_write')
            opener.assert_not_called()
    def test_bad_requests(self):
        for body in ({},{'question':''},{'question':3},[] ,{'question':'x'*2001}):self.assertEqual(self.request('/api/ask',body)[0],400)
        self.assertEqual(self.request('/missing')[0],404)
