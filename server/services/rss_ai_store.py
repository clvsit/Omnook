"""Short SQLite transactions for RSS summaries, deduplication and quota reservations."""
import json
import os
import sqlite3
import threading
from contextlib import contextmanager, closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

ACTIVE = ("queued", "running")


def now():
    return datetime.now(timezone.utc).isoformat()


class StoreError(Exception):
    def __init__(self, code, message, status=429):
        self.code, self.message, self.status = code, message, status
        super().__init__(message)


class SummaryStore:
    def __init__(self, path: Path):
        self.path = path
        self._lock = threading.RLock()

    @contextmanager
    def transaction(self):
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(self.path, timeout=5)) as db, db:
                if os.name != "nt":
                    self.path.chmod(0o600)
                db.row_factory = sqlite3.Row
                db.executescript("""
                    CREATE TABLE IF NOT EXISTS summaries (
                        id TEXT PRIMARY KEY, cache_key TEXT UNIQUE NOT NULL,
                        item_id TEXT NOT NULL, variant TEXT NOT NULL, payload TEXT NOT NULL,
                        created_at TEXT NOT NULL, orphan_since TEXT);
                    CREATE INDEX IF NOT EXISTS summary_item ON summaries(item_id, created_at);
                    CREATE TABLE IF NOT EXISTS jobs (
                        id TEXT PRIMARY KEY, item_id TEXT NOT NULL, cache_key TEXT NOT NULL,
                        state TEXT NOT NULL, payload TEXT NOT NULL, created_at TEXT NOT NULL,
                        day TEXT NOT NULL, charged INTEGER NOT NULL DEFAULT 1,
                        dispatched INTEGER NOT NULL DEFAULT 0);
                    CREATE UNIQUE INDEX IF NOT EXISTS active_item ON jobs(item_id)
                        WHERE state IN ('queued', 'running');
                    CREATE INDEX IF NOT EXISTS quota_day ON jobs(day, charged);
                """)
                db.execute("BEGIN IMMEDIATE")
                yield db

    def read_summary(self, item_id, cache_key):
        if not self.path.exists():
            return None, False
        with self.transaction() as db:
            row = db.execute("SELECT * FROM summaries WHERE item_id=? ORDER BY (cache_key=?) DESC, created_at DESC LIMIT 1",
                             (item_id, cache_key)).fetchone()
            return (json.loads(row["payload"]), row["cache_key"] != cache_key) if row else (None, False)

    def read_job(self, job_id):
        if not self.path.exists():
            raise KeyError(job_id)
        with self.transaction() as db:
            row = db.execute("SELECT payload FROM jobs WHERE id=?", (job_id,)).fetchone()
            if not row:
                raise KeyError(job_id)
            return json.loads(row["payload"])

    def latest_job(self, item_id):
        if not self.path.exists():
            return None
        with self.transaction() as db:
            row = db.execute("SELECT payload FROM jobs WHERE item_id=? ORDER BY (state IN ('queued','running')) DESC, created_at DESC LIMIT 1",
                             (item_id,)).fetchone()
            return json.loads(row["payload"]) if row else None

    def reserve(self, item_id, cache_key, variant, metadata, *, force, day, limit, max_pending):
        with self.transaction() as db:
            active = db.execute("SELECT payload FROM jobs WHERE item_id=? AND state IN ('queued','running')", (item_id,)).fetchone()
            if active:
                return False, json.loads(active["payload"])
            if not force:
                cached = db.execute("SELECT payload FROM summaries WHERE cache_key=?", (cache_key,)).fetchone()
                if cached:
                    return False, {"summary": json.loads(cached["payload"]), "cacheHit": True}
            if db.execute("SELECT count(*) FROM jobs WHERE state='queued'").fetchone()[0] >= max_pending:
                raise StoreError("queue_full", "总结队列已满，请稍后再试。")
            if db.execute("SELECT count(*) FROM jobs WHERE day=? AND charged=1", (day,)).fetchone()[0] >= limit:
                raise StoreError("daily_limit", "今日 AI 调用次数已达上限。")
            job = {"id": uuid4().hex, "itemId": item_id, "state": "queued", "createdAt": now(),
                   "cacheKey": cache_key, "variant": variant, "metadata": metadata, "errorCode": None, "message": None}
            db.execute("INSERT INTO jobs(id,item_id,cache_key,state,payload,created_at,day) VALUES (?,?,?,?,?,?,?)",
                       (job["id"], item_id, cache_key, job["state"], json.dumps(job, ensure_ascii=False), job["createdAt"], day))
            return True, job

    def dispatch(self, job_id):
        with self.transaction() as db:
            row = db.execute("SELECT payload,state FROM jobs WHERE id=?", (job_id,)).fetchone()
            if not row or row["state"] != "queued":
                return False
            job = json.loads(row["payload"])
            job.update(state="running", startedAt=now())
            db.execute("UPDATE jobs SET state='running',dispatched=1,payload=? WHERE id=?", (json.dumps(job, ensure_ascii=False), job_id))
            return True

    def finish(self, job_id, state, *, result=None, error_code=None, message=None, usage=None):
        with self.transaction() as db:
            row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            if not row or row["state"] not in ACTIVE:
                return False
            job = json.loads(row["payload"])
            job.update(state=state, finishedAt=now(), errorCode=error_code, message=message, usage=usage)
            if result is not None and state == "succeeded":
                summary = {**result, **job["metadata"], "id": uuid4().hex, "itemId": job["itemId"], "createdAt": now()}
                db.execute("DELETE FROM summaries WHERE item_id=? AND variant=?", (job["itemId"], job["variant"]))
                db.execute("INSERT INTO summaries(id,cache_key,item_id,variant,payload,created_at) VALUES (?,?,?,?,?,?)",
                           (summary["id"], job["cacheKey"], job["itemId"], job["variant"], json.dumps(summary, ensure_ascii=False), summary["createdAt"]))
                db.execute("DELETE FROM summaries WHERE item_id=? AND id NOT IN (SELECT id FROM summaries WHERE item_id=? ORDER BY created_at DESC LIMIT 5)",
                           (job["itemId"], job["itemId"]))
                job["summaryId"] = summary["id"]
            db.execute("UPDATE jobs SET state=?,charged=dispatched,payload=? WHERE id=?", (state, json.dumps(job, ensure_ascii=False), job_id))
            return True

    def recover(self):
        if not self.path.exists():
            return
        with self.transaction() as db:
            for row in db.execute("SELECT id,payload,dispatched FROM jobs WHERE state IN ('queued','running')").fetchall():
                job = json.loads(row["payload"])
                job.update(state="interrupted", finishedAt=now(), errorCode="interrupted", message="服务已重启，任务已中断，请手动重试。")
                db.execute("UPDATE jobs SET state='interrupted',charged=dispatched,payload=? WHERE id=?", (json.dumps(job, ensure_ascii=False), row["id"]))

    def cleanup(self, valid_ids):
        if not self.path.exists():
            return
        cutoff = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
        with self.transaction() as db:
            for row in db.execute("SELECT DISTINCT item_id FROM summaries").fetchall():
                if row["item_id"] in valid_ids:
                    db.execute("UPDATE summaries SET orphan_since=NULL WHERE item_id=?", (row["item_id"],))
                else:
                    db.execute("UPDATE summaries SET orphan_since=COALESCE(orphan_since,?) WHERE item_id=?", (now(), row["item_id"]))
            db.execute("DELETE FROM summaries WHERE orphan_since < ?", (cutoff,))
            db.execute("DELETE FROM jobs WHERE state NOT IN ('queued','running') AND created_at < ?", (cutoff,))
