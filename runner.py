import base64, json, os, subprocess, tempfile, resource, re, signal
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer

def limits():
    resource.setrlimit(resource.RLIMIT_CPU,(20,20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(20_000_000,20_000_000))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))

def execute(payload):
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)
        for name, data in payload.get('files',{}).items():
            if not re.fullmatch(r'[\w. -]{1,100}',name) or name in ('.','..','program.py','output.log'): continue
            (p/name).write_bytes(base64.b64decode(data,validate=True))
        (p/'program.py').write_text(payload['code'])
        with (p/'output.log').open('wb') as out:
            proc=subprocess.Popen(['python','-I','program.py'],cwd=d,env={'PATH':'/usr/local/bin:/usr/bin:/bin','HOME':d,'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1'},stdout=out,stderr=subprocess.STDOUT,preexec_fn=limits,start_new_session=True)
            try: proc.wait(timeout=35)
            except subprocess.TimeoutExpired: os.killpg(proc.pid,signal.SIGKILL); proc.wait()
            finally:
                try: os.killpg(proc.pid,signal.SIGKILL)
                except ProcessLookupError: pass
        with (p/'output.log').open('rb') as output:
            return {'exit':proc.returncode,'output':output.read(24000).decode(errors='replace')}
class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            n=int(self.headers['Content-Length'])
            if not 0<n<30_000_000: raise ValueError('size')
            result=execute(json.loads(self.rfile.read(n)))
            body=json.dumps(result).encode(); self.send_response(200)
        except Exception as e:
            body=json.dumps({'error':type(e).__name__}).encode(); self.send_response(400)
        self.send_header('Content-Type','application/json'); self.end_headers(); self.wfile.write(body)
    def log_message(self,*args): pass
if __name__=='__main__': HTTPServer(('0.0.0.0',8080),Handler).serve_forever()
