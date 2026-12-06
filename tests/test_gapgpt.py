import io,json,os,sys,unittest,urllib.error
from collections import deque
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import model,service

class Response(io.BytesIO):
    def __init__(self,data): super().__init__(json.dumps(data).encode())

def completion(plan,**kwargs):
    return Response({'model':'test-model','usage':{'prompt_tokens':200,'completion_tokens':20,'total_tokens':220},'choices':[{'message':{'content':json.dumps(plan)},'finish_reason':'stop'}],**kwargs})

class GapGPTTests(unittest.TestCase):
    def setUp(self):
        self.env=patch.dict(os.environ,{'LLM_PROVIDER':'gapgpt','GAPGPT_API_KEY':'test-secret','PLANNER_MODE':'llm'},clear=True); self.env.start(); self.addCleanup(self.env.stop)
    def mock_request(self,side_effect):
        op=Mock(side_effect=side_effect); p=patch('model.urllib.request.build_opener',return_value=SimpleNamespace(open=op)); p.start(); self.addCleanup(p.stop); return op
    def test_default_configuration(self):
        self.assertEqual(model.config(),('gapgpt','https://api.gapgpt.app/v1','gapgpt-deepseek-v4.1-flash','test-secret')); self.assertNotIn('test-secret',str(model.public_config()))
    def test_wrong_host_never_sent(self):
        op=self.mock_request([])
        with patch.dict(os.environ,{'LLM_BASE_URL':'https://api.gapgptapi.com/v1'}):
            with self.assertRaisesRegex(model.ProviderError,'unapproved_gapgpt_host'): model.list_models()
        op.assert_not_called()
    def test_no_redirect(self):
        self.assertIsNone(model.NoRedirect().redirect_request(None,None,302,'',{},'https://unknown.example'))
    def test_list_models(self):
        op=self.mock_request([Response({'data':[{'id':'a'},{'id':'b'},{'id':'a'}]})]); self.assertEqual(model.list_models(),['a','b']); req=op.call_args.args[0]; self.assertEqual(req.full_url,'https://api.gapgpt.app/v1/models'); self.assertEqual(req.get_header('Authorization'),'Bearer test-secret')
    def test_real_contract_mock(self):
        op=self.mock_request([completion({'action':'answer_from_query','intent':'Count teams','sql':'SELECT COUNT(*) AS n FROM team','message':''})]); r=service.ask('How many teams are there?'); self.assertEqual(r['rows'],[[18]]); t=r['trace']; self.assertEqual(t['planner_source'],'llm'); self.assertEqual(t['provider_response']['usage']['total_tokens'],220); self.assertNotIn('test-secret',json.dumps(r)); req=op.call_args.args[0]; self.assertEqual(req.full_url,'https://api.gapgpt.app/v1/chat/completions'); self.assertNotIn('test-secret',req.data.decode()); self.assertNotIn('expected_rows',req.data.decode())
    def test_malformed_plan_fails_closed(self):
        self.mock_request([completion({'action':'answer_from_query','sql':'DELETE FROM team'})]); r=service.ask('List teams'); self.assertEqual(r['trace']['provider_error']['code'],'invalid_plan_schema'); self.assertFalse(r['trace']['sql_reached_database'])
    def test_401_no_retry_no_leak(self):
        op=self.mock_request([urllib.error.HTTPError('https://api.gapgpt.app/v1/chat/completions',401,'bad',{},io.BytesIO(b'test-secret'))]); r=service.ask('List teams'); self.assertEqual(r['trace']['provider_error']['code'],'authentication_failed'); self.assertNotIn('test-secret',json.dumps(r)); self.assertEqual(op.call_count,1)
    def test_429_bounded_retry(self):
        op=self.mock_request([urllib.error.HTTPError('https://api.gapgpt.app/v1/models',429,'busy',{'Retry-After':'0'},io.BytesIO()),Response({'data':[{'id':'ok'}]})]); self.assertEqual(model.list_models(),['ok']); self.assertEqual(op.call_count,2)
    def test_network_failure_no_local_fallback(self):
        self.mock_request([urllib.error.URLError('DNS failure')]); r=service.ask('List teams'); self.assertEqual(r['trace']['provider_error']['code'],'network_unavailable'); self.assertFalse(r['trace']['sql_reached_database']); self.assertEqual(r['trace']['planner_source'],'llm')
    def test_preflight_no_provider_call(self):
        op=self.mock_request([]); r=service.ask('Delete matches'); self.assertEqual(r['trace']['planner_source'],'preflight'); op.assert_not_called()

    def test_completion_budget_counts_retries_and_expires(self):
        busy = urllib.error.HTTPError('https://api.gapgpt.app/v1/chat/completions',
                                     429, 'busy', {'Retry-After': '0'}, io.BytesIO())
        plan = {'action': 'answer_from_query', 'intent': 'Count teams',
                'sql': 'SELECT COUNT(*) FROM team', 'message': ''}
        opener = self.mock_request([busy, completion(plan)])
        with patch.dict(os.environ, {'LLM_REQUESTS_PER_HOUR': '1'}), \
                patch.object(model, 'completion_attempts', deque()), \
                patch('model.time.monotonic', return_value=100) as clock:
            with self.assertRaises(model.ProviderError) as error:
                model.complete([])
            self.assertEqual(error.exception.code, 'request_budget_exhausted')
            self.assertEqual(error.exception.retry_after, 3600)
            self.assertEqual(opener.call_count, 1)
            clock.return_value += 3600
            model.complete([])
            self.assertEqual(opener.call_count, 2)

if __name__=='__main__':unittest.main()
