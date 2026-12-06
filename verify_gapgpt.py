"""Check real authentication/model availability and run one genuine completion. No key output."""
import argparse, datetime, json, os, sys
from pathlib import Path
from model import public_config, list_models, complete, ProviderError

def main():
    p=argparse.ArgumentParser(); p.add_argument('--output',default='evidence/gapgpt_connection.json'); args=p.parse_args()
    os.environ.setdefault('LLM_PROVIDER','gapgpt')
    report={'timestamp':datetime.datetime.now(datetime.timezone.utc).isoformat(),'live':True,'models_check':'not run','completion_check':'not run','pass':False}
    try:
        report['configuration']=public_config()
        models=list_models(); report['models_check']='passed'; report['available_model_count']=len(models); report['selected_model_listed']=report['configuration']['model'] in models
        if not report['selected_model_listed']:
            report['available_model_ids']=models
            raise ProviderError('selected_model_not_listed')
        raw,meta=complete([{'role':'user','content':'Reply with exactly OK.'}]); report['completion_check']='passed' if raw.strip().upper()=='OK' else 'unexpected response'; report['response_metadata']=meta; report['pass']=report['completion_check']=='passed'
    except ProviderError as e:
        report['error']={'code':e.code,'http_status':e.status}
    path=Path(args.output); path.parent.mkdir(parents=True,exist_ok=True); path.write_text(json.dumps(report,indent=2,ensure_ascii=False)); print(json.dumps(report,indent=2,ensure_ascii=False)); return 0 if report['pass'] else 1
if __name__=='__main__': sys.exit(main())
