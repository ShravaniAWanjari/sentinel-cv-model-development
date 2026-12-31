"""A small JSON-file store for clips, rules, runs and alerts (enough for testing; swap for a database later)."""
from __future__ import annotations
import json, threading, time, uuid
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / 'data'
KINDS = ('clips', 'rules', 'runs', 'alerts')


class Store:
    def __init__(self, path: Path = DATA / 'store.json'):
        self.path = path
        self.lock = threading.RLock()
        self.db = {k: [] for k in KINDS}
        if path.exists():
            self.db.update(json.loads(path.read_text()))
        path.parent.mkdir(parents=True, exist_ok=True)

    def _save(self):
        tmp = self.path.with_suffix('.tmp')
        tmp.write_text(json.dumps(self.db, indent=1))
        tmp.replace(self.path)

    def all(self, kind):
        with self.lock:
            return [dict(x) for x in self.db[kind]]

    def get(self, kind, id_):
        with self.lock:
            for x in self.db[kind]:
                if x['id'] == id_:
                    return dict(x)
        return None

    def add(self, kind, item):
        with self.lock:
            item = {'id': uuid.uuid4().hex[:8], 'created': time.time(), **item}
            self.db[kind].append(item)
            self._save()
            return dict(item)

    def update(self, kind, id_, **changes):
        with self.lock:
            for x in self.db[kind]:
                if x['id'] == id_:
                    x.update(changes)
                    self._save()
                    return dict(x)
        return None

    def delete(self, kind, id_):
        with self.lock:
            n = len(self.db[kind])
            self.db[kind] = [x for x in self.db[kind] if x['id'] != id_]
            self._save()
            return len(self.db[kind]) < n

    def clear(self, kind):
        with self.lock:
            self.db[kind] = []
            self._save()
