"""Bounded persistent cache of normalized, explicitly public feed data only."""
from __future__ import annotations

from contextlib import closing
import json
import sqlite3
import time
from pathlib import Path


class DiskCache:
    def __init__(self, path, max_bytes=32 * 1024 * 1024, max_rows=512):
        self.path = Path(path)
        self.max_bytes = max(1024 * 1024, min(int(max_bytes), 256 * 1024 * 1024))
        self.max_rows = max_rows

    def connect(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(self.path, timeout=2)
        try:
            con.execute('PRAGMA busy_timeout=2000')
            con.execute('''CREATE TABLE IF NOT EXISTS snapshots (
              key TEXT PRIMARY KEY, saved REAL NOT NULL, payload TEXT NOT NULL,
              size INTEGER NOT NULL)''')
            return con
        except Exception:
            con.close()
            raise

    def get(self, key):
        try:
            with closing(self.connect()) as con, con:
                row = con.execute('SELECT saved,payload FROM snapshots WHERE key=?', (key,)).fetchone()
            if not row or not 0 <= time.time()-row[0] <= 7*86400:
                return None
            return {'saved': row[0], 'data': json.loads(row[1])}
        except (sqlite3.Error, OSError, ValueError):
            return None

    def put(self, key, data):
        try:
            payload = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
            size = len(payload.encode('utf-8'))
            if size > min(4_000_000, self.max_bytes):
                return False
            with closing(self.connect()) as con, con:
                con.execute('DELETE FROM snapshots WHERE saved<?', (time.time()-7*86400,))
                con.execute('INSERT OR REPLACE INTO snapshots VALUES (?,?,?,?)', (key,time.time(),payload,size))
                rows = con.execute('SELECT key,size FROM snapshots ORDER BY saved DESC').fetchall()
                total = 0
                for i,(k,s) in enumerate(rows):
                    total += s
                    if i >= self.max_rows or total > self.max_bytes:
                        con.execute('DELETE FROM snapshots WHERE key=?',(k,))
            return True
        except (sqlite3.Error, OSError, TypeError, ValueError):
            return False

    def stats(self):
        try:
            with closing(self.connect()) as con, con:
                n,size = con.execute('SELECT COUNT(*),COALESCE(SUM(size),0) FROM snapshots WHERE saved>=?', (time.time()-7*86400,)).fetchone()
            return {'state':'ok','entries':n,'payload_bytes':size,'max_payload_bytes':self.max_bytes,'max_entries':self.max_rows}
        except (sqlite3.Error,OSError):
            return {'state':'unavailable','entries':None,'payload_bytes':None,'max_payload_bytes':self.max_bytes,'max_entries':self.max_rows}
