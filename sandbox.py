"""SQLite safety boundary. No user-supplied path or connection options."""
import re, sqlite3, time
from pathlib import Path
from contextlib import closing
ROOT = Path(__file__).resolve().parent
DB = ROOT / 'football.db'
ROW_LIMIT = 500
TIME_LIMIT = 2.0
TABLES = set(re.findall(r'CREATE\s+(?:TABLE|VIEW)\s+(\w+)', (ROOT/'schema.sql').read_text(), re.I))
FUNCTIONS = set('abs avg count coalesce ifnull nullif sum total min max round lower upper length trim ltrim rtrim substr substring replace instr printf format typeof unicode char like glob date time datetime julianday strftime cast group_concat row_number rank dense_rank lag lead first_value last_value nth_value percent_rank cume_dist ntile iif sign mod floor ceil ceiling sqrt'.split())
FORBIDDEN = set('INSERT UPDATE DELETE DROP ALTER CREATE ATTACH DETACH PRAGMA REPLACE VACUUM REINDEX ANALYZE BEGIN COMMIT ROLLBACK SAVEPOINT RELEASE'.split()) - {'REPLACE'}
TOKEN = re.compile(r"--[^\n]*|/\*[\s\S]*?\*/|'(?:''|[^'])*'|\"(?:\"\"|[^\"])*\"|`(?:``|[^`])*`|\[[^\]]*\]|[A-Za-z_][A-Za-z_0-9]*|;|\S")

def check_sql(sql):
    if not isinstance(sql,str) or not sql.strip() or len(sql)>16000 or '\x00' in sql:
        raise ValueError('Empty, oversized or invalid SQL')
    tokens=[t for t in TOKEN.findall(sql) if not t.startswith(('--','/*'))]
    if not tokens or tokens[0].upper() not in ('SELECT','WITH'):
        raise ValueError('Only SELECT or WITH … SELECT is allowed')
    if ';' in tokens[:-1] or sum(t==';' for t in tokens)>1:
        raise ValueError('Only one SQL statement is allowed')
    if any(t.upper() in FORBIDDEN for t in tokens):
        raise ValueError('Write or administrative SQL is forbidden')
    return sql.strip()

def run_query(sql, trace):
    trace.update(validation='pending',dry_run='not run',execution='not run',row_count=0,columns_used={},query_plan=[],truncated=False,sql_reached_database=False)
    try:
        sql=check_sql(sql)
    except ValueError as exc:
        trace.update(validation='failed',error=str(exc)); return [],[]
    accessed={}
    deadline=time.monotonic()+TIME_LIMIT
    def authorize(action,a,b,db,source):
        if action==sqlite3.SQLITE_READ:
            # SQLite may emit a synthetic empty-column read with db=None for an optimized-away LEFT JOIN.
            if a not in TABLES or not (db=='main' or (db is None and b=='')): return sqlite3.SQLITE_DENY
            accessed.setdefault(a,set()).add(b or '(row access)')
            return sqlite3.SQLITE_OK
        if action==sqlite3.SQLITE_FUNCTION:
            return sqlite3.SQLITE_OK if (b or '').lower() in FUNCTIONS else sqlite3.SQLITE_DENY
        if action in (sqlite3.SQLITE_SELECT,sqlite3.SQLITE_RECURSIVE): return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY
    try:
        with closing(sqlite3.connect(DB.as_uri()+'?mode=ro&immutable=1',uri=True,timeout=0.1,cached_statements=0)) as conn:
            conn.execute('PRAGMA query_only=ON')
            conn.execute('PRAGMA trusted_schema=OFF')
            conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1_000_000)
            conn.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 16000)
            conn.setlimit(sqlite3.SQLITE_LIMIT_COLUMN, 100)
            conn.set_authorizer(authorize)
            conn.set_progress_handler(lambda: int(time.monotonic()>deadline), 1000)
            trace['sql_reached_database']=True
            # Compilation resolves real identifiers, authorizes reads/functions and rejects extra statements.
            plan=conn.execute('EXPLAIN QUERY PLAN '+sql).fetchall()
            if not accessed: raise ValueError('Query must read at least one approved football table or view')
            trace.update(validation='passed',dry_run='passed',query_plan=[p[3] for p in plan])
            cur=conn.execute(sql)
            columns=[d[0] for d in cur.description]
            rows=cur.fetchmany(ROW_LIMIT+1)
            trace.update(execution='passed',row_count=min(len(rows),ROW_LIMIT),truncated=len(rows)>ROW_LIMIT)
            return columns,[list(r) for r in rows[:ROW_LIMIT]]
    except (sqlite3.Error,ValueError) as exc:
        if trace['dry_run']=='passed': trace['execution']='failed'
        else: trace.update(validation='failed',dry_run='failed')
        trace['error']=str(exc)
        return [],[]
    finally:
        trace['columns_used']={k:sorted(v) for k,v in sorted(accessed.items())}
