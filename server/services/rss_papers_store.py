"""Persist classification results separately from RSS article/read state."""
import json
import sqlite3
import threading
from contextlib import contextmanager, closing
from uuid import uuid4

from services.rss_ai_store import StoreError, now


class PaperStore:
    def __init__(self, path):
        self.path = path
        self.lock = threading.RLock()

    @contextmanager
    def transaction(self):
        with self.lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(self.path, timeout=5)) as db, db:
                db.row_factory = sqlite3.Row
                db.executescript("""
                    CREATE TABLE IF NOT EXISTS classifications (
                        item_id TEXT PRIMARY KEY, payload TEXT NOT NULL);
                    CREATE TABLE IF NOT EXISTS paper_jobs (
                        id TEXT PRIMARY KEY, feed_id TEXT NOT NULL,
                        state TEXT NOT NULL, payload TEXT NOT NULL, created_at TEXT NOT NULL);
                    CREATE UNIQUE INDEX IF NOT EXISTS single_paper_job ON paper_jobs((1))
                        WHERE state='running';
                """)
                db.execute("BEGIN IMMEDIATE")
                yield db

    def records(self):
        if not self.path.exists():
            return {}
        with self.transaction() as db:
            return {row["item_id"]: json.loads(row["payload"]) for row in db.execute("SELECT * FROM classifications")}

    def latest(self, feed_id):
        if not self.path.exists():
            return None
        with self.transaction() as db:
            row = db.execute("SELECT payload FROM paper_jobs WHERE state='running' OR feed_id=? ORDER BY (state='running') DESC, created_at DESC LIMIT 1", (feed_id,)).fetchone()
            return json.loads(row[0]) if row else None

    def create(self, feed_id, total):
        with self.transaction() as db:
            if db.execute("SELECT 1 FROM paper_jobs WHERE state='running'").fetchone():
                raise StoreError("classification_busy", "已有论文分类任务正在运行，请等待或先停止它。", 409)
            job = {"id": uuid4().hex, "feedId": feed_id, "state": "running", "total": total,
                   "completed": 0, "skipped": 0, "batches": 0, "message": "等待分类", "createdAt": now()}
            db.execute("INSERT INTO paper_jobs VALUES (?,?,?,?,?)", (job["id"], feed_id, "running", json.dumps(job, ensure_ascii=False), job["createdAt"]))
            db.execute("DELETE FROM paper_jobs WHERE id NOT IN (SELECT id FROM paper_jobs ORDER BY created_at DESC LIMIT 20)")
            return job

    def read_job(self, job_id):
        if not self.path.exists():
            raise KeyError(job_id)
        with self.transaction() as db:
            row = db.execute("SELECT payload FROM paper_jobs WHERE id=?", (job_id,)).fetchone()
            if not row:
                raise KeyError(job_id)
            return json.loads(row[0])

    def update(self, job_id, *, results=(), **changes):
        with self.transaction() as db:
            row = db.execute("SELECT payload FROM paper_jobs WHERE id=?", (job_id,)).fetchone()
            if not row:
                raise KeyError(job_id)
            job = json.loads(row[0])
            if job["state"] != "running":
                return job
            for result in results:
                db.execute("INSERT OR REPLACE INTO classifications VALUES (?,?)", (result["id"], json.dumps(result, ensure_ascii=False)))
            job.update(changes)
            db.execute("UPDATE paper_jobs SET state=?,payload=? WHERE id=?", (job["state"], json.dumps(job, ensure_ascii=False), job_id))
            return job

    def recover(self):
        if not self.path.exists():
            return
        with self.transaction() as db:
            for row in db.execute("SELECT id,payload FROM paper_jobs WHERE state='running'").fetchall():
                job = json.loads(row["payload"])
                job.update(state="interrupted", message="服务重启，任务已中断。再次开始会跳过已完成论文。")
                db.execute("UPDATE paper_jobs SET state='interrupted',payload=? WHERE id=?", (json.dumps(job, ensure_ascii=False), row["id"]))
