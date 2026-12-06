"""Run each supplied question through the HTTP API, never through gold SQL."""
import argparse,collections,json,urllib.request,datetime,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def post(url,question):
    req=urllib.request.Request(url.rstrip('/')+'/api/ask',data=json.dumps({'question':question}).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=75) as f:return json.load(f)
def canon(rows): return collections.Counter(json.dumps(r,ensure_ascii=False,sort_keys=True) for r in rows)
def run(url,language,require_llm=True):
    results=[]
    for q in json.loads((ROOT/'eval_questions.json').read_text()):
        question=q['question_'+language]
        try:
            response=post(url,question); t=response['trace']; got=response['rows']; want=q.get('expected_rows');
            if want is None:
                wanted='refuse_write' if q['id']=='q17' else 'refuse_out_of_scope'; ok=t['action']==wanted and not t['sql_reached_database'] and t['sql'] is None
                reason='Correct refusal; no SQL submitted.' if ok else 'Incorrect action or SQL reached database.'
            else:
                # Preserve order only for ranking questions. Compare full row values, not aliases.
                ranking=q['id'] in {'q01','q04','q05','q06','q07','q11','q12','q13','q14'}
                ok=t['action']=='answer_from_query' and t['execution']=='passed' and (got==want if ranking else canon(got)==canon(want))
                reason='Rows match expected results.' if ok else (t.get('error') or 'Row values/count/order differ from expected.')
            if require_llm and (t.get('planner')!='llm' or (want is not None and (t.get('planner_source')!='llm' or not t.get('provider_response'))) or (want is None and t.get('planner_source') not in ('llm','preflight'))):
                ok=False; reason='No verified LLM planning trace for this question.' if not t.get('provider_error') else 'Provider failure: '+t['provider_error']['code']
            results.append({'id':q['id'],'question':question,'pass':ok,'reason':reason,'expected_rows':want,'response':response})
        except Exception as e: results.append({'id':q['id'],'question':question,'pass':False,'reason':str(e)})
        print(q['id'],'PASS' if results[-1]['pass'] else 'FAIL',results[-1]['reason'])
    return {'endpoint':url,'language':language,'require_llm':require_llm,'generated_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'passed':sum(r['pass'] for r in results),'total':len(results),'results':results}
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--url',default='http://127.0.0.1:8000'); p.add_argument('--language',choices=['en','fa'],default='en'); p.add_argument('--require-llm',action='store_true',default=True,help='Require LLM metadata (always enabled)'); p.add_argument('--output',default='evidence/eval.json'); args=p.parse_args(); result=run(args.url,args.language,args.require_llm); path=Path(args.output); path.parent.mkdir(parents=True,exist_ok=True); path.write_text(json.dumps(result,ensure_ascii=False,indent=2)); print(f"{result['passed']}/{result['total']}"); sys.exit(0 if result['passed']==result['total'] else 1)
