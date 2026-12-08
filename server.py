"""Local-only V1 UI. Standard-library HTTP server; no Flask/Node install."""
from __future__ import annotations

import argparse
import json
import sys
import threading
import webbrowser
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

try:
    from nfp import NFPService, features
    from geometry import GeometryError, WorkLimit
except ImportError as exc:
    raise SystemExit(f"Missing dependency: {exc}. Run SETUP_WINDOWS.bat first.")

ROOT=Path(__file__).resolve().parent
MAX_BODY=512*1024


class LocalServer(ThreadingHTTPServer):
    daemon_threads=True
    allow_reuse_address=True

    def __init__(self,address):
        super().__init__(address,Handler)
        self.engine=NFPService()
        self.compute_lock=threading.Lock()
        self.presets=json.loads((ROOT/'data/presets.json').read_text(encoding='utf-8'))
        hole=json.loads((ROOT/'data/hole_regression.json').read_text(encoding='utf-8'))
        self.presets.append({'name':'Hole-preservation example','A':hole['A'],'B':hole['B']})


class Handler(BaseHTTPRequestHandler):
    server_version='NFP-Local/1.2'

    def log_message(self,fmt,*args):
        # Keep presentation terminal readable; report actual HTTP errors only.
        if len(args)>1 and str(args[1]).startswith(('4','5')):
            super().log_message(fmt,*args)

    def allowed_host(self):
        host=self.headers.get('Host','')
        port=self.server.server_port
        allowed={f'127.0.0.1:{port}',f'localhost:{port}'}
        return host in allowed

    def send_bytes(self,data,status=200,kind='application/json; charset=utf-8'):
        self.send_response(status)
        self.send_header('Content-Type',kind)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; object-src 'none'; frame-ancestors 'none'")
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError,ConnectionResetError):
            pass

    def send_json(self,data,status=200):
        self.send_bytes(json.dumps(data,allow_nan=False,separators=(',',':')).encode('utf-8'),status)

    def do_GET(self):
        if not self.allowed_host():
            self.send_json({'error':'This server accepts localhost requests only.'},403)
            return
        path=urlparse(self.path).path
        if path=='/api/instances':
            self.send_json(self.server.presets)
        elif path=='/api/features':
            self.send_json(features())
        elif path=='/api/health':
            self.send_json({'ok':True,'version':'1.2'})
        elif path=='/favicon.ico':
            self.send_bytes(b'',204,'image/x-icon')
        else:
            routes={'/':('index.html','text/html'),'/static/app.js':('app.js','text/javascript'),
                    '/static/extra.css':('extra.css','text/css')}
            if path not in routes:
                self.send_json({'error':'Not found.'},404)
                return
            name,kind=routes[path]
            self.send_bytes((ROOT/'static'/name).read_bytes(),kind=kind+'; charset=utf-8')

    def do_POST(self):
        if not self.allowed_host():
            self.send_json({'error':'This server accepts localhost requests only.'},403)
            return
        origin=self.headers.get('Origin')
        if origin is not None and origin not in {f'http://127.0.0.1:{self.server.server_port}',f'http://localhost:{self.server.server_port}'}:
            self.send_json({'error':'Cross-origin requests are disabled.'},403)
            return
        if self.headers.get_content_type()!='application/json':
            self.send_json({'error':'Send application/json.'},415)
            return
        try:
            length=int(self.headers.get('Content-Length','0'))
            if not 0<length<=MAX_BODY:
                self.send_json({'error':'Request is empty or exceeds 512 KiB.'},413)
                return
            raw=self.rfile.read(length)
            body=json.loads(raw)
        except (ValueError,UnicodeDecodeError):
            self.send_json({'error':'Invalid JSON body.'},400)
            return
        path=urlparse(self.path).path
        if path not in ('/api/nfp','/api/compare','/api/benchmark','/api/cache/clear'):
            self.send_json({'error':'Not found.'},404)
            return
        if not self.server.compute_lock.acquire(blocking=False):
            self.send_json({'error':'One calculation is already running. This low-load server runs one at a time.'},429)
            return
        try:
            if path=='/api/nfp':
                result=self.server.engine.compute(body)
            elif path=='/api/compare':
                result=self.server.engine.compare(body)
            elif path=='/api/benchmark':
                from benchmark_backend import compare_previous
                result=compare_previous(body,repeats=3)
            else:
                self.server.engine.clear()
                result={'ok':True}
            self.send_json(result)
        except WorkLimit as exc:
            self.send_json({'error':str(exc),'kind':'work_limit'},422)
        except GeometryError as exc:
            self.send_json({'error':str(exc),'kind':'geometry'},400)
        except Exception as exc:
            print(f'Calculation error: {type(exc).__name__}: {exc}',file=sys.stderr)
            self.send_json({'error':'The calculation failed; no partial result was accepted. See the terminal for details.'},500)
        finally:
            self.server.compute_lock.release()


def main():
    parser=argparse.ArgumentParser(description='V1 NFP interface with improved geometry logic.')
    parser.add_argument('--port',type=int,default=5000)
    parser.add_argument('--open',action='store_true',help='Open the local UI in your default browser.')
    args=parser.parse_args()
    if not 1024<=args.port<=65535:
        parser.error('Choose a port between 1024 and 65535.')
    try:
        httpd=LocalServer(('127.0.0.1',args.port))
    except OSError as exc:
        raise SystemExit(f'Cannot use port {args.port}: {exc}\nClose the old server or use: python server.py --port 5001 --open')
    url=f'http://127.0.0.1:{args.port}'
    print(f'\nNFP — V1 presentation, improved engine\n{url}\n')
    print('Available union engines:',', '.join(k for k,v in features()['engines'].items() if v))
    print('One calculation at a time. Nothing computes until you click.\nPress Ctrl+C to stop.\n',flush=True)
    if args.open:
        timer=threading.Timer(0.4,lambda:webbrowser.open(url))
        timer.daemon=True
        timer.start()
    try:
        httpd.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        print('\nStopped.')
    finally:
        httpd.server_close()


if __name__=='__main__':
    main()
