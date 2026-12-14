import asyncio, logging, os, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import cloud_health
from main import main

class Health(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ('/','/health'):
            self.send_error(404); return
        self.send_response(200 if cloud_health.ready.is_set() else 503)
        self.send_header('Content-Type','text/plain'); self.end_headers()
        self.wfile.write(b'Agent connected' if cloud_health.ready.is_set() else b'Agent starting')
    def log_message(self,*args): pass

async def supervise():
    while True:
        try: await main()
        except Exception as exc:
            logging.error(
                "Agent stopped: %s (SQLSTATE=%s)",
                type(exc).__name__,
                getattr(exc, "sqlstate", None)
            )
        finally: cloud_health.ready.clear()
        await asyncio.sleep(15)

if __name__=='__main__':
    for key in ('TG_SESSION','DATABASE_URL','TG_API_ID','TG_API_HASH','AI_API_KEY','AI_MODEL'):
        if not os.getenv(key): raise SystemExit('Missing '+key)
    os.environ['RENDER']='true'
    server=ThreadingHTTPServer(('0.0.0.0',int(os.getenv('PORT','10000'))),Health)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    asyncio.run(supervise())
