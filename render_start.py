import asyncio, logging, os, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import cloud_health
from main import main

class Health(BaseHTTPRequestHandler):

    def handle_health(self, include_body=True):
        if self.path not in ('/', '/health'):
            self.send_error(404)
            return

        ready = cloud_health.ready.is_set()
        status = 200 if ready else 503
        body = b'Agent connected' if ready else b'Agent starting'

        self.send_response(status)
        self.send_header('Content-Type', 'text/plain')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()

        if include_body:
            self.wfile.write(body)

    def do_GET(self):
        self.handle_health(include_body=True)

    def do_HEAD(self):
        self.handle_health(include_body=False)

    def log_message(self, *args):
        pass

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
