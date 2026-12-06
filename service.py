"""Pipeline and deterministic, row-grounded report generation."""
import os,re,time,uuid
from planner import preflight,action
from model import model_plan, ProviderError, public_config
from sandbox import run_query, ROW_LIMIT, TIME_LIMIT

def mode(): return "llm"

def validate_mode():
    if os.getenv("PLANNER_MODE", "llm") != "llm": raise ProviderError("invalid_planner_mode")

def report(columns,rows,fa,trace):
    if not rows: return 'هیچ ردیفی یافت نشد.' if fa else 'The query returned no rows.'
    # Only returned cell values are rendered, with no second model hallucination.
    def val(v): return ('ناموجود' if fa else 'not available') if v is None else str(v)
    lines=[' • '.join(f'{c.replace("_"," ")}: {val(v)}' for c,v in zip(columns,row)) for row in rows[:8]]
    prefix='نتیجه بر اساس داده‌های بازگشتی:' if fa else 'Results from the database:'
    if len(rows)>8: lines.append('همهٔ ردیف‌ها در جدول آمده‌اند.' if fa else 'See the table for the remaining rows.')
    if trace['truncated']: lines.append('نتایج به سقف مجاز محدود شده‌اند.' if fa else 'Results are truncated at the sandbox row limit.')
    if 'minutes_played' in ' '.join(sum(trace['columns_used'].values(),[])) or 'v_player_minutes' in trace['columns_used']: lines.append('دقایق بازی تقریبی هستند.' if fa else 'Playing minutes are approximate (regulation time only).')
    return prefix+'\n'+'\n'.join(lines)

def ask(question):
    if not isinstance(question,str) or not question.strip() or len(question)>2000: raise ValueError('Question must contain 1–2000 characters')
    start=time.monotonic(); fa=bool(re.search('[\u0600-\u06ff]',question)); engine=mode()
    trace={'trace_id':uuid.uuid4().hex,'question':question,'planner':engine,'intent':'','action':'','sql':None,'validation':'not run','dry_run':'not run','execution':'not run','row_count':0,'columns_used':{},'query_plan':[],'truncated':False,'sql_reached_database':False,'row_limit':ROW_LIMIT,'time_limit_seconds':TIME_LIMIT}
    cols=[]; rows=[]
    try:
        validate_mode()
        plan=preflight(question)
        trace['planner_source']='preflight' if plan else engine
        if engine=='llm' and not plan: trace['provider_config']=public_config()
        plan=plan or model_plan(question)
    except ProviderError as exc:
        trace['provider_error']={'code':exc.code,'http_status':exc.status}
        if exc.retry_after is not None:
            trace['provider_error']['retry_after_seconds'] = exc.retry_after
        trace['error']='Planner unavailable or invalid response'; plan=action('ask_clarifying_question','Planner unavailable','The query planner is unavailable. Could you try again after the model connection is restored?')
    except Exception:
        trace['error']='Planner unavailable or invalid response'; plan=action('ask_clarifying_question','Planner unavailable','The query planner is unavailable. Could you try again after the model connection is restored?')
    if '_provider_meta' in plan: trace['provider_response']=plan['_provider_meta']
    trace.update({k:plan[k] for k in ('intent','action','sql')})
    if plan['action']=='answer_from_query':
        cols,rows=run_query(plan['sql'],trace)
        if trace['execution']=='passed': text=report(cols,rows,fa,trace)
        else:
            trace['action']='ask_clarifying_question'; text='The generated query could not be safely executed. Could you rephrase your question?' if not fa else 'اجرای امن پرس‌وجو ممکن نشد. آیا می‌توانید سؤال را دقیق‌تر بیان کنید؟'
    else:
        # Never pass free-form model refusal facts through. Only a clarification may use the model message.
        text=plan['message']
        if trace['action']=='refuse_write': text='The database is read-only. I cannot change or delete records.' if not fa else 'پایگاه داده فقط خواندنی است و نمی‌توانم رکوردها را تغییر دهم یا حذف کنم.'
        if trace['action']=='refuse_out_of_scope': text='The database does not contain that information.' if not fa else 'این اطلاعات در پایگاه داده موجود نیست.'
        if fa and trace['action']=='ask_clarifying_question' and not re.search('[\u0600-\u06ff]',text): text='کدام آمار، تیم، بازیکن یا معیار (گل، کلین‌شیت یا دقایق بازی) را در نظر دارید؟'
    trace['duration_ms']=round((time.monotonic()-start)*1000,1)
    return {'answer':text,'columns':cols,'rows':rows,'trace':trace}
