"""Box review site: step through every detection and every missed label, mark the real errors.

Reads eval/review/data/{set}__{model}.json (written by eval/detected_eval.py) and saves your marks to
eval/review/verdicts/{set}__{model}.json; a second reviewer's marks (who=claude) go to eval/review/verdicts/claude/.
Standard library only.

Run:  .venv/bin/python eval/review/server.py [--port 8860]   then open http://localhost:8860
"""
import argparse
import json
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))   # run as a script: make eval.paths importable
from eval.paths import resolve  # noqa: E402
DATA = HERE / 'data'
VERDICTS = HERE / 'verdicts'
POOL = HERE / 'pool'
SETS = ('forklift', 'mot', 'coco')
NAME = re.compile(r'^[a-z]+__[a-z0-9@.\-]+$')
_cache = {}


def load(name):
    if not NAME.match(name) or not (DATA / f'{name}.json').exists():
        return None
    p = DATA / f'{name}.json'
    if name not in _cache or _cache[name][0] != p.stat().st_mtime:
        _cache[name] = (p.stat().st_mtime, json.loads(p.read_text()))
    return _cache[name][1]


def load_pool(s):
    p = POOL / f'{s}.json'
    if s not in SETS or not p.exists():
        return None
    key = 'pool:' + s
    if key not in _cache or _cache[key][0] != p.stat().st_mtime:
        _cache[key] = (p.stat().st_mtime, json.loads(p.read_text()))
    return _cache[key][1]


def read_json(p):
    return json.loads(p.read_text()) if p.exists() else {}


def vpath(name, who):
    return (VERDICTS / 'claude' if who == 'claude' else VERDICTS) / f'{name}.json'


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype='application/json'):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store' if ctype == 'application/json' else 'max-age=3600')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path == '/':
            return self.send(200, (HERE / 'index.html').read_bytes(), 'text/html; charset=utf-8')
        if u.path == '/pool':
            return self.send(200, (HERE / 'pool.html').read_bytes(), 'text/html; charset=utf-8')
        if u.path == '/api/pool':
            P = load_pool(q.get('set', ''))
            if P is None:
                return self.send(404, {'error': 'unknown'})
            s = q['set']
            items = [{k: v for k, v in x.items() if k != 'path'} for x in P['items']]
            return self.send(200, {'counts': P['counts'], 'items': items,
                                   'claude': read_json(POOL / f'{s}_claude.json'), 'you': read_json(POOL / f'{s}_you.json')})
        if u.path == '/poolimg':
            P = load_pool(q.get('set', ''))
            try:
                x = P['items'][int(q.get('n', -1))]
            except (TypeError, ValueError, IndexError):
                return self.send(404, {'error': 'unknown'})
            return self.send(200, resolve(x['path']).read_bytes(), 'image/jpeg')   # only paths listed in the pool file
        if u.path == '/api/list':
            return self.send(200, sorted(p.stem for p in DATA.glob('*.json')))
        if u.path == '/api/data':
            d = load(q.get('name', ''))
            if d is None:
                return self.send(404, {'error': 'unknown'})
            slim = {k: v for k, v in d.items() if k != 'images'}
            slim['images'] = [{k: v for k, v in im.items() if k != 'path'} for im in d['images']]
            return self.send(200, slim)
        if u.path == '/api/verdicts':
            name = q.get('name', '')
            if not NAME.match(name):
                return self.send(404, {'error': 'unknown'})
            p = vpath(name, q.get('who'))
            return self.send(200, json.loads(p.read_text()) if p.exists() else {})
        if u.path == '/img':
            d = load(q.get('name', ''))
            try:
                im = d['images'][int(q.get('i', -1))]
            except (TypeError, ValueError, IndexError):
                return self.send(404, {'error': 'unknown'})
            return self.send(200, resolve(im['path']).read_bytes(), 'image/jpeg')   # only paths listed in the data file
        return self.send(404, {'error': 'not found'})

    def do_POST(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        name = q.get('name', '')
        if u.path == '/api/poolverdicts' and q.get('set') in SETS:
            p = POOL / f"{q['set']}_you.json"                # your checks of the pool; Claude's file is never written here
        elif u.path == '/api/verdicts' and NAME.match(name):
            p = vpath(name, q.get('who'))
        else:
            return self.send(404, {'error': 'not found'})
        body = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))) or b'{}')
        p.parent.mkdir(parents=True, exist_ok=True)
        cur = json.loads(p.read_text()) if p.exists() else {}
        for k, v in body.items():                      # {"imageIndex:d:boxIndex": "fp" | ..., or null to clear}
            if v is None:
                cur.pop(k, None)
            else:
                cur[k] = v
        tmp = p.with_suffix('.tmp')
        tmp.write_text(json.dumps(cur, indent=0))
        tmp.replace(p)
        return self.send(200, {'saved': len(cur)})


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=8860)
    a = ap.parse_args()
    print(f'box review on http://localhost:{a.port}', flush=True)
    ThreadingHTTPServer(('127.0.0.1', a.port), H).serve_forever()
