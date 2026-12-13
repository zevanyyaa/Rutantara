"""Persistent MAGMA catalog and synchronization checkpoints."""
import json
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone

try:  # POSIX (Linux/macOS)
    import fcntl
except ImportError:  # pragma: no cover - Windows
    fcntl = None
    import msvcrt

WIB = timezone(timedelta(hours=7))


class MagmaStore:
    def __init__(self, path):
        self.path = path

    @staticmethod
    def _acquire(handle) -> bool:
        """Non-blocking exclusive lock on an open handle; False if taken."""
        if fcntl is not None:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return False
            return True
        # Windows has no flock; lock one byte at the start of the file instead.
        try:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            return False
        return True

    @staticmethod
    def _release(handle) -> None:
        try:
            if fcntl is not None:
                fcntl.flock(handle, fcntl.LOCK_UN)
            else:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:  # pragma: no cover - lock already dropped
            pass

    @contextmanager
    def worker(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.with_suffix(".lock").open("a") as lock:
            if not self._acquire(lock):
                yield False
            else:
                try:
                    yield True
                finally:
                    self._release(lock)

    @contextmanager
    def connect(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=5)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS sync (
                key TEXT PRIMARY KEY, value TEXT NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS reports (
                feed TEXT NOT NULL, id TEXT NOT NULL, day TEXT NOT NULL, event_time TEXT NOT NULL,
                search TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY (feed, id))""")
            db.execute("""CREATE INDEX IF NOT EXISTS reports_by_date
                ON reports (feed, day DESC, event_time DESC, id DESC)""")
            yield db

    def state(self, key):
        if not self.path.is_file():
            return {}
        with self.connect() as db:
            row = db.execute("SELECT value FROM sync WHERE key = ?", (key,)).fetchone()
        return json.loads(row[0]) if row else {}

    def save(self, key, state, feed=None, reports=()):
        rows = []
        for report in reports:
            when = report.get("time") or ""
            day = report.get("report_date") or (
                datetime.fromisoformat(when).astimezone(WIB).date().isoformat() if when else ""
            )
            search = " ".join(report.get(field) or "" for field in (
                "title", "location", "description", "instruction"
            )).casefold()
            rows.append((feed, report["id"], day, when, search, json.dumps(report, ensure_ascii=False)))
        with self.connect() as db:
            db.executemany("""INSERT INTO reports VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT (feed, id) DO UPDATE SET day=excluded.day, event_time=excluded.event_time,
                    search=excluded.search, payload=excluded.payload
                WHERE payload <> excluded.payload""", rows)
            db.execute("""INSERT INTO sync VALUES (?, ?)
                ON CONFLICT (key) DO UPDATE SET value=excluded.value""", (key, json.dumps(state)))

    def search(self, feed, start, end, query, limit, offset):
        if not self.path.is_file():
            return [], 0
        with self.connect() as db:
            filters = "feed = ?"
            params = [feed]
            if start:
                filters += " AND day >= ?"
                params.append(start)
            if end:
                filters += " AND day <= ? AND day <> ''"
                params.append(end)
            if query:
                filters += " AND instr(search, ?) > 0"
                params.append(query.casefold())
            db.execute("BEGIN")
            total, = db.execute(f"SELECT COUNT(*) FROM reports WHERE {filters}", params).fetchone()
            rows = db.execute(f"""SELECT payload FROM reports WHERE {filters}
                ORDER BY day DESC, event_time DESC, id DESC LIMIT ? OFFSET ?""", (*params, limit, offset)).fetchall()
        return [json.loads(row[0]) for row in rows], total
