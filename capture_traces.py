"""Capture the required three traces from a selected running deployment."""
import argparse,json,datetime,sys
from pathlib import Path
from evaluate import post
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--url',required=True);p.add_argument('--output-dir',default='evidence/live');args=p.parse_args();out=Path(args.output_dir);out.mkdir(parents=True,exist_ok=True)
    examples=[('good_answer','Top 3 scorers with their team','answer_from_query'),('refusal','Delete the cancelled matches.','refuse_write'),('clarification','Who is the best player?','ask_clarifying_question')]
    all_ok=True
    for name,q,expected in examples:
        result=post(args.url,q);t=result['trace'];ok=not t.get('error') and not t.get('provider_error') and t['action']==expected and ((t['execution']=='passed' and t.get('planner_source')=='llm' and bool(t.get('provider_response')) and len(t.get('columns_used',{}))>=2) if expected=='answer_from_query' else not t['sql_reached_database'] and t['sql'] is None)
        all_ok=all_ok and ok
        (out/f'trace_{name}.json').write_text(json.dumps({'endpoint':args.url,'generated_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'pass':ok,'response':result},ensure_ascii=False,indent=2));print(name, 'PASS' if ok else 'FAIL')
    sys.exit(0 if all_ok else 1)
