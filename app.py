"""Small dependency-free HTTP service; API and UI share the same pipeline."""
import json, os, threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from service import ask,mode,validate_mode
from model import public_config,ProviderError
ROOT=Path(__file__).resolve().parent
SLOTS=threading.BoundedSemaphore(4)
class Handler(BaseHTTPRequestHandler):
    def send(self,status,data,mime,*,retry_after=None):
        self.send_response(status); self.send_header('Content-Type',mime); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Referrer-Policy','no-referrer'); self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self'; script-src 'self'; object-src 'none'; frame-ancestors 'none'")
        if retry_after is not None:
            self.send_header('Retry-After', str(retry_after))
        self.end_headers(); self.wfile.write(data)
    def json(self,status,body,*,retry_after=None):
        self.send(status,json.dumps(body,ensure_ascii=False).encode(),'application/json; charset=utf-8',retry_after=retry_after)
    def do_GET(self):
        if self.path=='/health':
            info={'status':'ok','planner':mode()}
            if mode()=='llm':
                try:
                    validate_mode()
                    info['provider_config']=public_config(require_key=True)
                except ProviderError as exc: return self.json(503,{'status':'configuration_error','planner':'llm','error':exc.code})
                info['status']='configured'
                info['provider_verified']=False
            return self.json(200,info)
        file={'/':('index.html','text/html'),'/app.js':('app.js','application/javascript'),'/style.css':('style.css','text/css')}.get(self.path)
        if file: return self.send(200,(ROOT/'static'/file[0]).read_bytes(),file[1]+'; charset=utf-8')
        self.json(404,{'error':'Not found'})
    def do_POST(self):
        if self.path!='/api/ask': return self.json(404,{'error':'Not found'})
        try:
            n=int(self.headers.get('Content-Length','0'))
            if n<1 or n>16000: raise ValueError('Invalid request length')
            data=json.loads(self.rfile.read(n)); question=data.get('question')
            if not SLOTS.acquire(blocking=False): return self.json(429,{'error':'Server is busy; try again.'})
            try: result=ask(question)
            finally: SLOTS.release()
            provider_error = result['trace'].get('provider_error', {})
            if provider_error.get('code') == 'request_budget_exhausted':
                result['error'] = 'The shared model request budget is exhausted. Please try again later.'
                return self.json(429, result, retry_after=provider_error['retry_after_seconds'])
            self.json(200,result)
        except (ValueError,AttributeError,TypeError): self.json(400,{'error':'Send a JSON object with a question of 1–2000 characters.'})
        except Exception: self.json(500,{'error':'Unexpected server error'})
if __name__=='__main__':
    server=ThreadingHTTPServer(('0.0.0.0',int(os.getenv('PORT','8000'))),Handler); print('Football Query Lab listening',flush=True); server.serve_forever()
